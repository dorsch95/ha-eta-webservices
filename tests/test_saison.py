"""Heizsaison-Rückblick: Pellets und Kosten je Saison, Vergleich zum Vorjahr ohne den Einfluss der Kälte."""

from __future__ import annotations

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from eta_heating_ws.saison import (
    Rueckblick,
    heizgradtage,
    monatswerte,
    rueckblick,
    saison_beginn,
    saison_name,
    vergleichsbeginn,
)
from eta_heating_ws.uebersicht import anlage as uebersicht_der_anlage

from .test_zeitprogramm_karte import Verbindung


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


def test_aufzeichnung_seit_dem_herbst_vergleicht_ab_dem_ersten_gemeinsamen_tag():
    """Ein Jahr später gilt der Vergleich ab dem 15. Oktober: Der 14. im Vorjahr war nur zum Teil erfasst."""
    verbrauch, temperatur = anlage(date(2025, 10, 14), date(2026, 12, 22), 2.0, 2.2, kaelter=3.0)

    ergebnis = rueckblick(verbrauch, temperatur, date(2026, 12, 22))

    assert ergebnis.vergleich_ab == date(2026, 10, 15)
    assert ergebnis.verbrauch_vergleich == pytest.approx(
        sum(verbrauch[tag] for tag in tage(date(2026, 10, 15), date(2026, 12, 22))), abs=0.1
    )
    assert ergebnis.verbrauch_vorjahr_bis_heute == pytest.approx(
        sum(verbrauch[tag] for tag in tage(date(2025, 10, 15), date(2025, 12, 22))), abs=0.1
    )
    assert ergebnis.vergleich == pytest.approx(10.0, abs=0.1)
    assert ergebnis.verbrauch > ergebnis.verbrauch_vergleich, "die Saison selbst zählt weiter ab Juli"
    assert ergebnis.vorsaison_vollstaendig is False


@pytest.mark.parametrize(
    "heute, verglichen",
    [
        (date(2026, 10, 14), False),
        (date(2026, 10, 27), False),
        (date(2026, 10, 28), True),
    ],
)
def test_der_vergleich_braucht_zwei_wochen(heute, verglichen):
    verbrauch, temperatur = anlage(date(2025, 10, 14), heute, 2.0, 2.0)

    ergebnis = rueckblick(verbrauch, temperatur, heute)

    assert (ergebnis.vergleich_ab is not None) is verglichen
    assert (ergebnis.verbrauch_vorjahr_bis_heute is not None) is verglichen


@pytest.mark.parametrize(
    "daten_ab, ab",
    [
        (date(2024, 3, 1), date(2026, 7, 1)),
        (date(2025, 7, 1), date(2026, 7, 1)),
        (date(2025, 7, 2), date(2026, 7, 3)),
        (date(2026, 6, 30), date(2027, 7, 1)),
        (date(2026, 10, 14), date(2027, 10, 15)),
    ],
)
def test_ab_wann_verglichen_wird(daten_ab, ab):
    assert vergleichsbeginn(daten_ab, date(2026, 7, 1)) == ab


def test_aufzeichnung_seit_dem_schalttag():
    """Den 29. Februar gibt es im Folgejahr nicht - verglichen wird ab dem 1. März."""
    assert vergleichsbeginn(date(2028, 2, 28), date(2028, 7, 1)) == date(2029, 3, 1)


@pytest.mark.parametrize("heute", [date(2028, 3, 20), date(2029, 3, 20)])
def test_der_schalttag_verschiebt_den_vergleich_nicht(heute):
    """Gleicher Bedarf je Gradtag bleibt null Prozent, ob der 29. Februar in dieser oder der letzten Saison liegt."""
    verbrauch, temperatur = anlage(date(heute.year - 2, 7, 1), heute, 2.0, 2.0)

    assert rueckblick(verbrauch, temperatur, heute).vergleich == 0.0


def test_das_diagramm_bekommt_zwoelf_monate_ab_juli():
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 12, 22), 2.0, 2.2)

    monate = rueckblick(verbrauch, temperatur, date(2026, 12, 22)).monate

    assert [m["monat"] for m in monate] == [7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6]
    november, dezember, januar = monate[4], monate[5], monate[6]
    assert november["verbrauch"] == pytest.approx(
        sum(wert for tag, wert in verbrauch.items() if (tag.year, tag.month) == (2026, 11)), abs=0.1
    )
    assert november["vorjahr"] == pytest.approx(
        sum(wert for tag, wert in verbrauch.items() if (tag.year, tag.month) == (2025, 11)), abs=0.1
    )
    assert november["temperatur"] == pytest.approx(
        sum(temperatur_am(date(2026, 11, tag)) for tag in range(1, 31)) / 30, abs=0.1
    )
    assert "vorjahr_bis_heute" not in november
    assert dezember["vorjahr_bis_heute"] == pytest.approx(
        sum(verbrauch[date(2025, 12, tag)] for tag in range(1, 23)), abs=0.1
    ), "der laufende Monat steht neben denselben Tagen des Vorjahres"
    assert dezember["vorjahr_bis_heute"] < dezember["vorjahr"]
    assert dezember["temperatur_vorjahr_bis_heute"] > dezember["temperatur_vorjahr"]
    assert januar["verbrauch"] is None and januar["temperatur"] is None, "liegt noch in der Zukunft"
    assert januar["vorjahr"] == pytest.approx(
        sum(wert for tag, wert in verbrauch.items() if (tag.year, tag.month) == (2026, 1)), abs=0.1
    )


def test_monate_vor_der_aufzeichnung_bleiben_leer():
    """Leer, nicht null: Ohne Aufzeichnung ist der Verbrauch unbekannt."""
    verbrauch, _ = anlage(date(2026, 10, 14), date(2026, 12, 22), 2.0, 2.0)

    monate = monatswerte(verbrauch, {}, date(2026, 12, 22))

    assert [m["monat"] for m in monate if m["verbrauch"] is not None] == [10, 11, 12]
    assert all(m["vorjahr"] is None and m["temperatur"] is None for m in monate)
    assert monate[5]["vorjahr_bis_heute"] is None


def test_ein_angebrochener_monat_zu_beginn_der_aufzeichnung_wird_nicht_verglichen():
    verbrauch, _ = anlage(date(2026, 10, 14), date(2027, 12, 22), 2.0, 2.0)

    monate = monatswerte(verbrauch, {}, date(2027, 12, 22))

    assert [m["monat"] for m in monate if m.get("vorjahr_unvollstaendig")] == [10]
    assert monate[3]["vorjahr"] < monate[3]["verbrauch"]
    ganz, _ = anlage(date(2026, 10, 1), date(2027, 12, 22), 2.0, 2.0)
    assert not any("vorjahr_unvollstaendig" in m for m in monatswerte(ganz, {}, date(2027, 12, 22)))


def test_die_zweite_haelfte_der_saison_liegt_im_naechsten_jahr():
    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2027, 2, 3), 2.0, 2.0)

    monate = monatswerte(verbrauch, temperatur, date(2027, 2, 3))

    assert [m["monat"] for m in monate if "vorjahr_bis_heute" in m] == [2]
    assert monate[7]["verbrauch"] == pytest.approx(sum(verbrauch[date(2027, 2, tag)] for tag in (1, 2, 3)), abs=0.1)
    assert monate[0]["vorjahr"] == pytest.approx(
        sum(wert for tag, wert in verbrauch.items() if (tag.year, tag.month) == (2025, 7)), abs=0.1
    )


def sensor(key, rueckblick_, preis=350.0):
    from eta_heating_ws.sensor import ETASaisonSensor

    haupt = SimpleNamespace(
        config_entry=SimpleNamespace(entry_id="testeintrag"),
        device_info=None,
        pellet_preis=preis,
        verbrauch_schluessel=str,
    )
    return ETASaisonSensor(SimpleNamespace(data=rueckblick_), haupt, key)


def test_sensoren_zeigen_verbrauch_kosten_und_vergleich():
    ergebnis = Rueckblick(
        saison="2026/27",
        vorsaison="2025/26",
        verbrauch=2140.0,
        verbrauch_vorsaison=4210.0,
        vorsaison_vollstaendig=True,
        vergleich_ab=date(2026, 7, 1),
        verbrauch_vergleich=2140.0,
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
    assert vergleich.extra_state_attributes["vergleich_ab"] == "2026-07-01"
    assert vergleich.extra_state_attributes["verbrauch"] == 2140.0
    json.dumps(vergleich.extra_state_attributes)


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


async def saison_der_karte(hass, eintrag="testeintrag"):
    from eta_heating_ws.uebersicht import _ws_saison

    verbindung = Verbindung()
    _ws_saison(hass, verbindung, {"id": 7, "type": "eta_heating_ws/saison", "eintrag": eintrag})
    return verbindung


async def test_die_karte_holt_den_rueckblick_fuer_das_diagramm(hass, entry, monkeypatch):
    import eta_heating_ws

    monkeypatch.setattr(eta_heating_ws, "async_at_started", lambda _hass, ziel: lambda: None)
    hass.config.components = {"recorder"}
    entry.options = {"pellet_preis": 350}
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    coordinator = entry.runtime_data
    kessel = next(teil for teil in uebersicht_der_anlage(hass, entry)["teile"] if teil["id"] == "kessel")
    assert kessel["saison"] is True, "dann zeigt die Karte den Knopf"

    [(_, ergebnis)] = (await saison_der_karte(hass)).ergebnisse
    assert ergebnis == {"bereit": False, "monate": []}, "direkt nach dem Start"

    verbrauch, temperatur = anlage(date(2025, 7, 1), date(2026, 12, 22), 2.0, 2.0)
    coordinator.saison.data = rueckblick(verbrauch, temperatur, date(2026, 12, 22))
    [(_, ergebnis)] = (await saison_der_karte(hass)).ergebnisse
    json.dumps(ergebnis)
    assert ergebnis["bereit"] is True
    assert ergebnis["saison"] == "2026/27" and ergebnis["vorsaison"] == "2025/26"
    assert ergebnis["preis"] == 350
    assert ergebnis["daten_ab"] == "2025-07-01"
    assert ergebnis["vergleich_ab"] == "2026-07-01"
    assert ergebnis["verbrauch_vergleich"] == ergebnis["verbrauch"]
    assert len(ergebnis["monate"]) == 12
    assert sum(m["verbrauch"] or 0 for m in ergebnis["monate"]) == pytest.approx(ergebnis["verbrauch"], abs=1)

    coordinator.pellet_preis = 0.0
    [(_, ergebnis)] = (await saison_der_karte(hass)).ergebnisse
    assert ergebnis["preis"] is None

    fremd = await saison_der_karte(hass, "andere")
    assert fremd.ergebnisse == []
    assert [(nummer, grund) for nummer, grund, _ in fremd.fehler] == [(7, "nicht_gefunden")]


async def test_ohne_rueckblick_kein_knopf_am_kessel(hass, entry):
    import eta_heating_ws

    hass.config.components = set()
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)

    kessel = next(teil for teil in uebersicht_der_anlage(hass, entry)["teile"] if teil["id"] == "kessel")
    assert "saison" not in kessel
    [(_, ergebnis)] = (await saison_der_karte(hass)).ergebnisse
    assert ergebnis == {"bereit": False, "monate": []}
