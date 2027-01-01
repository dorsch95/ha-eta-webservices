"""Hackgutverbrauch in Kubikmetern - gerechnet aus der Laufzeit der Austragschnecke.

Hackgut wird nach Schüttraummetern geliefert. Ein Hackgutkessel nennt die
Laufzeit seiner Austragschnecke, die Umdrehungen ihres Getriebes je Minute
und die Kubikzentimeter je Umdrehung. In fixtures/fub_hackgut.xml stehen
sie verkürzt: An einer gemeldeten Anlage liegen Getriebe und Kubikzentimeter
von Austragung und Stoker je eine Ebene tiefer, unter gleichen Namen.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

import eta_heating_ws
from eta_heating_ws import _statistik_ids, entitaet_vorgesehen
from eta_heating_ws import number as number_platform
from eta_heating_ws import select as select_platform
from eta_heating_ws.api import ETAValue
from eta_heating_ws.entitaets_ids import feste_ids
from eta_heating_ws.uebersicht import saison

from .test_hackgut import BLOCK, HACKGUT, Uhr, einrichten, hackgut, menu_hackgut  # noqa: F401

LAUFZEIT = f"{BLOCK}/0/0/12236"
GETRIEBE = f"{BLOCK}/14882/0/2227"
CM3 = f"{BLOCK}/14882/0/2237"
KG = {"pellet_verbrauch_heute", "pellet_verbrauch_woche", "pellet_verbrauch_jahr", "pellet_verbrauch_saison", "pellet_verbrauch_vorsaison"}
M3 = {"hackgut_volumen_heute", "hackgut_volumen_woche", "hackgut_volumen_jahr", "hackgut_volumen_saison", "hackgut_volumen_vorsaison"}


def stellen(hass, sekunden: float = 438983, getriebe: float = 7, cm3: float = 480, einheit: str = "") -> None:
    """Was die Heizung zu den drei Werten meldet, ab Werk wie an einer gemeldeten Anlage: 121 h 56 min, 7 U/min, 480 cm³."""
    hass.session.werte[LAUFZEIT] = {"value": str(sekunden), "str_value": "121h 56m", "unit": einheit}
    hass.session.werte[GETRIEBE] = {"value": str(getriebe), "str_value": str(getriebe), "unit": "U/min"}
    hass.session.werte[CM3] = {"value": str(cm3), "str_value": str(cm3), "unit": ""}
    for uri, wert in (("2226", 14), ("2236", 466)):
        hass.session.werte[f"{BLOCK}/14882/0/{uri}"] = {"value": str(wert), "str_value": str(wert), "unit": ""}


async def fuer_das_fenster(coordinator) -> dict:
    """Was die Karte für das Fenster "Heizsaison" bekommt, sobald gerechnet ist."""
    coordinator.saison.data = await coordinator.saison._async_update_data()
    return saison(coordinator)


@pytest.fixture
def anlage(hass, hackgut):
    stellen(hass)
    return hackgut


@pytest.fixture
def in_m3(anlage):
    anlage.options = {"hackgut_einheit": "m3"}
    return anlage


async def test_gefunden_werden_die_werte_der_austragung_nicht_die_des_stokers(hass, anlage):
    coordinator, _ = await einrichten(hass, anlage)
    assert {key: coordinator.discovered_uris[key] for key in ("hackgut_laufzeit", "hackgut_getriebe", "hackgut_cm3")} == {
        "hackgut_laufzeit": LAUFZEIT,
        "hackgut_getriebe": GETRIEBE,
        "hackgut_cm3": CM3,
    }
    assert coordinator.hackgut_volumen_moeglich


@pytest.mark.parametrize(
    ("sekunden", "getriebe", "cm3", "m3"),
    [(438983, 7, 480, 24.58), (2632 * 3600, 10, 1012, 1598.15), (0, 7, 480, 0.0)],
)
async def test_laufzeit_mal_umdrehungen_mal_kubikzentimeter(hass, anlage, sekunden, getriebe, cm3, m3):
    """Die ersten beiden Zeilen sind die Stände zweier gemeldeter Anlagen."""
    stellen(hass, sekunden, getriebe, cm3)
    coordinator, nach_schluessel = await einrichten(hass, anlage)
    assert coordinator.hackgut_volumen == pytest.approx(m3, abs=0.01)
    gesamt = nach_schluessel["hackgut_gesamtverbrauch"]
    assert gesamt.native_value == pytest.approx(m3, abs=0.01)
    assert (gesamt.native_unit_of_measurement, gesamt.device_class, gesamt.state_class) == (
        "m³",
        SensorDeviceClass.VOLUME,
        SensorStateClass.TOTAL_INCREASING,
    )
    assert gesamt.extra_state_attributes == {
        "laufzeit_austragschnecke": "121h 56m",
        "umdrehungen_je_minute": getriebe,
        "cm3_je_umdrehung": cm3,
    }
    assert gesamt.entity_id == "sensor.eta_heizung_hackgut_gesamtverbrauch"


@pytest.mark.parametrize(("einheit", "m3"), [("", 24.58), ("s", 24.58), ("h", 24.58 * 3600), ("min", 24.58 * 60), ("Tage", None)])
async def test_die_laufzeit_zaehlt_nur_in_einer_bekannten_einheit(hass, anlage, einheit, m3):
    stellen(hass, einheit=einheit)
    coordinator, _ = await einrichten(hass, anlage)
    assert coordinator.hackgut_volumen == (None if m3 is None else pytest.approx(m3, rel=0.001))


@pytest.mark.parametrize("fehlt", ["getriebe", "cm3", "laufzeit"])
async def test_ohne_einen_gueltigen_wert_gibt_es_keinen_stand(hass, anlage, fehlt):
    """Null Umdrehungen oder null Kubikzentimeter heißen: nicht eingestellt. Ein Stand von null wäre falsch."""
    if fehlt == "laufzeit":
        hass.session.werte[LAUFZEIT] = {"value": "0", "str_value": "---", "unit": ""}
    else:
        stellen(hass, **{fehlt: 0})
    coordinator, nach_schluessel = await einrichten(hass, anlage)
    assert coordinator.hackgut_volumen is None
    assert nach_schluessel["hackgut_gesamtverbrauch"].native_value is None


@pytest.mark.parametrize("ohne", ["12236", "14882/0/2227", "14882/0/2237"])
async def test_fehlt_einer_der_drei_im_menue_bleibt_alles_bei_kilogramm(hass, anlage, ohne):
    import re

    hass.session.menu = menu_hackgut(re.sub(rf'\s*<object uri="[^"]*/{ohne}" name="[^"]*" />', "", HACKGUT, count=1))
    anlage.options = {"hackgut_einheit": "m3"}
    coordinator, nach_schluessel = await einrichten(hass, anlage)
    assert not coordinator.hackgut_volumen_moeglich and not coordinator.hackgut_in_m3
    assert "hackgut_gesamtverbrauch" not in nach_schluessel
    assert KG <= set(nach_schluessel) and not M3 & set(nach_schluessel)
    auswahlen: list = []
    await select_platform.async_setup_entry(hass, anlage, auswahlen.extend)
    assert "hackgut_einheit" not in [a.translation_key for a in auswahlen]


async def test_ab_werk_bleibt_der_verbrauch_in_kilogramm(hass, anlage):
    coordinator, nach_schluessel = await einrichten(hass, anlage)
    assert not coordinator.hackgut_in_m3
    assert (coordinator.mengenzaehler, coordinator.verbrauchszaehler) == ("entaschung_verbrauch", "entaschung_verbrauch")
    assert KG <= set(nach_schluessel) and not M3 & set(nach_schluessel)
    assert nach_schluessel["pellet_verbrauch_heute"].native_unit_of_measurement == "kg"
    assert (await fuer_das_fenster(coordinator))["einheit"] == "kg"


async def test_in_kubikmetern_gibt_es_eigene_entitaeten(hass, in_m3):
    """Statt derer in Kilogramm. Dieselbe Entität mit neuer Einheit nähme die Langzeitstatistik nicht an."""
    coordinator, nach_schluessel = await einrichten(hass, in_m3)
    assert coordinator.hackgut_in_m3
    assert M3 <= set(nach_schluessel) and not KG & set(nach_schluessel)
    ids = feste_ids()["sensor"]
    for key in M3:
        sensor = nach_schluessel[key]
        assert (sensor.native_unit_of_measurement, sensor.device_class) == ("m³", SensorDeviceClass.VOLUME), key
        assert sensor.entity_id == ids[key] and sensor.entity_id.endswith("_m3"), key
        assert sensor.entity_id.removesuffix("_m3") == ids[key.replace("hackgut_volumen", "hackgut_verbrauch")], key
    assert (await fuer_das_fenster(coordinator))["einheit"] == "m³"


async def test_prognose_und_aschebox_bleiben_in_kilogramm(hass, in_m3):
    """So führt sie die Heizung: Die Aschebox wird nach Kilogramm geleert."""
    coordinator, nach_schluessel = await einrichten(hass, in_m3)
    assert (coordinator.mengenzaehler, coordinator.verbrauchszaehler) == ("hackgut_gesamtverbrauch", "entaschung_verbrauch")
    assert nach_schluessel["pellet_prognose_morgen"].native_unit_of_measurement == "kg"
    assert nach_schluessel["entaschung_verbrauch"].native_unit_of_measurement == "kg"
    hass.entity_registry.anlegen("sensor.asche", f"eta_static_{in_m3.entry_id}_entaschung_verbrauch", in_m3.entry_id)
    hass.entity_registry.anlegen("sensor.stand", f"eta_static_{in_m3.entry_id}_hackgut_gesamtverbrauch", in_m3.entry_id)
    assert coordinator.prognose._statistik_ids() == _statistik_ids(hass, in_m3, "entaschung_verbrauch") == ("sensor.asche", None)


async def test_die_heizsaison_rechnet_aus_dem_stand_in_kubikmetern(hass, in_m3, monkeypatch):
    from eta_heating_ws import saison as modul

    in_m3.options = {"hackgut_einheit": "m3", "hackgut_korrektur": 2.0, "hackgut_korrektur_m3": 0.5}
    coordinator, _ = await einrichten(hass, in_m3)
    hass.entity_registry.anlegen("sensor.stand", f"eta_static_{in_m3.entry_id}_hackgut_gesamtverbrauch", in_m3.entry_id)
    hass.entity_registry.anlegen("sensor.asche", f"eta_static_{in_m3.entry_id}_entaschung_verbrauch", in_m3.entry_id)
    assert coordinator.saison._statistik_ids() == ("sensor.stand", None)
    gefragt = []

    async def tageswerte(_hass, verbrauch_id, *_):
        gefragt.append(verbrauch_id)
        return {date(2026, 12, 1): 0.4, date(2026, 12, 2): 0.6}, {}

    monkeypatch.setattr(modul, "async_tageswerte", tageswerte)
    monkeypatch.setattr(modul.dt_util, "now", lambda *_: datetime(2026, 12, 27, 12, tzinfo=dt_util.UTC))
    ergebnis = await coordinator.saison._async_update_data()
    assert gefragt == ["sensor.stand"]
    assert ergebnis.verbrauch == pytest.approx(0.5), "mit dem Faktor für Kubikmeter, nicht dem für Kilogramm"


async def test_die_statistik_kommt_in_kubikmetern_zurueck(hass, monkeypatch):
    """Auch wenn jemand den Sensor in Home Assistant auf Liter umgestellt hat."""
    import sys
    from types import ModuleType, SimpleNamespace

    from eta_heating_ws import saison as modul

    gefragt = {}

    def statistik(_hass, _ab, _bis, ids, _schritt, einheiten, _arten):
        gefragt.update(einheiten)
        return {}

    class Recorder:
        async def async_add_executor_job(self, funktion, *argumente):
            return funktion(*argumente)

    recorder = ModuleType("homeassistant.components.recorder")
    recorder.get_instance = lambda _hass: Recorder()
    statistics = ModuleType("homeassistant.components.recorder.statistics")
    statistics.statistics_during_period = statistik
    monkeypatch.setitem(sys.modules, "homeassistant.components.recorder", recorder)
    monkeypatch.setitem(sys.modules, "homeassistant.components.recorder.statistics", statistics)
    await modul.async_tageswerte(SimpleNamespace(), "sensor.stand", None, datetime(2026, 7, 1, tzinfo=dt_util.UTC))
    assert (gefragt["mass"], gefragt["volume"]) == ("kg", "m³")


@pytest.fixture
async def heute(hass, in_m3, monkeypatch):
    """Der Sensor für den Verbrauch heute in Kubikmetern und eine Funktion, die die Laufzeit stellt."""
    uhr = Uhr(monkeypatch, datetime(2026, 12, 28, 6, tzinfo=dt_util.get_default_time_zone()))
    coordinator, nach_schluessel = await einrichten(hass, in_m3)
    sensor = nach_schluessel["hackgut_volumen_heute"]

    def laufzeit(stunden: float | None) -> float | None:
        coordinator.data["hackgut_laufzeit"] = (
            ETAValue(None, "---", "", False) if stunden is None else ETAValue(stunden * 3600, "x", "", False)
        )
        sensor._pruefen()
        wert = sensor.native_value
        return None if wert is None else round(wert, 4)

    return sensor, laufzeit, uhr


async def test_je_stunde_laufzeit_kommen_die_kubikmeter_der_schnecke_dazu(heute):
    """7 U/min mal 480 cm³ sind 0,2016 m³ je Stunde."""
    sensor, laufzeit, uhr = heute
    assert laufzeit(100) == 0
    assert laufzeit(101) == 0.2016
    assert laufzeit(None) is None
    assert laufzeit(102.5) == 0.504, "ein Aussetzer ändert nichts"
    uhr.jetzt += timedelta(days=1)
    assert laufzeit(103) == 0, "der neue Tag beginnt bei null"
    assert laufzeit(104) == 0.2016


async def test_der_stand_zaehlt_durch_ein_ruecksprung_ist_kein_verbrauch(heute):
    """Anders als der Verbrauch seit der Entaschung beginnt er nie von vorn. Springt er doch, zählt nur, was danach kommt."""
    sensor, laufzeit, _ = heute
    laufzeit(100)
    assert laufzeit(105) == 1.008
    assert laufzeit(3) == 0, "nach einem Tausch der Regelung etwa"
    assert laufzeit(4) == 0.2016
    assert sensor._zaehlt_durch


async def test_jede_einheit_hat_ihren_eigenen_korrekturfaktor(hass, in_m3, heute, monkeypatch):
    sensor, laufzeit, _ = heute
    coordinator = sensor.coordinator
    zahlen: list = []
    await number_platform.async_setup_entry(hass, in_m3, zahlen.extend)
    faktor = next(zahl for zahl in zahlen if zahl.translation_key == "hackgut_korrektur")
    monkeypatch.setattr(faktor, "async_write_ha_state", lambda: None)
    for name in ("saison", "prognose"):
        monkeypatch.setattr(getattr(coordinator, name), "async_request_refresh", _nichts)
    in_m3.options = {**in_m3.options, "hackgut_korrektur": 1.25}
    coordinator.hackgut_korrektur = 1.25
    assert faktor.native_value == 1.0, "der für Kubikmeter steht ab Werk auf 1"
    laufzeit(100)
    assert laufzeit(105) == 1.008
    await faktor.async_set_native_value(0.5)
    assert sensor.native_value == pytest.approx(0.504)
    assert (in_m3.options["hackgut_korrektur_m3"], in_m3.options["hackgut_korrektur"]) == (0.5, 1.25)
    assert (coordinator.verbrauch_faktor, coordinator.gewicht_faktor) == (0.5, 1.25), "die Prognose rechnet weiter mit dem für Kilogramm"


async def _nichts():
    return None


async def auswahl(hass, eintrag):
    alle: list = []
    await select_platform.async_setup_entry(hass, eintrag, alle.extend)
    eine = next(a for a in alle if a.translation_key == "hackgut_einheit")
    eine.hass = hass
    eine.async_write_ha_state = lambda: None
    return eine


async def test_die_auswahl_am_kessel_stellt_um_und_laedt_neu(hass, anlage):
    coordinator, _ = await einrichten(hass, anlage)
    eine = await auswahl(hass, anlage)
    assert (eine.options, eine.current_option, eine.available) == (["kg", "m3"], "kg", True)
    assert eine.entity_id == "select.eta_heizung_hackgutverbrauch_in"
    await eine.async_select_option("kg")
    assert getattr(hass.config_entries, "neu_laden_bestellt", 0) == 0 and "hackgut_einheit" not in anlage.options
    await eine.async_select_option("m3")
    assert anlage.options["hackgut_einheit"] == "m3"
    assert hass.config_entries.neu_laden_bestellt == 1
    assert hass.session.gesetzte_werte == [], "an die Heizung geht nichts"
    with pytest.raises(HomeAssistantError):
        await eine.async_select_option("liter")


async def test_am_pelletkessel_gibt_es_weder_stand_noch_auswahl(hass, entry):
    """Auch dort steht im Lager eine "Laufzeit Austragschnecke"."""
    entry.options = {"hackgut_einheit": "m3"}
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    coordinator = entry.runtime_data
    assert not coordinator.hackgut_volumen_moeglich and not coordinator.hackgut_in_m3
    assert coordinator.hackgut_volumen is None
    assert "hackgut_laufzeit" not in coordinator.discovered_uris
    alle: list = []
    await select_platform.async_setup_entry(hass, entry, alle.extend)
    assert "hackgut_einheit" not in [a.translation_key for a in alle]


async def test_ohne_austragung_im_kesselblock_zaehlen_die_drei_werte_nicht(hass, anlage):
    """Dann ist es kein Hackgutkessel, auch wenn der Block dieselben Kennungen führt."""
    anders = HACKGUT.replace('/0/0/12058" name="Austragung"', '/0/0/19999" name="Sonstiges"')
    assert anders != HACKGUT
    hass.session.menu = menu_hackgut(anders)
    anlage.options = {"hackgut_einheit": "m3"}
    coordinator, nach_schluessel = await einrichten(hass, anlage)
    assert not coordinator.hackgut
    assert not {"hackgut_laufzeit", "hackgut_getriebe", "hackgut_cm3"} & set(coordinator.discovered_uris)
    assert not coordinator.hackgut_volumen_moeglich and coordinator.hackgut_volumen is None
    assert "hackgut_gesamtverbrauch" not in nach_schluessel and not M3 & set(nach_schluessel)


@pytest.mark.parametrize("m3", [False, True])
def test_vorgesehen_ist_immer_nur_eine_der_beiden_einheiten(m3):
    def vorgesehen(key):
        return entitaet_vorgesehen(key, ["kessel"], False, hackgut_m3=m3)

    assert {vorgesehen(key) for key in KG} == {not m3}
    assert {vorgesehen(key) for key in M3} == {m3}
    assert vorgesehen("pellet_saison_vergleich") is True
    assert vorgesehen("hackgut_gesamtverbrauch") is True and vorgesehen("hackgut_einheit") is True
    assert entitaet_vorgesehen("hackgut_volumen_heute", ["kessel"], False, mit_zeitraeumen=False, hackgut_m3=True) is False
    assert entitaet_vorgesehen("hackgut_volumen_saison", ["puffer"], False, hackgut_m3=True) is False


async def test_beim_umstellen_verschwinden_die_entitaeten_der_anderen_einheit(hass, in_m3):
    for key in (*KG, *M3, "pellet_saison_vergleich", "hackgut_gesamtverbrauch"):
        hass.entity_registry.anlegen(f"sensor.{key}", f"eta_static_{in_m3.entry_id}_{key}", in_m3.entry_id)
    await einrichten(hass, in_m3)
    geblieben = {e.unique_id.removeprefix(f"eta_static_{in_m3.entry_id}_") for e in hass.entity_registry.eintraege.values()}
    assert not KG & geblieben
    assert {*M3, "pellet_saison_vergleich", "hackgut_gesamtverbrauch"} <= geblieben
