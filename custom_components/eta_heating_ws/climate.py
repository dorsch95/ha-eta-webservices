"""Thermostat je Heizkreis mit Raumfühler über die externe Schnittstelle."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from homeassistant.components.climate import (
    PRESET_ECO,
    PRESET_NONE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import logbuch
from .api import ETAAntwortError, ETAApiError
from .const import BETRIEBSART_AUS, BETRIEBSART_BIS, THERMOSTAT_SOLL_GRENZEN, raumfuehler_schluessel
from .coordinator import AUS_BEGRIFFE, ETAConfigEntry, ETADataUpdateCoordinator
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen
from .switch import HINWEIS_DAUER, Gegenkontrolle, vorwegnahme_pruefen

MODUS_ZU_BETRIEBSART = {
    HVACMode.AUTO: "automatik",
    HVACMode.HEAT: "heizen",
    HVACMode.OFF: BETRIEBSART_AUS,
}
"""Welche Betriebsart der Anlage hinter welchem Modus steht.

"Absenken" ist kein eigener Modus, sondern die Voreinstellung "Eco" -
so zeigen es auch andere Heizungen in Home Assistant.
"""


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Legt je Heizkreis mit externer Schnittstelle und je einzeln geregeltem Raum einen Thermostat an."""
    coordinator = entry.runtime_data
    config = {**entry.data, **entry.options}
    entities = [
        ETAThermostat(coordinator, heizkreis, definition, config.get(raumfuehler_schluessel(heizkreis)))
        for heizkreis, definition in coordinator.thermostat_defs.items()
    ]
    entities += [
        ETARaumThermostat(coordinator, raum)
        for raum in coordinator.raeume
        if f"{raum}_soll" in coordinator.sensor_defs
    ]
    ids_vorschlagen(coordinator.feste_ids, "climate", entities)
    geraete_zuordnen(coordinator, entities)
    async_add_entities(entities)


class ETAThermostat(CoordinatorEntity[ETADataUpdateCoordinator], ClimateEntity):
    """Raumtemperatur und Raum Soll eines Heizkreises, dazu seine Betriebsart.

    Istwert ist "Raum" - der Wert, mit dem die Anlage gerade regelt. Kommt
    kein Raumwert an, zeigt der Thermostat keinen Istwert. Die Betriebsart
    stellt er über die Auswahl desselben Heizkreises um; gibt es die nicht,
    lässt sich nur die Temperatur stellen.

    Einheit, Ist- und Solltemperatur stehen unter zwei Namen: Home Assistant
    liest ab 2026.11 die mit native_ und meldet im Protokoll, wenn eine
    Klasse nur die alten liefert; ältere Versionen kennen nur die alten.
    Liefert eine Klasse beide, nimmt 2026.11 die neuen und meldet nichts.
    """

    _attr_has_entity_name = True
    _attr_icon = "mdi:thermostat"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 0.5

    def __init__(
        self,
        coordinator: ETADataUpdateCoordinator,
        heizkreis: str,
        definition: dict,
        raumfuehler: str | None,
    ) -> None:
        super().__init__(coordinator)
        praefix = definition["praefix"]
        self._praefix = praefix
        self._soll = definition["raum_soll"]
        self._betriebsart = definition["betriebsart"]
        self._raumfuehler = raumfuehler or None
        self._attr_translation_key = f"{praefix}_thermostat"
        self._attr_unique_id = (
            f"eta_static_{coordinator.config_entry.entry_id}_{praefix}_thermostat"
        )
        self._attr_device_info = coordinator.device_info

        untere, obere = THERMOSTAT_SOLL_GRENZEN
        skala = self._soll["scale"] or 1.0
        if self._soll.get("min_roh") is not None:
            untere = max(untere, self._soll["min_roh"] / skala)
        if self._soll.get("max_roh") is not None:
            obere = min(obere, self._soll["max_roh"] / skala)
        self._attr_min_temp = untere
        self._attr_max_temp = obere

        self._erwartet: float | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0

    @property
    def _optionen(self) -> list[str]:
        """Die Betriebsarten dieses Heizkreises - aus den erkannten Tasten.

        Die stehen schon nach der Erkennung fest, auch bevor die Auswahl
        als Entität angelegt ist; beide Plattformen starten gleichzeitig.
        """
        definition = self.coordinator.select_defs.get(self._betriebsart)
        if definition is None:
            return []
        return [BETRIEBSART_AUS, *definition["tasten"]]

    @property
    def _betriebsart_aktuell(self) -> str | None:
        """Wie die Auswahl sie zeigt - samt Vorwegnahme nach dem Umschalten."""
        auswahl = self.coordinator.betriebsart_auswahl.get(self._betriebsart)
        if auswahl is not None:
            return auswahl.current_option
        return self.coordinator.betriebsart_gemeldet(self._betriebsart)

    @property
    def supported_features(self) -> ClimateEntityFeature:
        merkmale = ClimateEntityFeature.TARGET_TEMPERATURE
        optionen = self._optionen
        if "absenken" in optionen:
            merkmale |= ClimateEntityFeature.PRESET_MODE
        if BETRIEBSART_AUS in optionen:
            merkmale |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return merkmale

    @property
    def native_current_temperature(self) -> float | None:
        return self.coordinator.zahl(f"{self._praefix}_raum")

    current_temperature = native_current_temperature

    @property
    def native_target_temperature(self) -> float | None:
        if self._erwartet is not None:
            return self._erwartet
        return self.coordinator.zahl(f"{self._praefix}_raum_soll")

    target_temperature = native_target_temperature

    @property
    def hvac_modes(self) -> list[HVACMode]:
        optionen = self._optionen
        return [
            modus for modus, betriebsart in MODUS_ZU_BETRIEBSART.items() if betriebsart in optionen
        ] or [HVACMode.HEAT]

    @property
    def hvac_mode(self) -> HVACMode | None:
        if not self._optionen:
            return HVACMode.HEAT
        aktuell = self._betriebsart_aktuell
        if aktuell is None:
            return None
        if aktuell == "absenken":
            return HVACMode.HEAT
        if aktuell in BETRIEBSART_BIS:
            return HVACMode.AUTO
        return next(
            (modus for modus, betriebsart in MODUS_ZU_BETRIEBSART.items() if betriebsart == aktuell),
            None,
        )

    @property
    def preset_modes(self) -> list[str] | None:
        if not self.supported_features & ClimateEntityFeature.PRESET_MODE:
            return None
        return [PRESET_NONE, PRESET_ECO]

    @property
    def preset_mode(self) -> str | None:
        if "absenken" not in self._optionen:
            return None
        return PRESET_ECO if (self._betriebsart_aktuell or "").startswith("absenken") else PRESET_NONE

    @property
    def hvac_action(self) -> HVACAction | None:
        """Heizt, solange der Heizkreis angefordert ist."""
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        anforderung = (self.coordinator.data or {}).get(f"{self._praefix}_anforderung")
        if anforderung is None or not anforderung.text:
            return None
        if anforderung.text.strip().casefold() in AUS_BEGRIFFE:
            return HVACAction.IDLE
        return HVACAction.HEATING

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "raumfuehler": self._raumfuehler,
            "zeitueberwachung": self.coordinator.zahl(f"{self._praefix}_zeitueberwachung"),
            "zeitprogramm": self.coordinator.zustand(f"{self._praefix}_zeitprogramm"),
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Stellt "Raum Soll" - begrenzt auf den erlaubten Bereich, in halben Grad."""
        temperatur = kwargs.get(ATTR_TEMPERATURE)
        if temperatur is None:
            return
        temperatur = round(float(temperatur) * 2) / 2
        if not self.min_temp <= temperatur <= self.max_temp:
            raise HomeAssistantError(
                f"Raum Soll nur zwischen {self.min_temp:g} und {self.max_temp:g} °C"
            )
        roh = str(round(temperatur * (self._soll["scale"] or 1.0)))
        davor = self.target_temperature
        kontext = self._context
        try:
            await self.coordinator.client.async_set_value(self._soll["uri"], roh)
        except ETAApiError as err:
            raise HomeAssistantError(f"Raum Soll konnte nicht gesetzt werden: {err}") from err
        self._erwartet = temperatur
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        self.async_write_ha_state()
        await logbuch.aenderung(
            self,
            logbuch.zahl_text(self.hass, davor, "°C"),
            logbuch.zahl_text(self.hass, temperatur, "°C"),
            kontext=kontext,
        )
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self._betriebsart_setzen(MODUS_ZU_BETRIEBSART.get(hvac_mode))

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Eco stellt auf Absenken. Ohne Voreinstellung geht es zurück in den Modus, der angezeigt wird.

        Aus dauerndem Absenken wird dauerndes Heizen, aus Absenken bis zur
        nächsten Heizzeit wieder das Zeitprogramm. Gilt Eco gar nicht, wird
        nichts geschrieben: Sonst stellte eine Automatisierung, die die
        Voreinstellung nur aufhebt, einen Heizkreis im Zeitprogramm auf
        dauerndes Heizen.
        """
        if preset_mode == PRESET_ECO:
            await self._betriebsart_setzen("absenken")
            return
        aktuell = self._betriebsart_aktuell
        if aktuell == "absenken":
            await self._betriebsart_setzen("heizen")
        elif aktuell in BETRIEBSART_BIS and self.preset_mode == PRESET_ECO:
            await self._betriebsart_setzen("automatik")

    async def async_turn_on(self) -> None:
        await self._betriebsart_setzen("automatik")

    async def async_turn_off(self) -> None:
        await self._betriebsart_setzen(BETRIEBSART_AUS)

    async def _betriebsart_setzen(self, betriebsart: str | None) -> None:
        """Stellt über die Auswahl um - so zeigen beide dasselbe, auch vorweg.

        Die Auswahl bekommt den Kontext des Befehls mit: So steht im
        Logbuch, wer es war, siehe logbuch.aenderung.
        """
        auswahl = self.coordinator.betriebsart_auswahl.get(self._betriebsart)
        if auswahl is None or betriebsart not in auswahl.options:
            raise HomeAssistantError("Diese Betriebsart gibt es an diesem Heizkreis nicht")
        if self._context is not None:
            auswahl.async_set_context(self._context)
        await auswahl.async_select_option(betriebsart)
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Gibt den erwarteten Sollwert auf, sobald die Anlage ihn meldet.

        Wie bei Schaltern: Die Anlage übernimmt einen geschriebenen Wert
        nicht sofort in ihre Antworten.
        """
        if self._erwartet is not None:
            gemeldet = self.coordinator.zahl(f"{self._praefix}_raum_soll")
            if gemeldet is not None and abs(gemeldet - self._erwartet) < 0.05:
                self._erwartet = None
            else:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self.coordinator, self._widerspruch, self._erwartet_seit
                )
                if vorbei:
                    self._erwartet = None
        super()._handle_coordinator_update()


class ETARaumThermostat(Gegenkontrolle, ClimateEntity):
    """Ein Raum einer Einzelraumregelung: Temperatur, "Raum Soll" und ob sein Ventil offen ist.

    Verstellt wird nur "Raum Soll" und nur auf Befehl. Ob das geht, sagt
    eine neue Regelung selbst. An einer alten wird es angeboten, bis sie es
    einmal ablehnt oder annimmt, ohne dass sich etwas ändert, siehe
    ETADataUpdateCoordinator._raeume_pruefen. Danach zeigt der Thermostat
    nur noch an.

    Faktor und Einheit kommen an einer alten Regelung aus dem Wert selbst,
    frisch gelesen vor dem Schreiben. Ohne beides wird nicht geschrieben.
    Als Ablehnung zählt nur, was die Regelung auf das Schreiben selbst
    antwortet. Scheitert das Lesen davor oder kann sie gerade nicht (HTTP
    ab 500), bleibt das Verstellen angeboten.
    """

    _attr_has_entity_name = True
    _attr_icon = "mdi:thermostat"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 0.5
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_hvac_mode = HVACMode.HEAT

    def __init__(self, coordinator: ETADataUpdateCoordinator, raum: str) -> None:
        super().__init__(coordinator)
        self._raum = raum
        self._soll_key = f"{raum}_soll"
        self._attr_translation_key = f"{raum}_thermostat"
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{raum}_thermostat"
        self._attr_device_info = coordinator.device_info
        untere, obere = THERMOSTAT_SOLL_GRENZEN
        definition = self._definition or {}
        skala = definition.get("scale") or 1.0
        if definition.get("min_roh") is not None:
            untere = max(untere, definition["min_roh"] / skala)
        if definition.get("max_roh") is not None:
            obere = min(obere, definition["max_roh"] / skala)
        self._attr_min_temp = untere
        self._attr_max_temp = obere
        self._erwartet: float | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0
        self._nicht_uebernommen = False

    @property
    def _definition(self) -> dict | None:
        """Wie sich "Raum Soll" verstellen lässt, oder None, wenn gar nicht."""
        return self.coordinator.raum_defs.get(self._raum)

    @property
    def supported_features(self) -> ClimateEntityFeature:
        return ClimateEntityFeature(0) if self._definition is None else ClimateEntityFeature.TARGET_TEMPERATURE

    @property
    def native_current_temperature(self) -> float | None:
        return self.coordinator.zahl(f"{self._raum}_temperatur")

    current_temperature = native_current_temperature

    @property
    def native_target_temperature(self) -> float | None:
        return self._gemeldet() if self._erwartet is None else self._erwartet

    target_temperature = native_target_temperature

    @property
    def hvac_action(self) -> HVACAction | None:
        """Heizt, solange das Ventil des Raums offen ist."""
        ventil = self.coordinator.zahl(f"{self._raum}_ventil")
        if ventil is None:
            return None
        return HVACAction.HEATING if ventil > 0 else HVACAction.IDLE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"nicht_uebernommen": self._nicht_uebernommen}

    def _nachzulesen(self) -> dict[str, str]:
        return {self._soll_key: self.coordinator.discovered_uris[self._soll_key]}

    def _gemeldet(self) -> float | None:
        wert = self.coordinator.zahl(self._soll_key)
        return None if wert is None else round(wert, 1)

    async def _abgelehnt(self, gemeldet: float) -> None:
        """Die Anlage hat den Sollwert angenommen, aber nicht übernommen."""
        logbuch.nicht_uebernommen(self, logbuch.zahl_text(self.hass, gemeldet, "°C"))
        self._nicht_uebernommen = True
        if not self._bestaetigt and (self._definition or {}).get("auf_verdacht"):
            self.coordinator.raum_soll_abgelehnt()
        self.async_write_ha_state()
        await self._hinweis_abwarten()

    async def _hinweis_abwarten(self) -> None:
        await asyncio.sleep(HINWEIS_DAUER)
        self._nicht_uebernommen = False
        self.async_write_ha_state()

    async def _skala(self, definition: dict) -> float:
        """Mit welcher Zahl der Sollwert zum Schreiben malgenommen wird."""
        if not definition["auf_verdacht"]:
            return definition["scale"] or 1.0
        wert = await self.coordinator.client.async_get_rohwert(definition["uri"])
        try:
            skala, _roh = float(wert.get("faktor", 1)), float(wert["roh"])
        except ValueError:
            skala = 0.0
        if wert.get("einheit") != "°C" or skala <= 0:
            raise HomeAssistantError("Die Heizung nennt für diesen Raum gerade keinen Sollwert")
        return skala

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Stellt "Raum Soll" dieses Raums, in halben Grad und nur im erlaubten Bereich."""
        temperatur = kwargs.get(ATTR_TEMPERATURE)
        if temperatur is None:
            return
        temperatur = round(float(temperatur) * 2) / 2
        if not self.min_temp <= temperatur <= self.max_temp:
            raise HomeAssistantError(
                f"Raum Soll nur zwischen {self.min_temp:g} und {self.max_temp:g} °C"
            )
        definition = self._definition
        if definition is None:
            raise HomeAssistantError("Diese Heizung lässt den Sollwert der Räume nicht verstellen")
        davor = self.target_temperature
        kontext = self._context
        self._kontrolle_beenden()
        self._nicht_uebernommen = False
        try:
            roh = str(round(temperatur * await self._skala(definition)))
        except ETAApiError as err:
            raise HomeAssistantError(f"Raum Soll konnte nicht gesetzt werden: {err}") from err
        try:
            await self.coordinator.client.async_set_value(definition["uri"], roh)
        except ETAAntwortError as err:
            entschieden = (err.status or 0) < 500 and "range" not in str(err).casefold()
            if definition["auf_verdacht"] and entschieden:
                self.coordinator.raum_soll_abgelehnt()
                raise HomeAssistantError(
                    "Die Heizung lässt den Sollwert der Räume nicht verstellen. Er bleibt, wie er war."
                ) from err
            raise HomeAssistantError(f"Raum Soll konnte nicht gesetzt werden: {err}") from err
        except ETAApiError as err:
            raise HomeAssistantError(f"Raum Soll konnte nicht gesetzt werden: {err}") from err
        self._erwartet = temperatur
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        self._kontrolle_starten()
        self.async_write_ha_state()
        await logbuch.aenderung(
            self,
            logbuch.zahl_text(self.hass, davor, "°C"),
            logbuch.zahl_text(self.hass, temperatur, "°C"),
            kontext=kontext,
        )
        await self.coordinator.async_request_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Gibt den erwarteten Sollwert auf, sobald die Anlage ihn meldet, siehe vorwegnahme_pruefen."""
        if self._erwartet is not None:
            vorbei = self._gemeldet() == self._erwartet
            if not vorbei:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self.coordinator, self._widerspruch, self._erwartet_seit
                )
            if vorbei:
                self._erwartet = None
        super()._handle_coordinator_update()
