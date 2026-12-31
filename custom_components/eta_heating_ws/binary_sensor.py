"""Binäre Zustände der ETA-Heizung."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import FREMDERZEUGER_HEIZT
from .coordinator import ETAConfigEntry, ETADataUpdateCoordinator
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Legt Verbindung, Störungsmelder und Wartungserinnerung an."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [ETAVerbindungBinarySensor(coordinator)]
    if coordinator.enable_errors:
        entities.append(ETAProblemBinarySensor(coordinator))
    if "aschebox_verbrauch" in coordinator.sensor_defs:
        entities.append(ETAAscheboxBinarySensor(coordinator))
    if "lager_vorrat" in coordinator.sensor_defs:
        entities.append(ETALagerBinarySensor(coordinator))
    if coordinator.fremderzeuger is not None:
        entities.append(ETAFremderzeugerHeizt(coordinator))
    ids_vorschlagen(coordinator.feste_ids, "binary_sensor", entities)
    geraete_zuordnen(coordinator, entities)
    async_add_entities(entities)


class ETABaseBinarySensor(
    CoordinatorEntity[ETADataUpdateCoordinator], BinarySensorEntity
):
    """Gemeinsame Basis aller binären Melder."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info

    def _zahl(self, key: str) -> float | None:
        """Der Messwert als Zahl, oder None wenn er fehlt oder Text ist."""
        reading = self.coordinator.data.get(key)
        if reading is None or reading.is_text or reading.value is None:
            return None
        return reading.value


class ETAVerbindungBinarySensor(ETABaseBinarySensor):
    """Meldet, ob die Heizung auf die Abfragen antwortet.

    Er selbst bleibt immer verfügbar - sonst stünde er genau dann auf
    "Nicht verfügbar", wenn die Heizung fehlt. Seit wann sie fehlt, sagt
    sein last_changed: Die Karte zeigt damit "Keine Verbindung seit …",
    der Blueprint "Heizung nicht erreichbar" meldet sich danach.
    """

    _attr_translation_key = "verbindung"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "verbindung")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.last_update_success)


class ETAProblemBinarySensor(ETABaseBinarySensor):
    """Meldet, ob an der Anlage mindestens eine Störung ansteht."""

    _attr_translation_key = "stoerung"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "stoerung")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.errors)

    @property
    def extra_state_attributes(self) -> dict:
        """Dieselben Meldungen wie am Zähler, damit beides zusammenpasst."""
        return {
            "anzahl": len(self.coordinator.errors),
            "fehler": [fehler.as_dict() for fehler in self.coordinator.errors],
            "hinweise": [hinweis.as_dict() for hinweis in self.coordinator.hinweise],
            "quittiert": [fehler.as_dict() for fehler in self.coordinator.quittiert],
        }


class ETAAscheboxBinarySensor(ETABaseBinarySensor):
    """Meldet, wenn die Aschebox geleert werden sollte.

    Verglichen werden zwei Werte der Anlage: die Menge seit der letzten
    Leerung und die dort eingestellte Schwelle. Fehlt einer davon, ist der
    Zustand unbekannt - "OK" wäre eine Behauptung ohne Grundlage.
    """

    _attr_translation_key = "aschebox_faellig"
    _attr_icon = "mdi:trash-can-outline"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "aschebox_faellig")

    @property
    def is_on(self) -> bool | None:
        verbrauch = self._zahl("aschebox_verbrauch")
        schwelle = self._zahl("aschebox_schwelle")
        if verbrauch is None or schwelle is None:
            return None
        if schwelle <= 0:
            return False
        return verbrauch >= schwelle

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "verbrauch": self._zahl("aschebox_verbrauch"),
            "schwelle": self._zahl("aschebox_schwelle"),
        }


class ETALagerBinarySensor(ETABaseBinarySensor):
    """Meldet, wenn der Vorrat im Pelletlager zur Neige geht.

    Die Warngrenze stammt aus der Anlage, wo sie auf den eigenen
    Lagerraum eingestellt ist. Fehlt Vorrat oder Grenze, ist der Zustand
    unbekannt.
    """

    _attr_translation_key = "lager_niedrig"
    _attr_icon = "mdi:silo"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "lager_niedrig")

    @property
    def is_on(self) -> bool | None:
        vorrat = self._zahl("lager_vorrat")
        grenze = self._zahl("lager_warngrenze")
        if vorrat is None or grenze is None:
            return None
        if grenze <= 0:
            return False
        return vorrat <= grenze

    @property
    def extra_state_attributes(self) -> dict:
        vorrat = self._zahl("lager_vorrat")
        maximum = self.coordinator.lager_fassungsvermoegen()
        fuellstand = None
        if vorrat is not None and maximum:
            fuellstand = round(vorrat / maximum * 100, 1)
        return {
            "vorrat": vorrat,
            "warngrenze": self._zahl("lager_warngrenze"),
            "fuellstand_prozent": fuellstand,
        }


class ETAFremderzeugerHeizt(BinarySensorEntity):
    """Ob der Fremderzeuger heizt - so, wie die Integration es bewertet.

    Aus seiner Entität, seinem Temperaturfühler oder beiden, siehe
    fremderzeuger.py. Danach richtet sich die Kesselsperre, und die Karte
    "ETA Übersicht" zeigt es an. Der Binärsensor hängt nicht an der
    Anlage und bleibt verfügbar, wenn sie fehlt. Die Attribute nennen,
    worauf die Bewertung beruht.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.HEAT
    _attr_translation_key = FREMDERZEUGER_HEIZT

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        self._fremderzeuger = coordinator.fremderzeuger
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{FREMDERZEUGER_HEIZT}"
        self._attr_device_info = coordinator.device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._fremderzeuger.beobachten(self.async_write_ha_state))

    @property
    def is_on(self) -> bool | None:
        return self._fremderzeuger.heizt

    @property
    def extra_state_attributes(self) -> dict:
        attribute: dict = {}
        if self._fremderzeuger.entitaet:
            attribute["entitaet"] = self._fremderzeuger.entitaet
        if self._fremderzeuger.fuehler:
            attribute["temperaturfuehler"] = self._fremderzeuger.fuehler
            attribute["sperrtemperatur"] = self._fremderzeuger.schwelle
        return attribute
