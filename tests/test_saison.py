"""Heizsaison-Rückblick: Pellets und Kosten je Saison, Vergleich zum Vorjahr ohne den Einfluss der Kälte."""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from eta_heating_ws.saison import (
    Rueckblick,
    heizgradtage,
    rueckblick,
    saison_beginn,
    saison_name,
)


@pytest.mark.parametrize(
    "tag, beginn",
    [
        (date(2026, 12, 22), date(2026, 7, 1)),
        (date(2026, 7, 1), date(2026, 7, 1)),
        (date(2026, 6, 30), date(2025, 7, 1)),
        (date(2027, 1, 1), date(2026, 7, 1)),
    ],
)
def test_die_saison_beginnt_am_ersten_juli(tag, beginn):
    assert saison_beginn(tag) == beginn


def test_saison_heisst_nach_ihren_beiden_jahren():
    assert saison_name(date(2025, 7, 1)) == "2025/26"
    assert saison_name(date(1999, 7, 1)) == "1999/00"


def test_heizgradtage_nach_vdi_3807():
    assert heizgradtage(5.0) == 15.0
    assert heizgradtage(-10.0) == 30.0
    assert heizgradtage(14.9) == pytest.approx(5.1)
    assert heizgradtage(15.0) == 0.0, "ab 15 °C kein Heiztag"
    assert heizgradtage(22.0) == 0.0


def tage(von: date, bis: date):
    tag = von
    while tag <= bis:
        yield tag
        tag += timedelta(days=1)


def temperatur_am(tag: date) -> float:
    """Ein Winter wie im Lehrbuch: im Januar um 0 °C, im Juli um 20 °C."""
    tage_seit_juli = (tag - saison_beginn(tag)).days
    return 20.0 - 20.0 * (1 - abs(tage_seit_juli - 182) / 182)


def anlage(von: date, bis: date, kg_je_gradtag_vorher: float, kg_je_gradtag_jetzt: float, kaelter: float = 0.0):
    """Verbrauch proportional zu den Heizgradtagen; in der laufenden Saison mit anderem Faktor und anderem Wetter."""
    verbrauch, temperatur = {}, {}
    for tag in tage(von, bis):
        laufend = tag >= date(2026, 7, 1)
        mittel = temperatur_am(tag) - (kaelter if laufend else 0.0)
        temperatur[tag] = mittel
        verbrauch[tag] = heizgradtage(mittel) * (kg_je_gradtag_jetzt if laufend else kg_je_gradtag_vorher)
    return verbrauch, temperatur


def test_diese_und_letzte_saison():
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 12, 22), 2.0, 2.0)

    ergebnis = rueckblick(verbrauch, temperatur, date(2026, 12, 22))

    assert ergebnis.saison == "2026/27"
    assert ergebnis.vorsaison == "2025/26"
    assert ergebnis.verbrauch == pytest.approx(
        sum(wert for tag, wert in verbrauch.items() if tag >= date(2026, 7, 1)), abs=0.1
    )
    assert ergebnis.verbrauch_vorsaison == pytest.approx(
        sum(wert for tag, wert in verbrauch.items() if tag < date(2026, 7, 1)), abs=0.1
    )
    assert ergebnis.vorsaison_vollstaendig is True
    assert ergebnis.vergleich == pytest.approx(0.0, abs=0.1), "gleiche Anlage, gleiches Wetter"


def test_ein_kalter_winter_zaehlt_nicht_als_mehrverbrauch():
    """Kälter, aber genauso sparsam: mehr Pellets, Vergleich trotzdem bei null."""
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 12, 22), 2.0, 2.0, kaelter=3.0)

    ergebnis = rueckblick(verbrauch, temperatur, date(2026, 12, 22))

    assert ergebnis.verbrauch > ergebnis.verbrauch_vorjahr_bis_heute
    assert ergebnis.gradtage > ergebnis.gradtage_vorjahr
    assert ergebnis.vergleich == pytest.approx(0.0, abs=0.1)


def test_mehr_pellets_je_gradtag_zeigen_sich_als_plus():
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 12, 22), 2.0, 2.2)

    ergebnis = rueckblick(verbrauch, temperatur, date(2026, 12, 22))

    assert ergebnis.vergleich == pytest.approx(10.0, abs=0.1)
    assert ergebnis.details == {"kg_je_gradtag": 2.2, "kg_je_gradtag_vorjahr": 2.0}


def test_im_spaetsommer_gibt_es_noch_keinen_vergleich():
    """Kaum Heiztage - die Pellets gehen fast nur ins Warmwasser."""
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 7, 20), 2.0, 2.0)

    ergebnis = rueckblick(verbrauch, temperatur, date(2026, 7, 20))

    assert ergebnis.vergleich is None
    assert ergebnis.gradtage is not None
    assert ergebnis.verbrauch_vorsaison is not None


def test_statistik_erst_seit_dem_winter():
    """Die Vorsaison ist dann nur zum Teil bekannt, einen Vergleich gibt es nicht."""
    verbrauch, temperatur = anlage(date(2026, 1, 10), date(2026, 12, 22), 2.0, 2.0)

    ergebnis = rueckblick(verbrauch, temperatur, date(2026, 12, 22))

    assert ergebnis.verbrauch is not None
    assert ergebnis.verbrauch_vorsaison is not None
    assert ergebnis.vorsaison_vollstaendig is False
    assert ergebnis.daten_ab == date(2026, 1, 10)
    assert ergebnis.vergleich is None
    assert ergebnis.verbrauch_vorjahr_bis_heute is None


def test_fehlt_die_aussentemperatur_an_einem_tag_gibt_es_keinen_vergleich():
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 12, 22), 2.0, 2.0)
    del temperatur[date(2025, 11, 3)]

    assert rueckblick(verbrauch, temperatur, date(2026, 12, 22)).vergleich is None


def test_ohne_statistik_bleibt_alles_leer():
    ergebnis = rueckblick({}, {}, date(2026, 12, 22))

    assert ergebnis.saison == "2026/27"
    assert ergebnis.verbrauch is None and ergebnis.verbrauch_vorsaison is None and ergebnis.vergleich is None


def test_schaltjahr():
    """Der 29. Februar hat im Vorjahr keinen Tag - er zählt gegen den 28."""
    verbrauch, temperatur = anlage(date(2026, 7, 1), date(2028, 3, 1), 2.0, 2.0)
    ergebnis = rueckblick(verbrauch, temperatur, date(2028, 2, 29))
    assert ergebnis.saison == "2027/28"


def sensor(key, rueckblick_, preis=350.0):
    from eta_heating_ws.sensor import ETASaisonSensor

    haupt = SimpleNamespace(
        config_entry=SimpleNamespace(entry_id="testeintrag"),
        device_info=None,
        pellet_preis=preis,
    )
    return ETASaisonSensor(SimpleNamespace(data=rueckblick_), haupt, key)


def test_sensoren_zeigen_verbrauch_kosten_und_vergleich():
    ergebnis = Rueckblick(
        saison="2026/27",
        vorsaison="2025/26",
        verbrauch=2140.0,
        verbrauch_vorsaison=4210.0,
        vorsaison_vollstaendig=True,
        verbrauch_vorjahr_bis_heute=1980.0,
        gradtage=1100.0,
        gradtage_vorjahr=1000.0,
        vergleich=-1.7,
        daten_ab=date(2024, 3, 1),
        details={"kg_je_gradtag": 1.95, "kg_je_gradtag_vorjahr": 1.98},
    )

    assert sensor("pellet_verbrauch_saison", ergebnis).native_value == 2140.0
    assert sensor("pellet_verbrauch_saison", ergebnis).extra_state_attributes == {"saison": "2026/27"}
    vorsaison = sensor("pellet_verbrauch_vorsaison", ergebnis)
    assert vorsaison.native_value == 4210.0
    assert vorsaison.extra_state_attributes == {
        "saison": "2025/26",
        "vollstaendig": True,
        "statistik_ab": "2024-03-01",
    }
    assert sensor("pellet_kosten_saison", ergebnis).native_value == pytest.approx(749.0)
    assert sensor("pellet_kosten_vorsaison", ergebnis).native_unit_of_measurement == "EUR"
    vergleich = sensor("pellet_saison_vergleich", ergebnis)
    assert vergleich.native_value == -1.7
    assert vergleich.native_unit_of_measurement == "%"
    assert vergleich.extra_state_attributes["heizgradtage"] == 1100.0
    assert vergleich.extra_state_attributes["kg_je_gradtag_vorjahr"] == 1.98


def test_ohne_rechnung_bleiben_die_sensoren_leer():
    assert sensor("pellet_verbrauch_saison", None).native_value is None
    assert sensor("pellet_saison_vergleich", None).extra_state_attributes is None


async def test_der_rueckblick_braucht_recorder_und_gesamtverbrauch(hass, entry, monkeypatch):
    import eta_heating_ws
    from eta_heating_ws import sensor as sensor_platform

    monkeypatch.setattr(eta_heating_ws, "async_at_started", lambda _hass, ziel: lambda: None)
    hass.config.components = {"recorder"}
    entry.data["components"] = ["kessel", "lager"]
    entry.options = {"pellet_preis": 350}
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    coordinator = entry.runtime_data
    assert coordinator.saison is not None
    entitaeten: list = []
    await sensor_platform.async_setup_entry(hass, entry, entitaeten.extend)
    schluessel = {e.translation_key for e in entitaeten}
    assert {
        "pellet_verbrauch_saison",
        "pellet_verbrauch_vorsaison",
        "pellet_kosten_saison",
        "pellet_kosten_vorsaison",
        "pellet_saison_vergleich",
    } <= schluessel
    ids = {e.translation_key: e.entity_id for e in entitaeten}
    assert ids["pellet_verbrauch_saison"] == "sensor.eta_heizung_pelletverbrauch_diese_saison"
    assert ids["pellet_saison_vergleich"] == "sensor.eta_heizung_saisonvergleich"


async def test_ohne_recorder_kein_rueckblick(hass, entry):
    import eta_heating_ws

    hass.config.components = set()
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    assert entry.runtime_data.saison is None
