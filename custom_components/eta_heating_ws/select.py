"""Betriebsart der Heizkreise und die Bilder von Brenner und Fremdwärme."""

from __future__ import annotations

import time

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import logbuch
from .api import ETAApiError
from .const import (
    BETRIEBSART_AUS,
    BILD_AUSWAHLEN,
    ERZEUGER_BILDER,
    HACKGUT_EINHEIT_AUSWAHL,
    HACKGUT_EINHEITEN,
    HACKGUT_KG,
    HACKGUT_M3,
)
from .coordinator import ETAConfigEntry, ETADataUpdateCoordinator
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen
from .switch import Gegenkontrolle, vorwegnahme_pruefen


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Legt je erkanntem Heizkreis eine Betriebsart-Auswahl an, dazu die Bildauswahlen."""
    coordinator = entry.runtime_data
    entities: list[SelectEntity] = [
        ETABetriebsartSelect(coordinator, key, definition)
        for key, definition in coordinator.select_defs.items()
    ]
    coordinator.betriebsart_auswahl.update({e.schluessel: e for e in entities})
    entities.extend(
        ETABildAuswahl(coordinator, key, definition)
        for key, definition in BILD_AUSWAHLEN.items()
        if definition["component"] in coordinator.components
    )
    if coordinator.hackgut_volumen_moeglich:
        entities.append(ETAHackgutEinheit(coordinator))
    ids_vorschlagen(coordinator.feste_ids, "select", entities)
    geraete_zuordnen(coordinator, entities)
    async_add_entities(entities)


class ETABildAuswahl(SelectEntity, RestoreEntity):
    """Welches Bild die Karte "ETA Übersicht" für einen Erzeuger oder einen Heizkreis zeigt.

    Die Anlage sagt nicht, was hinter dem Funktionsblock steht - ob der
    Brenner eine Gastherme ist oder der Heizkreis eine Fußbodenheizung. Der
    Nutzer wählt es hier, siehe const.BILD_AUSWAHLEN. An der Anlage ändert
    die Auswahl nichts. Nach einem Neustart gilt die letzte Wahl, anfangs
    die Vorgabe.
    """

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(
        self, coordinator: ETADataUpdateCoordinator, key: str, definition: dict
    ) -> None:
        self._attr_translation_key = definition["translation_key"]
        self._attr_icon = definition["icon"]
        self._attr_options = list(definition.get("optionen") or ERZEUGER_BILDER)
        self._attr_current_option = definition["vorgabe"]
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        letzter = await self.async_get_last_state()
        if letzter is not None and letzter.state in self._attr_options:
            self._attr_current_option = letzter.state

    async def async_select_option(self, option: str) -> None:
        self._attr_current_option = option
        self.async_write_ha_state()


class ETAHackgutEinheit(CoordinatorEntity[ETADataUpdateCoordinator], SelectEntity):
    """Ob der Verbrauch des Hackgutkessels in Kilogramm oder in Kubikmetern gezählt wird, siehe const.CONF_HACKGUT_EINHEIT.

    Nur an Anlagen, die führen, woraus sich die Kubikmeter errechnen. Die
    Wahl steht in Home Assistant, an die Heizung geht nichts. Danach lädt
    die Integration neu.
    """

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = HACKGUT_EINHEIT_AUSWAHL
    _attr_icon = "mdi:scale-balance"
    _attr_options = list(HACKGUT_EINHEITEN)

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{HACKGUT_EINHEIT_AUSWAHL}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        """Die Wahl steht in Home Assistant - sie bleibt möglich, auch wenn die Anlage fehlt."""
        return True

    @property
    def current_option(self) -> str:
        return HACKGUT_M3 if self.coordinator.hackgut_in_m3 else HACKGUT_KG

    async def async_select_option(self, option: str) -> None:
        if option not in self.options:
            raise HomeAssistantError(f"Unbekannte Einheit: {option}")
        kontext = self._context
        davor = self.current_option
        self.coordinator.hackgut_einheit_merken(option)
        self.async_write_ha_state()
        if option != davor:
            await logbuch.aenderung(
                self,
                await logbuch.option_text(self.hass, self.translation_key, davor),
                await logbuch.option_text(self.hass, self.translation_key, option),
                kontext=kontext,
            )


class ETABetriebsartSelect(Gegenkontrolle, SelectEntity):
    """Automatik, Heizen, Absenken oder Aus - für einen Heizkreis.

    An der Anlage sind das drei Tasten plus die Ein/Aus-Taste: Läuft der
    Heizkreis, steht genau eine der drei auf "Ein". Wo die Anlage es
    zulässt, gibt es Heizen und Absenken auch nur bis zur nächsten
    Schaltzeit, siehe const.BETRIEBSART_BIS. Zurück ins Zeitprogramm geht
    die Anlage dann von selbst, die Integration schreibt dafür nichts.
    """

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ETADataUpdateCoordinator,
        key: str,
        definition: dict,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self.schluessel = key
        self._tasten = definition["tasten"]
        self._bis = definition["bis"]
        self._schalter = definition["schalter"]
        self._attr_translation_key = definition["translation_key"]
        self._attr_icon = definition["icon"]
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info
        self._attr_options = [BETRIEBSART_AUS, *self._tasten, *self._bis]
        self._erwartet: str | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0

    def _nachzulesen(self) -> dict[str, str]:
        return {
            f"{self._key}_{modus}": taste["uri"] for modus, taste in {**self._tasten, **self._bis}.items()
        }

    async def _abgelehnt(self, gemeldet: str) -> None:
        logbuch.nicht_uebernommen(
            self, await logbuch.option_text(self.hass, self.translation_key, gemeldet)
        )

    def _gemeldet(self) -> str | None:
        """Die Betriebsart, die die Anlage zuletzt gemeldet hat."""
        return self.coordinator.betriebsart_gemeldet(self._key)

    @property
    def current_option(self) -> str | None:
        """Die gewählte Betriebsart.

        Nach dem Umschalten steht hier die erwartete, bis die Anlage sie
        bestätigt - sie übernimmt einen Tastendruck nicht sofort in ihre
        Antworten.
        """
        if self._erwartet is not None:
            return self._erwartet
        return self._gemeldet()

    async def async_select_option(self, option: str) -> None:
        """Schaltet die gewünschte Betriebsart an der Anlage.

        "Aus" geht über die Ein/Aus-Taste. Steht der Heizkreis auf "Aus",
        wird er vor dem Setzen einer Betriebsart eingeschaltet.

        Bis zur nächsten Schaltzeit gilt nur zusammen mit dem
        Zeitprogramm. Gilt es gerade nicht, wird es zuerst gewählt. Wer
        danach etwas anderes wählt, beendet es: Seine Taste geht zuerst
        auf "Aus". Das gilt für jede der beiden Tasten, die die Anlage
        noch auf "Ein" meldet, etwa weil inzwischen jemand am Display
        umgestellt hat. Sonst stünde nach "Auto" wieder "bis zur nächsten
        Schaltzeit" da.
        """
        if option not in self.options:
            raise HomeAssistantError(f"Unbekannte Betriebsart: {option}")

        davor = self.current_option
        kontext = self._context
        self._kontrolle_beenden()
        try:
            if option == BETRIEBSART_AUS:
                await self._schalter_setzen(ein=False)
            else:
                if self.current_option == BETRIEBSART_AUS:
                    await self._schalter_setzen(ein=True)
                if option in self._bis:
                    if davor not in ("automatik", *self._bis):
                        await self._druecken(self._tasten["automatik"])
                    await self._druecken(self._bis[option])
                else:
                    for bis, taste in self._bis.items():
                        if bis == davor or self._steht_auf_ein(bis, taste):
                            await self._druecken(taste, ein=False)
                    await self._druecken(self._tasten[option])
        except ETAApiError as err:
            raise HomeAssistantError(
                f"Betriebsart konnte nicht gesetzt werden: {err}"
            ) from err

        self._erwartet = option
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        self._kontrolle_starten()
        self.async_write_ha_state()
        await logbuch.aenderung(
            self,
            await logbuch.option_text(self.hass, self.translation_key, davor),
            await logbuch.option_text(self.hass, self.translation_key, option),
            kontext=kontext,
        )
        await self.coordinator.async_request_refresh()

    def _steht_auf_ein(self, modus: str, taste: dict) -> bool:
        """Meldet die Anlage diese Taste zuletzt auf "Ein"?"""
        wert = (self.coordinator.data or {}).get(f"{self._key}_{modus}")
        return wert is not None and (wert.text or "").strip().casefold() == taste["ein_text"].strip().casefold()

    async def _druecken(self, taste: dict, ein: bool = True) -> None:
        await self.coordinator.client.async_set_value(taste["uri"], taste["ein_roh" if ein else "aus_roh"])

    async def _schalter_setzen(self, ein: bool) -> None:
        """Legt die Ein/Aus-Taste des Heizkreises um."""
        schalter = self.coordinator.switch_defs[self._schalter]
        await self.coordinator.client.async_set_value(
            schalter["uri"], schalter["ein_roh"] if ein else schalter["aus_roh"]
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Gibt die Vorwegnahme auf, sobald die Anlage bestätigt hat.

        Bestätigt sie nicht, bekommt sie VERWERFEN_NACH Abfragen Zeit,
        siehe switch.vorwegnahme_pruefen. Danach zählt wieder, was sie meldet.
        """
        if self._erwartet is not None:
            if self._gemeldet() == self._erwartet:
                self._erwartet = None
            else:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self.coordinator, self._widerspruch, self._erwartet_seit
                )
                if vorbei:
                    self._erwartet = None
        super()._handle_coordinator_update()
