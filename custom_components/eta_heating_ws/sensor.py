"""Sensor-Entitäten für die ETA-Heizung."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import ASCHEBOX_PHASEN, DOMAIN, HACKGUT_GESAMT, HACKGUT_ZEITRAUM, PARTIKEL_BEIWERTE
from .coordinator import ETAConfigEntry, ETADataUpdateCoordinator, puffer_fuehler_schluessel
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen
from . import prognose
from . import weitere_werte as weitere
from .prognose_koordinator import ETAPrognoseKoordinator
from .saison import ETASaisonKoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Registriert alle Sensoren dieser Anlage."""
    coordinator = entry.runtime_data

    berechnet = {f"{k}_ladezustand": k for k in coordinator.puffer_mit_berechnetem_ladezustand}
    entities: list[SensorEntity] = [
        _messwert(coordinator, key, info)
        for key, info in coordinator.sensor_defs.items()
        if "platform" not in info
        and key not in berechnet
        and (key != "hackgut_anforderung" or _nennt_prozent(coordinator, key))
    ]
    entities.extend(
        ETAPufferLadezustandSensor(coordinator, komponente) for komponente in berechnet.values()
    )

    if not coordinator.fehlende_ausblenden or all(
        coordinator.sensor_defs.get(key, {}).get("uri")
        for key in ("aschebox_verbrauch", "aschebox_schwelle")
    ):
        entities.append(ETAAscheboxStatusSensor(coordinator))
    mit_kosten = coordinator.pellet_preis > 0 and not coordinator.hackgut
    if coordinator.hackgut_volumen_moeglich:
        entities.append(ETAHackgutVolumenSensor(coordinator))
    if coordinator.mit_zeitraeumen and coordinator.mengenzaehler:
        for zeitraum in ZEITRAEUME:
            entities.append(ETAPelletZeitraumSensor(coordinator, zeitraum))
            if mit_kosten:
                entities.append(ETAPelletZeitraumSensor(coordinator, zeitraum, kosten=True))
    if coordinator.saison is not None:
        entities.extend(
            ETASaisonSensor(coordinator.saison, coordinator, key)
            for key in SAISON
            if (not SAISON[key].get("kosten") or mit_kosten)
            and (SAISON[key].get("gradtage") or bool(SAISON[key].get("volumen")) == coordinator.hackgut_in_m3)
            and (not SAISON[key].get("gradtage") or coordinator.sensor_defs.get("aussentemperatur", {}).get("uri"))
        )
    if "lager_vorrat" in coordinator.sensor_defs:
        entities.append(ETALagerFuellstandSensor(coordinator))
    if coordinator.prognose is not None:
        schluessel = list(PROGNOSE)
        if "lager_vorrat" not in coordinator.sensor_defs:
            schluessel = [key for key in schluessel if not key.startswith("lager_")]
        if not _aschebox_mit_datum(hass, coordinator):
            schluessel.remove("aschebox_voll_am")
        entities.extend(
            ETAPrognoseSensor(coordinator.prognose, coordinator, key) for key in schluessel
        )
    if not coordinator.fehlende_ausblenden or coordinator.sensor_defs.get(
        "pellet_gesamtverbrauch", {}
    ).get("uri"):
        entities.append(_pellet_energie(coordinator))
    if coordinator.aschebox is not None:
        entities.append(ETAAscheboxPlanSensor(coordinator))
    if coordinator.enable_errors:
        entities.append(ETAErrorSensor(coordinator))

    ids_vorschlagen(coordinator.feste_ids, "sensor", entities)
    geraete_zuordnen(coordinator, entities)
    entities.extend(
        ETAWeitererWert(coordinator, key, eintrag)
        for key, eintrag in coordinator.weitere_werte.items()
    )
    async_add_entities(entities)


def _nennt_prozent(coordinator: ETADataUpdateCoordinator, key: str) -> bool:
    """Ob dieser Messwert in Prozent kommt. Ohne Antwort beim Start gilt es als ja."""
    wert = (coordinator.data or {}).get(key)
    return wert is None or (not wert.is_text and wert.unit == "%")


def _aschebox_mit_datum(hass: HomeAssistant, coordinator: ETADataUpdateCoordinator) -> bool:
    """Ob es "Aschebox voll am" gibt: nur mit beiden Werten der Aschebox und einer Schwelle über 0 kg.

    Hat die Anlage das Datum schon und wird die Schwelle später auf 0
    gestellt, bleibt die Entität ohne Wert bestehen. Sonst stünde sie in
    Home Assistant als nicht mehr bereitgestellt da.
    """
    if not all(
        coordinator.sensor_defs.get(key, {}).get("uri")
        for key in ("aschebox_verbrauch", "aschebox_schwelle")
    ):
        return False
    return not coordinator.aschebox_abgeschaltet or bool(
        er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, f"eta_static_{coordinator.config_entry.entry_id}_aschebox_voll_am"
        )
    )


def _messwert(coordinator: ETADataUpdateCoordinator, key: str, info: dict) -> SensorEntity:
    """Der Sensor zu einem Messwert der Anlage - oder sein Platzhalter mit "-".

    Einen Messwert ohne Adresse gibt es hier nur, solange fehlende Werte
    nicht ausgeblendet sind, siehe coordinator.build_sensor_defs.

    Ausnahme ist das Fassungsvermögen des Lagers: Es kann auch aus Home
    Assistant stammen und sich dort jederzeit ändern.
    """
    if key == "lager_maximum":
        return ETALagerMaximumSensor(coordinator, info)
    if info.get("uri") and info["component"] == "partikelabscheider" and key.endswith("_leistung"):
        return ETAPartikelLeistungSensor(coordinator, key, info)
    if info.get("nur_hackgut"):
        return ETAHackgutSensor(coordinator, key, info)
    return (ETAMeasurementSensor if info.get("uri") else ETAPlaceholderSensor)(
        coordinator, key, info
    )


def _pellet_energie(coordinator: ETADataUpdateCoordinator) -> SensorEntity:
    """Baut den Energiewert aus dem Gesamtverbrauch der Anlage.

    Führt eine Anlage den Gesamtverbrauch nicht - Hackgut- und
    Stückholzkessel messen ihren Verbrauch nicht -, entsteht ein
    Platzhalter mit "-", der sich dem Energie-Dashboard nicht anbietet.
    Mit ausgeblendeten fehlenden Werten entsteht dann gar nichts, siehe
    async_setup_entry.
    """
    if coordinator.sensor_defs.get("pellet_gesamtverbrauch", {}).get("uri"):
        return ETAPelletEnergySensor(
            coordinator, "pellet_energie_gesamt", "pellet_gesamtverbrauch"
        )
    return ETAPlaceholderSensor(
        coordinator,
        "pellet_energie_gesamt",
        {"translation_key": "pellet_energie_gesamt", "icon": "mdi:lightning-bolt"},
    )


def _nachkommastellen(coordinator: ETADataUpdateCoordinator, key: str) -> int:
    """So viele Nachkommastellen, wie die Anlage für diesen Wert angibt.

    Die Anlage nennt sie zu jedem Messwert (decPlaces), passend zu ihrer
    eigenen Messauflösung - beim Kesseldruck etwa zwei, bei Zählerständen
    in Kilogramm keine. Liegt beim Einrichten noch kein Wert vor, bleibt
    es bei einer Stelle.

    Legt die Sensordefinition die Stellen selbst fest (nachkommastellen),
    gilt das: Vorrat, Warngrenze und Fassungsvermögen des Pelletlagers
    stehen in ganzen Kilogramm da, auch wenn die Anlage sie auf 100 Gramm
    genau führt.
    """
    fest = coordinator.sensor_defs.get(key, {}).get("nachkommastellen")
    if fest is not None:
        return fest
    reading = (coordinator.data or {}).get(key)
    if reading is None or reading.is_text or reading.dec_places is None:
        return 1
    return max(0, min(reading.dec_places, 3))


def _einheit_der_anlage(coordinator: ETADataUpdateCoordinator, key: str) -> str | None:
    """Die Einheit, mit der die Anlage diesen Wert meldet - None ohne Messwert und bei Text."""
    reading = (coordinator.data or {}).get(key)
    if reading is None or reading.is_text or not reading.unit:
        return None
    return reading.unit


class ETABaseSensor(CoordinatorEntity[ETADataUpdateCoordinator], SensorEntity):
    """Gemeinsame Basis aller ETA-Sensoren."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info


class ETAMeasurementSensor(ETABaseSensor):
    """Ein von der Anlage gelesener Messwert.

    Die Einheit stammt fest aus der Sensordefinition, nicht aus der
    XML-Antwort: eine wechselnde Einheit verwirft die Langzeitstatistik.

    Die Ausnahme sind Werte mit einheit_der_anlage: Ihre Einheit ist an
    keinem Bericht belegt, sie kommt deshalb beim Einrichten von der
    Anlage. Solche Werte führen keine Langzeitstatistik.

    Werte mit einheiten (Strom und Wärme am Kessel) nehmen beim
    Einrichten die Einheit der Anlage, wenn sie eine davon ist - meldet
    die Anlage Wh statt kWh, rechnet Home Assistant richtig um. Sonst
    gilt die feste.
    """

    _missing_value = None

    def __init__(
        self,
        coordinator: ETADataUpdateCoordinator,
        key: str,
        info: dict,
    ) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = info["translation_key"]
        self._attr_icon = info["icon"]
        self._attr_device_class = info.get("device_class")
        self._attr_state_class = info.get("state_class")
        if info.get("ab_werk_aus"):
            self._attr_entity_registry_enabled_default = False

        if info.get("einheit_der_anlage"):
            self._attr_native_unit_of_measurement = _einheit_der_anlage(coordinator, key)
            if self._attr_native_unit_of_measurement:
                self._attr_suggested_display_precision = _nachkommastellen(coordinator, key)
        elif not info.get("is_string"):
            self._attr_native_unit_of_measurement = info.get("default_unit")
            if info.get("einheiten"):
                anlage = _einheit_der_anlage(coordinator, key)
                if anlage in info["einheiten"]:
                    self._attr_native_unit_of_measurement = anlage
            if info.get("suggested_unit"):
                self._attr_suggested_unit_of_measurement = info["suggested_unit"]
            self._attr_suggested_display_precision = _nachkommastellen(
                coordinator, key
            )

        self._position = info.get("position")
        self._zustaende = info.get("zustaende")
        if self._zustaende:
            self._attr_options = list(dict.fromkeys(self._zustaende.values()))

    @property
    def available(self) -> bool:
        """Ein Wert, der mehrfach ausbleibt, gilt als nicht erreichbar."""
        if not super().available:
            return False
        return self.coordinator.sensor_status(self._key) != "nicht_erreichbar"

    @property
    def extra_state_attributes(self) -> dict:
        """Status und Lage des Fühlers; ohne Messwert zusätzlich "anzeige": "-".

        Der Zustand selbst bleibt dann unbekannt - einen Strich nimmt Home
        Assistant bei einem Zahlenwert mit Einheit nicht an. Die Karte zeigt
        über "anzeige" trotzdem "-" statt "Unbekannt", etwa beim
        Restsauerstoff, solange die Lambdasonde bei "Bereit" aus ist.
        """
        status = self.coordinator.sensor_status(self._key)
        attribute = {"status": status}
        if status == "kein_messwert":
            attribute["anzeige"] = "-"
        if self._position:
            attribute["position"] = self._position
        return attribute

    @property
    def native_value(self):
        """Der Wert der Anlage. Schickt sie an der Stelle einer Zahl ein Wort, ist er unbekannt.

        Home Assistant nimmt einen Text bei einem Wert mit Einheit nicht an
        und legte die Entität sonst gar nicht erst an.
        """
        reading = self.coordinator.data.get(self._key)
        if reading is None:
            return self._missing_value
        if self._zustaende:
            return self.coordinator.zustand(self._key)
        if reading.is_text and (self.native_unit_of_measurement or self.state_class):
            return None
        return reading.display


class ETAWeitererWert(ETABaseSensor):
    """Ein frei aus dem Menübaum gewählter Wert, siehe weitere_werte.py.

    Die Integration kennt ihn nicht: Name, Art und Einheit stammen von der
    Anlage, so wie sie beim Auswählen gelesen wurden. Der Name ist der Weg
    im Menübaum und damit in jeder Sprache von Home Assistant gleich. Eine
    Zahl führt Langzeitstatistik und bekommt nach ihrer Einheit eine
    Geräteklasse, siehe weitere_werte.sensor_klassen. Ein Text zeigt, was
    die Anlage anzeigt.
    """

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str, eintrag: dict) -> None:
        super().__init__(coordinator, key)
        self._attr_name = weitere.bezeichnung(eintrag)
        self._uri = eintrag["uri"]
        self._zahl = bool(eintrag.get("zahl"))
        if self._zahl:
            self._attr_native_unit_of_measurement = eintrag.get("einheit") or None
            self._attr_device_class, self._attr_state_class = weitere.sensor_klassen(
                eintrag.get("einheit"), self._attr_name
            )
            if eintrag.get("stellen") is not None:
                self._attr_suggested_display_precision = max(0, min(int(eintrag["stellen"]), 3))

    @property
    def available(self) -> bool:
        """Ein Wert, der mehrfach ausbleibt, gilt als nicht erreichbar."""
        if not super().available:
            return False
        return self.coordinator.sensor_status(self._key) != "nicht_erreichbar"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Status, Adresse an der Anlage und wie oft der Wert gelesen wird, in Sekunden."""
        return {
            "status": self.coordinator.sensor_status(self._key),
            "adresse": self._uri,
            "abfrage_alle": self.coordinator.weiterer_wert_alle(self._key),
        }

    @property
    def native_value(self) -> float | str | None:
        return weitere.zustand(self.coordinator.data.get(self._key), self._zahl)


class ETAPartikelLeistungSensor(ETAMeasurementSensor):
    """Die Leistung eines Netzteils am Partikelabscheider.

    Als Attribute dazu "soll", "maximum" und "zustand", soweit die Anlage
    sie führt, siehe PARTIKEL_BEIWERTE - eigene Sensoren sind sie nicht.
    Der Zustand steht da, wie die Anlage ihn nennt.
    """

    @property
    def extra_state_attributes(self) -> dict:
        attribute = dict(super().extra_state_attributes)
        for art, name in PARTIKEL_BEIWERTE.items():
            wert = (self.coordinator.data or {}).get(f"partikelabscheider_{art}")
            if wert is None:
                continue
            if wert.is_text:
                if wert.text.strip():
                    attribute[name] = wert.text.strip()
            elif wert.value is not None:
                attribute[name] = wert.value
        return attribute


class ETAHackgutSensor(ETAMeasurementSensor):
    """Austragung oder Stoker eines Hackgutkessels: die Anforderung in Prozent oder der Zustand.

    Den Zustand nennt die Heizung in ihren Worten. Beide laufen immer nur
    kurz. Das Attribut "in_betrieb" sagt deshalb, ob der Kessel gerade
    Hackgut holt, siehe ETADataUpdateCoordinator.hackgut_in_betrieb. Danach
    richtet sich das Hackgutlager in der Karte. Mit "Austragung in
    Echtzeit" kommt "laeuft" dazu: ob sie sich in diesem Augenblick dreht.
    """

    @property
    def extra_state_attributes(self) -> dict:
        return {
            **super().extra_state_attributes,
            "in_betrieb": self.coordinator.hackgut_in_betrieb,
            **(
                {"laeuft": self.coordinator.hackgut_laeuft}
                if self.coordinator.hackgut_echtzeit_aktiv
                else {}
            ),
        }


class ETAHackgutVolumenSensor(ETABaseSensor):
    """Wie viele Kubikmeter Hackgut die Austragschnecke seit der Inbetriebnahme gefördert hat.

    Gerechnet aus drei Werten der Heizung, siehe
    ETADataUpdateCoordinator.hackgut_volumen. Die Attribute nennen sie,
    damit sich die Rechnung am Display nachvollziehen lässt. Den Sensor
    gibt es an jedem Hackgutkessel, der die drei Werte führt, auch wenn der
    Verbrauch in Kilogramm gezeigt wird: So hat die Langzeitstatistik den
    Verlauf schon, wenn jemand später auf Kubikmeter umstellt.
    """

    _attr_translation_key = HACKGUT_GESAMT
    _attr_icon = "mdi:screw-lag"
    _attr_device_class = SensorDeviceClass.VOLUME
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, HACKGUT_GESAMT)

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.sensor_status("hackgut_laufzeit") != "nicht_erreichbar"

    @property
    def native_value(self) -> float | None:
        return self.coordinator.hackgut_volumen

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        daten = self.coordinator.data or {}
        laufzeit = daten.get("hackgut_laufzeit")
        return {
            "laufzeit_austragschnecke": (laufzeit.text or None) if laufzeit is not None else None,
            "umdrehungen_je_minute": self.coordinator.zahl("hackgut_getriebe"),
            "cm3_je_umdrehung": self.coordinator.zahl("hackgut_cm3"),
        }


class ETAPlaceholderSensor(ETAMeasurementSensor):
    """Ein Messwert, den der Menübaum dieser Anlage nicht hergibt.

    Die Entität entsteht trotzdem und zeigt dauerhaft "-", damit
    Dashboards und Automatisierungen nicht je nach Anlage ins Leere
    zeigen. Einheit, Geräte- und Zustandsklasse bleiben leer - Home
    Assistant lehnt einen Sensor mit numerischer Geräteklasse und dem
    Zustand "-" sonst ab.

    Wer fehlende Werte ausblendet, bekommt keinen Platzhalter, siehe
    const.CONF_FEHLENDE_AUSBLENDEN.
    """

    _attr_device_class = None
    _attr_state_class = None
    _attr_native_unit_of_measurement = None
    _attr_suggested_display_precision = None

    def __init__(
        self,
        coordinator: ETADataUpdateCoordinator,
        key: str,
        info: dict,
    ) -> None:
        super().__init__(coordinator, key, info)
        self._attr_device_class = None
        self._attr_state_class = None
        self._attr_native_unit_of_measurement = None
        self._attr_suggested_unit_of_measurement = None
        self._attr_suggested_display_precision = None
        self._attr_options = None

    @property
    def native_value(self) -> str:
        return "-"


class ETAAscheboxStatusSensor(ETABaseSensor):
    """Kombinierte Anzeige "Verbrauch/Schwellwert", z.B. "459/1000kg".

    Ist die Aschebox an der Heizung abgeschaltet, steht nur der Verbrauch
    seit dem Leeren da, siehe ETADataUpdateCoordinator.aschebox_abgeschaltet.

    Die Einheit steckt im Text selbst, weil ein Textwert keine
    unit_of_measurement tragen darf.

    Führt die Anlage einen der beiden Werte gar nicht - ein Kessel ohne
    Aschebox, oder gar kein Kessel-Block -, steht dort "-" wie bei jedem
    Messwert, den die Anlage nicht kennt, statt "Unbekannt". Mit
    ausgeblendeten fehlenden Werten entsteht der Sensor dann nicht.
    """

    _attr_icon = "mdi:trash-can"
    _attr_translation_key = "aschebox_status"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "aschebox_status")

    @property
    def native_value(self):
        defs = self.coordinator.sensor_defs
        if not all(defs.get(key, {}).get("uri") for key in ("aschebox_verbrauch", "aschebox_schwelle")):
            return "-"
        verbrauch = self.coordinator.data.get("aschebox_verbrauch")
        schwelle = self.coordinator.data.get("aschebox_schwelle")
        if verbrauch is None or schwelle is None:
            return None
        try:
            if self.coordinator.aschebox_abgeschaltet:
                return f"{float(verbrauch.value):.0f} kg"
            return f"{float(verbrauch.value):.0f}/{float(schwelle.value):.0f}kg"
        except (TypeError, ValueError):
            return None


class ETAAscheboxPlanSensor(SensorEntity):
    """In welchem Schritt der Aschebox-Plan gerade ist, siehe aschebox.py.

    Die Attribute nennen die gewünschte Zeit, wann der Kessel ausgeht und
    wie lange Glutabbrand und Entaschung zuletzt gedauert haben.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "aschebox_plan"
    _attr_icon = "mdi:delete-clock"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(ASCHEBOX_PHASEN)
    _attr_should_poll = False

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        self._key = "aschebox_plan"
        self._plan = coordinator.aschebox
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_aschebox_plan"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> str:
        return self._plan.phase

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        aktiv = self._plan.phase != "aus"
        gelernt = self._plan.gelernt
        return {
            "ziel": self._plan.ziel.isoformat() if aktiv and self._plan.ziel else None,
            "abschalten_um": (
                self._plan.abschalten_um.isoformat() if aktiv and self._plan.abschalten_um else None
            ),
            "vorlauf_minuten": round(self._plan.dauer.total_seconds() / 60),
            "gemessen_minuten": None if gelernt is None else round(gelernt.total_seconds() / 60),
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._plan.zuhoeren(self._geaendert))

    @callback
    def _geaendert(self) -> None:
        self.async_write_ha_state()


class ETALagerMaximumSensor(ETAMeasurementSensor):
    """Das Fassungsvermögen des Pelletlagers, mit dem der Füllstand rechnet.

    Der Wert der Anlage - außer das Zahlenfeld "Lager Fassungsvermögen" hat
    sich einen in Home Assistant gemerkt, siehe
    ETADataUpdateCoordinator.lager_maximum_eigen. Ältere Regelungen melden
    gar kein Fassungsvermögen: Dort bleibt der Sensor unbekannt, bis im
    Zahlenfeld eines steht. Woher der Wert stammt und was die Anlage
    meldet, steht in den Attributen.
    """

    def __init__(self, coordinator: ETADataUpdateCoordinator, info: dict) -> None:
        super().__init__(coordinator, "lager_maximum", info)
        self._attr_suggested_display_precision = 0

    @property
    def native_value(self):
        eigen = self.coordinator.lager_maximum_eigen
        return eigen if eigen is not None else super().native_value

    @property
    def extra_state_attributes(self) -> dict:
        attribute = {
            **super().extra_state_attributes,
            "quelle": self.coordinator.lager_fassungsvermoegen_quelle(),
            "wert_der_anlage": self.coordinator.zahl("lager_maximum"),
        }
        if self.native_value is None:
            attribute["anzeige"] = "-"
        elif self.coordinator.lager_maximum_eigen is not None:
            attribute.pop("anzeige", None)
        return attribute


class ETALagerFuellstandSensor(ETABaseSensor):
    """Wie voll das Pelletlager ist, in Prozent vom Fassungsvermögen.

    Der Vorrat stammt aus der Anlage. Das Fassungsvermögen auch - "Maximaler
    Vorrat", den der Nutzer dort für seinen Lagerraum eingestellt hat -,
    außer es ist in den Einstellungen eingetragen, siehe
    ETADataUpdateCoordinator.lager_fassungsvermoegen. Die Lager-Kachel
    wählt nach dem Füllstand ihr Bild.
    """

    _attr_icon = "mdi:silo"
    _attr_translation_key = "lager_fuellstand"
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "lager_fuellstand")

    @property
    def native_value(self):
        vorrat_kg = self.coordinator.zahl("lager_vorrat")
        maximum_kg = self.coordinator.lager_fassungsvermoegen()
        if vorrat_kg is None or maximum_kg is None:
            return None
        return round(max(0.0, vorrat_kg / maximum_kg * 100))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "fassungsvermoegen": self.coordinator.lager_fassungsvermoegen(),
            "fassungsvermoegen_quelle": self.coordinator.lager_fassungsvermoegen_quelle(),
        }


class ETAPufferLadezustandSensor(ETABaseSensor):
    """Ladezustand eines Puffers in Prozent, gerechnet aus seinen Fühlern.

    Für Puffer, deren Ladezustand die Anlage nicht führt, siehe
    ETADataUpdateCoordinator.puffer_mit_berechnetem_ladezustand. Gerechnet
    wird nach prognose.puffer_ladezustand; die Spanne steht in den
    Attributen. Fehlt ein Fühler, bleibt der Wert leer, statt schief zu
    sein. Der Sensor trägt Schlüssel und Namen des gelesenen Ladezustands -
    Karten und Automatisierungen finden ihn an derselben Stelle.
    """

    _attr_icon = "mdi:battery-charging-60"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: ETADataUpdateCoordinator, komponente: str) -> None:
        super().__init__(coordinator, f"{komponente}_ladezustand")
        self._attr_translation_key = f"{komponente}_ladezustand"
        self._fuehler = puffer_fuehler_schluessel(coordinator.discovered_uris, komponente)

    @property
    def native_value(self) -> float | None:
        werte = prognose.puffer_temperaturen(self.coordinator.data, self._fuehler)
        ladezustand = prognose.puffer_ladezustand(werte)
        return round(ladezustand, 1) if ladezustand is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "berechnet": True,
            "leer_bei": prognose.PUFFER_BEZUG,
            "voll_bei": prognose.PUFFER_VOLL,
            "fuehler": len(self._fuehler),
        }


ZEITRAEUME = ("heute", "woche", "jahr")
"""Die Zeiträume, für die Verbrauch und Kosten gezählt werden."""


def zeitraum_beginn(zeitraum: str, jetzt: datetime) -> datetime:
    """Der Beginn des laufenden Zeitraums in Ortszeit.

    Heute beginnt um Mitternacht, die Woche am Montag, das Jahr am
    1. Januar.
    """
    tag = jetzt.date()
    if zeitraum == "woche":
        tag -= timedelta(days=tag.weekday())
    elif zeitraum == "jahr":
        tag = date(tag.year, 1, 1)
    return dt_util.start_of_local_day(tag)


class _Zaehlerstand(ExtraStoredData):
    """Was ein Zeitraum-Sensor über einen Neustart hinweg behalten muss."""

    def __init__(
        self,
        beginn: datetime | None,
        basis: float | None,
        davor: float = 0.0,
        zuletzt: float | None = None,
        zaehler: str | None = None,
    ) -> None:
        self.beginn = beginn
        self.basis = basis
        self.davor = davor
        self.zuletzt = zuletzt
        self.zaehler = zaehler

    def as_dict(self) -> dict[str, Any]:
        return {
            "beginn": self.beginn.isoformat() if self.beginn else None,
            "basis": self.basis,
            "davor": self.davor,
            "zuletzt": self.zuletzt,
            "zaehler": self.zaehler,
        }


VON_VORN = 0.9
"""Fällt ein Zähler unter diesen Teil seines letzten Stands, hat er neu begonnen.

Dieselbe Grenze zieht die Langzeitstatistik von Home Assistant.
"""


class ETAPelletZeitraumSensor(ETABaseSensor, RestoreEntity):
    """Verbrauch oder Kosten seit Beginn des Tages, der Woche, des Jahres.

    Grundlage ist der Zähler aus ETADataUpdateCoordinator.verbrauchszaehler.
    Zu Beginn jedes Zeitraums merkt sich der Sensor dessen Stand; angezeigt
    wird der Zuwachs seitdem. Den gemerkten Stand behält er über einen
    Neustart von Home Assistant hinweg. Beim ersten Einrichten beginnt die
    Zählung mit dem Einrichten, nicht rückwirkend.

    Der Gesamtverbrauch springt nie zurück. Der Verbrauch seit der
    Entaschung beginnt mit jeder Entaschung bei null: Was bis dahin
    verbrannt ist, steht dann in _davor und zählt weiter mit. So auch, wenn
    die Anlage nach einem Neustart über einen anderen Zähler rechnet.

    Die Kosten rechnen den Verbrauch mit dem eingestellten Pelletpreis in
    Euro je Tonne um.

    Am Hackgutkessel mit gewählten Kubikmetern rechnet der Sensor aus dem
    Stand der Austragschnecke, siehe
    ETADataUpdateCoordinator.hackgut_volumen, und ist eine eigene Entität.
    Der Stand zählt durch wie ein Gesamtverbrauch.
    """

    _attr_state_class = SensorStateClass.TOTAL

    def __init__(
        self, coordinator: ETADataUpdateCoordinator, zeitraum: str, kosten: bool = False
    ) -> None:
        volumen = coordinator.hackgut_in_m3 and not kosten
        key = (
            f"{HACKGUT_ZEITRAUM}_{zeitraum}"
            if volumen
            else f"pellet_{'kosten' if kosten else 'verbrauch'}_{zeitraum}"
        )
        super().__init__(coordinator, key)
        self._attr_translation_key = coordinator.verbrauch_schluessel(key)
        self._zaehler = coordinator.mengenzaehler
        self._zaehlt_durch = self._zaehler in ("pellet_gesamtverbrauch", HACKGUT_GESAMT)
        self._zeitraum = zeitraum
        self._kosten = kosten
        self._beginn: datetime | None = None
        self._basis: float | None = None
        self._davor = 0.0
        self._zuletzt: float | None = None
        if kosten:
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_native_unit_of_measurement = "EUR"
            self._attr_suggested_display_precision = 2
            self._attr_icon = "mdi:cash"
        elif volumen:
            self._attr_device_class = SensorDeviceClass.VOLUME
            self._attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
            self._attr_suggested_display_precision = 2
            self._attr_icon = "mdi:fire"
        else:
            self._attr_device_class = SensorDeviceClass.WEIGHT
            self._attr_native_unit_of_measurement = "kg"
            self._attr_suggested_display_precision = 0
            self._attr_icon = "mdi:fire"

    def _gesamt(self) -> float | None:
        return self.coordinator.zaehlerstand(self._zaehler)

    def _pruefen(self) -> None:
        """Beginnt bei Bedarf einen neuen Zeitraum, erkennt einen geleerten Zähler."""
        beginn = zeitraum_beginn(self._zeitraum, dt_util.now())
        gesamt = self._gesamt()
        if self._beginn != beginn:
            self._beginn = beginn
            self._basis = gesamt
            self._davor = 0.0
        elif self._basis is None:
            self._basis = gesamt
        elif gesamt is not None and not self._zaehlt_durch:
            if self._zuletzt is not None and gesamt < self._zuletzt * VON_VORN:
                self._davor += max(0.0, self._zuletzt - self._basis)
                self._basis = 0.0
        elif gesamt is not None and gesamt < self._basis:
            self._basis = gesamt
        if gesamt is not None:
            self._zuletzt = gesamt

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        gespeichert = await self.async_get_last_extra_data()
        if gespeichert is not None:
            daten = gespeichert.as_dict()
            if daten.get("beginn"):
                self._beginn = dt_util.parse_datetime(daten["beginn"])
            self._basis = daten.get("basis")
            self._davor = daten.get("davor") or 0.0
            self._zuletzt = daten.get("zuletzt")
            if daten.get("zaehler") not in (None, self._zaehler):
                self._davor += max(0.0, (self._zuletzt or 0.0) - (self._basis or 0.0))
                self._basis = self._zuletzt = None
        self._pruefen()
        self.async_on_remove(
            async_track_time_change(
                self.hass, self._neuer_tag, hour=0, minute=0, second=5
            )
        )

    @callback
    def _neuer_tag(self, _jetzt: datetime) -> None:
        """Um Mitternacht auf null, auch wenn die Anlage gerade schweigt."""
        self._pruefen()
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._pruefen()
        super()._handle_coordinator_update()

    @property
    def extra_restore_state_data(self) -> _Zaehlerstand:
        return _Zaehlerstand(self._beginn, self._basis, self._davor, self._zuletzt, self._zaehler)

    @property
    def last_reset(self) -> datetime | None:
        return self._beginn

    @property
    def native_value(self) -> float | None:
        gesamt = self._gesamt()
        if gesamt is None or self._basis is None:
            return None
        verbrauch = self._davor + max(0.0, gesamt - self._basis)
        if self._kosten:
            return round(verbrauch * self.coordinator.pellet_preis / 1000, 2)
        return verbrauch * self.coordinator.verbrauch_faktor


class ETAErrorSensor(ETABaseSensor):
    """Zeigt, wie viele Fehler an der Anlage anstehen.

    Die Meldungen stehen in den Attributen, mit Funktionsblock, Priorität
    und Zeitpunkt. Was die Anlage über eine gewöhnliche Funktion meldet,
    zählt nicht mit und steht dort unter hinweise.
    """

    _attr_translation_key = "aktive_fehler"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        super().__init__(coordinator, "aktive_fehler")

    @property
    def icon(self) -> str:
        return "mdi:alert-circle" if self.coordinator.errors else "mdi:check-circle"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.errors)

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "fehler": [fehler.as_dict() for fehler in self.coordinator.errors],
            "hinweise": [hinweis.as_dict() for hinweis in self.coordinator.hinweise],
            "quittiert": [fehler.as_dict() for fehler in self.coordinator.quittiert],
        }


class ETAPelletEnergySensor(ETABaseSensor):
    """Rechnet den Gesamtverbrauch in Kilogramm in Energie um.

    Das Energie-Dashboard nimmt nur Quellen an, die Energie in kWh als
    aufsummierenden Zähler liefern.
    """

    _attr_icon = "mdi:lightning-bolt"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "kWh"
    _attr_suggested_display_precision = 0

    def __init__(
        self, coordinator: ETADataUpdateCoordinator, key: str, quelle: str
    ) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        self._quelle = quelle

    @property
    def native_value(self):
        verbrauch = self.coordinator.data.get(self._quelle)
        if verbrauch is None:
            return None
        try:
            return float(verbrauch.value) * self.coordinator.pellet_kwh_per_kg
        except (TypeError, ValueError):
            return None


def _datum(wert: date | None) -> str | None:
    return wert.isoformat() if wert else None


def _deutsch(wert: date | None) -> str | None:
    return wert.strftime("%d.%m.%Y") if wert else None


def _gerundet(wert: float | None, stellen: int = 1) -> float | None:
    return round(wert, stellen) if wert is not None else None


PROGNOSE = {
    "pellet_prognose_morgen": {
        "icon": "mdi:crystal-ball",
        "device_class": SensorDeviceClass.WEIGHT,
        "unit": "kg",
        "wert": lambda e: _gerundet(e.morgen_kg),
    },
    "pellet_prognose_treffsicherheit": {
        "icon": "mdi:bullseye-arrow",
        "unit": "%",
        "wert": lambda e: e.treffsicherheit,
    },
    "pellet_prognose_status": {
        "icon": "mdi:school-outline",
        "category": EntityCategory.DIAGNOSTIC,
        "wert": lambda e: e.status,
    },
    "lager_reicht_bis": {
        "icon": "mdi:calendar-end",
        "device_class": SensorDeviceClass.DATE,
        "wert": lambda e: e.reicht_bis,
    },
    "lager_bestellen_bis": {
        "icon": "mdi:cart-arrow-down",
        "device_class": SensorDeviceClass.DATE,
        "wert": lambda e: e.bestellen_bis,
    },
    "lager_reichweite": {
        "icon": "mdi:timer-sand",
        "device_class": SensorDeviceClass.DURATION,
        "unit": UnitOfTime.DAYS,
        "wert": lambda e: e.reichweite_tage,
    },
    "aschebox_voll_am": {
        "icon": "mdi:calendar-alert",
        "device_class": SensorDeviceClass.DATE,
        "wert": lambda e: e.aschebox_voll_am,
    },
}
"""Die Sensoren der Verbrauchsprognose.

Die mit lager_ gibt es nur mit einem Lager, aschebox_voll_am nur, wenn
die Anlage den Verbrauch seit dem Leeren und die Menge bis zum Leeren führt.
"""


SAISON = {
    "pellet_verbrauch_saison": {"wert": "verbrauch", "icon": "mdi:fire"},
    "pellet_verbrauch_vorsaison": {"wert": "verbrauch_vorsaison", "icon": "mdi:fire", "vorsaison": True},
    "pellet_kosten_saison": {"wert": "verbrauch", "icon": "mdi:cash", "kosten": True},
    "pellet_kosten_vorsaison": {
        "wert": "verbrauch_vorsaison",
        "icon": "mdi:cash",
        "kosten": True,
        "vorsaison": True,
    },
    "pellet_saison_vergleich": {"wert": "vergleich", "icon": "mdi:scale-balance", "gradtage": True},
    f"{HACKGUT_ZEITRAUM}_saison": {"wert": "verbrauch", "icon": "mdi:fire", "volumen": True},
    f"{HACKGUT_ZEITRAUM}_vorsaison": {
        "wert": "verbrauch_vorsaison",
        "icon": "mdi:fire",
        "vorsaison": True,
        "volumen": True,
    },
}
"""Die Sensoren des Heizsaison-Rückblicks, siehe saison.py.

wert: das Feld des Rückblicks. kosten: der Verbrauch mal Pelletpreis,
nur mit Pelletpreis. vorsaison: die Saison davor. gradtage: braucht die
Außentemperatur. volumen: in Kubikmetern, nur am Hackgutkessel und statt
des Verbrauchs in Kilogramm, siehe const.CONF_HACKGUT_EINHEIT.
"""


class ETASaisonSensor(CoordinatorEntity[ETASaisonKoordinator], SensorEntity):
    """Ein Wert des Heizsaison-Rückblicks: Verbrauch, Kosten oder Vergleich zum Vorjahr.

    Die Kosten rechnen mit dem heutigen Pelletpreis, auch für die
    Vorsaison - welchen Preis jede einzelne Tonne damals hatte, weiß die
    Integration nicht sicher. Die Attribute nennen die Saison und, wo es
    passt, wie vollständig die Statistik ist und woraus der Vergleich
    entsteht.
    """

    _attr_has_entity_name = True

    def __init__(
        self, saison: ETASaisonKoordinator, haupt: ETADataUpdateCoordinator, key: str
    ) -> None:
        super().__init__(saison)
        self._haupt = haupt
        self._art = SAISON[key]
        self._attr_translation_key = haupt.verbrauch_schluessel(key)
        self._attr_unique_id = f"eta_static_{haupt.config_entry.entry_id}_{key}"
        self._attr_device_info = haupt.device_info
        self._attr_icon = self._art["icon"]
        if self._art.get("kosten"):
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_native_unit_of_measurement = "EUR"
            self._attr_suggested_display_precision = 0
        elif self._art.get("gradtage"):
            self._attr_native_unit_of_measurement = "%"
            self._attr_suggested_display_precision = 1
        elif self._art.get("volumen"):
            self._attr_device_class = SensorDeviceClass.VOLUME
            self._attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
            self._attr_suggested_display_precision = 1
        else:
            self._attr_device_class = SensorDeviceClass.WEIGHT
            self._attr_native_unit_of_measurement = "kg"
            self._attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        rueckblick = self.coordinator.data
        if rueckblick is None:
            return None
        wert = getattr(rueckblick, self._art["wert"])
        if wert is None or not self._art.get("kosten"):
            return wert
        return round(wert * self._haupt.pellet_preis / 1000, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        rueckblick = self.coordinator.data
        if rueckblick is None:
            return None
        attribute: dict[str, Any] = {
            "saison": rueckblick.vorsaison if self._art.get("vorsaison") else rueckblick.saison
        }
        if self._art.get("vorsaison"):
            attribute["vollstaendig"] = rueckblick.vorsaison_vollstaendig
            if rueckblick.daten_ab is not None:
                attribute["statistik_ab"] = rueckblick.daten_ab.isoformat()
        if self._art.get("gradtage"):
            attribute.update(
                {
                    "heizgradtage": rueckblick.gradtage,
                    "heizgradtage_vorjahr": rueckblick.gradtage_vorjahr,
                    "vergleich_ab": (
                        rueckblick.vergleich_ab.isoformat() if rueckblick.vergleich_ab else None
                    ),
                    "verbrauch": rueckblick.verbrauch_vergleich,
                    "verbrauch_vorjahr": rueckblick.verbrauch_vorjahr_bis_heute,
                    **rueckblick.details,
                }
            )
        return attribute


class ETAPrognoseSensor(CoordinatorEntity[ETAPrognoseKoordinator], SensorEntity):
    """Ein Wert der selbstlernenden Verbrauchsprognose.

    Hängt am Prognose-Koordinator, der stündlich rechnet, gehört aber zum
    selben Gerät wie alle anderen Entitäten der Anlage. Solange das Modell
    noch lernt, bleiben die Werte leer und der Status sagt, worauf es
    wartet.
    """

    _attr_has_entity_name = True

    def __init__(
        self,
        prognose: ETAPrognoseKoordinator,
        haupt: ETADataUpdateCoordinator,
        key: str,
    ) -> None:
        super().__init__(prognose)
        self._key = key
        art = PROGNOSE[key]
        self._wert = art["wert"]
        self._attr_translation_key = haupt.verbrauch_schluessel(key)
        self._attr_unique_id = f"eta_static_{haupt.config_entry.entry_id}_{key}"
        self._attr_device_info = haupt.device_info
        self._attr_icon = art["icon"]
        self._attr_device_class = art.get("device_class")
        self._attr_native_unit_of_measurement = art.get("unit")
        self._attr_entity_category = art.get("category")
        if art.get("unit"):
            self._attr_suggested_display_precision = 0

    @property
    def native_value(self):
        if self.coordinator.data is None:
            return "startet" if self._key == "pellet_prognose_status" else None
        return self._wert(self.coordinator.data)

    @property
    def icon(self) -> str:
        if self._key == "pellet_prognose_status":
            bereit = self.coordinator.data is not None and self.coordinator.data.bereit
            return "mdi:check-circle-outline" if bereit else "mdi:school-outline"
        return self._attr_icon

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        e = self.coordinator.data
        if e is None:
            return None
        if self._key == "pellet_prognose_morgen":
            return {
                "temperatur": _gerundet(e.morgen_temperatur),
                "quelle": e.morgen_quelle,
            }
        if self._key == "pellet_prognose_treffsicherheit":
            return {
                "verglichene_tage": e.verglichene_tage,
                "gestern_prognose_kg": _gerundet(e.gestern_prognose),
                "gestern_tatsaechlich_kg": _gerundet(e.gestern_tatsaechlich),
            }
        if self._key == "pellet_prognose_status":
            m = e.modell
            return {
                "lerntage": e.lerntage,
                "heiztage": e.heiztage,
                "grundlast_kg_je_tag": _gerundet(m.grundlast) if m else None,
                "kg_je_grad_kaelter": _gerundet(m.faktor, 2) if m else None,
                "heizgrenze": _gerundet(m.heizgrenze) if m else None,
                "ausreisser": m.ausreisser if m else None,
                "standort_waermer_als_mittel": _gerundet(e.klima_abweichung),
                "wetter": self.coordinator.wetter_id,
                "vorhersage_tage": self.coordinator.vorhersage_tage,
                "puffer_ausgeglichene_tage": self.coordinator.puffer_tage,
            }
        if self._key == "lager_reicht_bis":
            attribute = {
                "datum": _deutsch(e.reicht_bis),
                "fruehestens": _datum(e.reicht_fruehestens),
                "spaetestens": _datum(e.reicht_spaetestens),
            }
            if e.ueber_horizont:
                attribute["hinweis"] = "reicht länger als zwei Jahre"
            return attribute
        if self._key == "lager_bestellen_bis":
            return {
                "datum": _deutsch(e.bestellen_bis),
                "fruehestens": _datum(e.bestellen_fruehestens),
                "spaetestens": _datum(e.bestellen_spaetestens),
            }
        if self._key == "aschebox_voll_am":
            return {
                "datum": _deutsch(e.aschebox_voll_am),
                "fruehestens": _datum(e.aschebox_fruehestens),
                "spaetestens": _datum(e.aschebox_spaetestens),
            }
        return None
