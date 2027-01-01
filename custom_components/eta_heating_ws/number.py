"""Zahlen zum Einstellen: Fassungsvermögen und Vorrat des Pelletlagers, Puffervolumen, Verbrauchskorrektur, dazu der Pelletpreis.

Welche es an der Anlage gibt, steht in const.ZAHLEN. An die Anlage
schreibt ein Zahlenfeld nur, wenn sie die Zahl als beschreibbar meldet,
siehe
ETADataUpdateCoordinator._zahlen_pruefen. Fassungsvermögen und
Puffervolumen gibt es auch sonst: Dann merken sie sich ihren Wert in Home
Assistant.

Der Pelletpreis, der Korrekturfaktor für Hackgut und die Sperrtemperatur
des Fremderzeugers gehören allein zu Home Assistant, siehe ETAPelletPreis,
ETAHackgutKorrektur und ETAFremderzeugerSchwelle.
"""

from __future__ import annotations

import time

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    FREMDERZEUGER_SCHWELLE_ZAHL,
    HACKGUT_KORREKTUR_ZAHL,
    MAX_FREMDERZEUGER_SCHWELLE,
    MAX_HACKGUT_KORREKTUR,
    MAX_PELLET_PREIS,
    MIN_HACKGUT_KORREKTUR,
    PELLET_PREIS_ZAHL,
    ZAHLEN,
)
from . import logbuch
from .coordinator import ETAConfigEntry, ETADataUpdateCoordinator
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen
from .switch import vorwegnahme_pruefen

GERAETEKLASSEN = {
    "kg": NumberDeviceClass.WEIGHT,
    "L": NumberDeviceClass.VOLUME_STORAGE,
    "°C": NumberDeviceClass.TEMPERATURE,
}
"""Die Geräteklasse zur Einheit einer Zahl."""


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Legt für jede bestätigte Zahl ein Zahlenfeld an, sonst das für Home Assistant.

    Beide tragen denselben Schlüssel - es bleibt dieselbe Entität, wenn
    die Anlage die Zahl später beschreiben lässt oder nicht mehr.

    Den Pelletpreis gibt es, wo Pellets verbrannt werden: mit Pelletlager
    oder wenn der Kessel seinen Pelletverbrauch meldet.
    """
    coordinator = entry.runtime_data
    entities: list[NumberEntity] = [
        ETAZahl(coordinator, key, definition)
        for key, definition in coordinator.zahl_defs.items()
    ]
    entities.extend(
        (ETAPuffervolumenEigen if definition.get("puffer") else ETALagerMaximumEigen)(
            coordinator, key, definition
        )
        for key, definition in ZAHLEN.items()
        if definition.get("sonst_in_home_assistant")
        and definition["component"] in coordinator.components
        and key not in coordinator.zahl_defs
    )
    if pelletpreis_vorgesehen(coordinator):
        entities.append(ETAPelletPreis(coordinator))
    if coordinator.hackgut and coordinator.verbrauchszaehler:
        entities.append(ETAHackgutKorrektur(coordinator))
    if coordinator.fremderzeuger is not None and coordinator.fremderzeuger.fuehler:
        entities.append(ETAFremderzeugerSchwelle(coordinator))
    ids_vorschlagen(coordinator.feste_ids, "number", entities)
    geraete_zuordnen(coordinator, entities)
    async_add_entities(entities)


def pelletpreis_vorgesehen(coordinator: ETADataUpdateCoordinator) -> bool:
    """Ob diese Anlage Pellets verbrennt und damit einen Pelletpreis braucht."""
    return "lager" in coordinator.components or bool(
        coordinator.sensor_defs.get("pellet_gesamtverbrauch", {}).get("uri")
    )


class ETAZahl(CoordinatorEntity[ETADataUpdateCoordinator], NumberEntity):
    """Eine Zahl an der Anlage: gelesen wie ihr Messwert, geschrieben auf dasselbe Objekt.

    Die Grenzen nennt die Anlage; fehlen sie, gelten die aus const.ZAHLEN.
    Nach dem Schreiben steht der neue Wert sofort da - die Anlage meldet
    ihn erst etwas später, siehe switch.vorwegnahme_pruefen.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str, definition: dict) -> None:
        super().__init__(coordinator)
        self._key = key
        self._quelle = definition["quelle"]
        self._puffer = definition.get("puffer")
        self._attr_translation_key = definition["translation_key"]
        self._attr_icon = definition["icon"]
        self._attr_native_unit_of_measurement = definition["einheit"]
        self._attr_device_class = GERAETEKLASSEN.get(definition["einheit"])
        self._attr_native_step = definition["schritt"]
        self._attr_native_min_value, self._attr_native_max_value = coordinator.zahl_grenzen(key)
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info
        self._erwartet: float | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0

    @property
    def native_value(self) -> float | None:
        """Der Wert der Anlage - nach dem Schreiben der neue, bis sie ihn bestätigt.

        Gerundet auf die Schrittweite des Felds: Die Anlage führt den
        Vorrat auf 100 Gramm genau, das Feld zeigt ganze Kilogramm.
        """
        if self._erwartet is not None:
            return self._erwartet
        wert = self.coordinator.zahl(self._quelle)
        if wert is None:
            return None
        schritt = self._attr_native_step
        return round(round(wert / schritt) * schritt, 6)

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        return {"gespeichert": "Anlage"}

    async def async_set_native_value(self, value: float) -> None:
        """Schreibt die Zahl auf die Anlage, siehe ETADataUpdateCoordinator.async_zahl_schreiben.

        Beim Puffervolumen meldet Home Assistant die Änderung eigens, siehe
        ETADataUpdateCoordinator.puffer_volumen_geschrieben. Ins Logbuch
        kommt sie wie jede, siehe logbuch.py.
        """
        kontext = self._context
        davor = self.coordinator.zahl(self._quelle)
        angezeigt = self.native_value
        await self.coordinator.async_zahl_schreiben(self._key, value)
        einheit = self.native_unit_of_measurement
        await logbuch.aenderung(
            self,
            logbuch.zahl_text(self.hass, angezeigt, einheit),
            logbuch.zahl_text(self.hass, value, einheit),
            kontext=kontext,
        )
        self._erwartet = float(value)
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        if self._quelle == "lager_maximum" and self.coordinator.lager_maximum_eingetragen:
            self.coordinator.lager_maximum_merken(0)
        if self._puffer and (davor is None or abs(davor - float(value)) >= 0.5):
            self.coordinator.puffer_volumen_geschrieben(self._puffer, davor, float(value))
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Gibt die Vorwegnahme auf, sobald die Anlage den Wert meldet."""
        if self._erwartet is not None:
            gemeldet = self.coordinator.zahl(self._quelle)
            if gemeldet is not None and abs(gemeldet - self._erwartet) < self._attr_native_step / 2:
                self._erwartet = None
            else:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self.coordinator, self._widerspruch, self._erwartet_seit
                )
                if vorbei:
                    self._erwartet = None
        super()._handle_coordinator_update()


class ETALagerMaximumEigen(CoordinatorEntity[ETADataUpdateCoordinator], NumberEntity):
    """Das Fassungsvermögen des Pelletlagers, wenn es nicht an die Anlage geschrieben werden kann.

    Das ist so, wenn die Anlage "Maximaler Vorrat" nicht führt oder nicht
    beschreibbar meldet - ältere Regelungen führen ihn gar nicht. Das Feld merkt sich seinen Wert dann in Home Assistant, siehe
    ETADataUpdateCoordinator.lager_maximum_merken; Füllstand und Sensor
    rechnen damit. Solange nichts eingetragen ist, zeigt es den Wert der
    Anlage, falls sie einen meldet. 0 verwirft den eigenen Wert wieder.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str, definition: dict) -> None:
        super().__init__(coordinator)
        self._quelle = definition["quelle"]
        self._attr_translation_key = definition["translation_key"]
        self._attr_icon = definition["icon"]
        self._attr_native_unit_of_measurement = definition["einheit"]
        self._attr_device_class = GERAETEKLASSEN.get(definition["einheit"])
        self._attr_native_step = definition["schritt"]
        self._attr_native_max_value = definition["grenzen"][1]
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> float | None:
        eigen = self.coordinator.lager_maximum_eigen
        return eigen if eigen is not None else self.coordinator.zahl(self._quelle)

    @property
    def extra_state_attributes(self) -> dict[str, str | float | None]:
        return {
            "gespeichert": "Home Assistant",
            "wert_der_anlage": self.coordinator.zahl(self._quelle),
        }

    async def async_set_native_value(self, value: float) -> None:
        if not self.native_min_value <= value <= self.native_max_value:
            raise HomeAssistantError(
                f"Nur zwischen {self.native_min_value:g} und {self.native_max_value:g} "
                f"{self.native_unit_of_measurement}"
            )
        self.coordinator.lager_maximum_merken(value)


class ETAPuffervolumenEigen(CoordinatorEntity[ETADataUpdateCoordinator], NumberEntity):
    """Das Volumen eines Puffers, wenn es nicht an die Anlage geschrieben werden kann.

    Beim älteren Funktionsblock "Puffer", der kein Gesamtvolumen führt, und
    beim PufferFlex, der es nicht beschreibbar meldet. Das Feld merkt sich seinen Wert
    dann in Home Assistant, siehe
    ETADataUpdateCoordinator.puffer_volumen_merken; die Prognose rechnet
    damit. Solange nichts eingetragen ist, zeigt es das Gesamtvolumen der
    Anlage, falls sie eines meldet. 0 verwirft den eigenen Wert wieder.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str, definition: dict) -> None:
        super().__init__(coordinator)
        self._quelle = definition["quelle"]
        self._puffer = definition["puffer"]
        self._attr_translation_key = definition["translation_key"]
        self._attr_icon = definition["icon"]
        self._attr_native_unit_of_measurement = definition["einheit"]
        self._attr_device_class = GERAETEKLASSEN.get(definition["einheit"])
        self._attr_native_step = definition["schritt"]
        self._attr_native_max_value = definition["grenzen"][1]
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> float | None:
        eigen = self.coordinator.puffer_volumen_eigen(self._puffer)
        return eigen if eigen is not None else self.coordinator.zahl(self._quelle)

    @property
    def extra_state_attributes(self) -> dict[str, str | float | None]:
        return {
            "gespeichert": "Home Assistant",
            "wert_der_anlage": self.coordinator.zahl(self._quelle),
        }

    async def async_set_native_value(self, value: float) -> None:
        if not self.native_min_value <= value <= self.native_max_value:
            raise HomeAssistantError(
                f"Nur zwischen {self.native_min_value:g} und {self.native_max_value:g} "
                f"{self.native_unit_of_measurement}"
            )
        self.coordinator.puffer_volumen_merken(self._puffer, value)


class ETAPelletPreis(CoordinatorEntity[ETADataUpdateCoordinator], NumberEntity):
    """Der Pelletpreis in Euro je Tonne - derselbe Wert wie im Formular unter Konfigurieren.

    Als Zahlenfeld lässt er sich nach einer Lieferung ändern, ohne die
    Einstellungen zu öffnen: auf der Geräteseite, aus der Karte oder
    zusammen mit der Aktion "Lieferung eintragen". Mit 0 gibt es keine
    Kostensensoren. Die Attribute nennen die eingetragenen Lieferungen,
    die zuletzt eingetragene zuerst.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_PELLET_PREIS
    _attr_native_step = 0.01
    _attr_native_unit_of_measurement = "EUR/t"
    _attr_translation_key = PELLET_PREIS_ZAHL
    _attr_icon = "mdi:currency-eur"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{PELLET_PREIS_ZAHL}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        """Der Preis steht in Home Assistant - er bleibt stellbar, auch wenn die Anlage fehlt."""
        return True

    @property
    def native_value(self) -> float:
        return self.coordinator.pellet_preis

    @property
    def extra_state_attributes(self) -> dict[str, list[dict]]:
        return {"lieferungen": self.coordinator.lieferungen[::-1]}

    async def async_set_native_value(self, value: float) -> None:
        if not self.native_min_value <= value <= self.native_max_value:
            raise HomeAssistantError(
                f"Nur zwischen {self.native_min_value:g} und {self.native_max_value:g} Euro je Tonne"
            )
        self.coordinator.pellet_preis_merken(value)
        self.async_write_ha_state()


class ETAHackgutKorrektur(CoordinatorEntity[ETADataUpdateCoordinator], NumberEntity):
    """Womit der Verbrauch des Hackgutkessels malgenommen wird, siehe const.CONF_HACKGUT_KORREKTUR.

    Zählt die Heizung 8 Tonnen und waren es in Wirklichkeit 10, ist 1,25
    richtig. An die Heizung geht nichts. Der Faktor gilt für die gewählte
    Einheit, Kilogramm und Kubikmeter haben je ihren eigenen, siehe
    const.CONF_HACKGUT_KORREKTUR_M3.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = MIN_HACKGUT_KORREKTUR
    _attr_native_max_value = MAX_HACKGUT_KORREKTUR
    _attr_native_step = 0.01
    _attr_translation_key = HACKGUT_KORREKTUR_ZAHL
    _attr_icon = "mdi:scale-balance"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{HACKGUT_KORREKTUR_ZAHL}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        """Der Faktor steht in Home Assistant - er bleibt stellbar, auch wenn die Anlage fehlt."""
        return True

    @property
    def native_value(self) -> float:
        return self.coordinator.verbrauch_faktor

    async def async_set_native_value(self, value: float) -> None:
        if not self.native_min_value <= value <= self.native_max_value:
            raise HomeAssistantError(
                f"Nur zwischen {self.native_min_value:g} und {self.native_max_value:g}"
            )
        self.coordinator.hackgut_korrektur_merken(value)
        self.async_write_ha_state()


class ETAFremderzeugerSchwelle(CoordinatorEntity[ETADataUpdateCoordinator], NumberEntity):
    """Ab welcher Temperatur seines Fühlers der Fremderzeuger den Kessel sperrt.

    Nur mit einem Temperaturfühler am Fremderzeuger, siehe
    const.CONF_FREMDERZEUGER_FUEHLER. Der Wert steht in Home Assistant; an
    die Anlage wird nichts geschrieben.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_FREMDERZEUGER_SCHWELLE
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "°C"
    _attr_translation_key = FREMDERZEUGER_SCHWELLE_ZAHL
    _attr_icon = "mdi:thermometer-lock"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = (
            f"eta_static_{coordinator.config_entry.entry_id}_{FREMDERZEUGER_SCHWELLE_ZAHL}"
        )
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        """Die Sperrtemperatur steht in Home Assistant - sie bleibt auch stellbar, wenn die Anlage fehlt."""
        return True

    @property
    def native_value(self) -> float | None:
        fremderzeuger = self.coordinator.fremderzeuger
        return fremderzeuger.schwelle if fremderzeuger is not None else None

    async def async_set_native_value(self, value: float) -> None:
        if not self.native_min_value <= value <= self.native_max_value:
            raise HomeAssistantError(
                f"Nur zwischen {self.native_min_value:g} und {self.native_max_value:g} °C"
            )
        self.coordinator.fremderzeuger_schwelle_merken(value)
        self.async_write_ha_state()
