"""Pelletpreis, Vorrat des Lagers und die Aktion "Pelletlieferung eintragen".

Nach einer Lieferung ändern sich zwei Dinge: der Preis und der Vorrat. Der
Preis stand bisher nur im Formular unter Konfigurieren; jetzt ist er auch
ein Zahlenfeld. Den Vorrat ("Lager > Vorrat") meldet eine echte Anlage als
beschreibbar, in kg mit Skalierung 10, von -100000 bis 100000 kg - so
antwortet hier die Testanlage, wenn vorrat_schreibbar gesetzt ist.

Die Aktion merkt sich die Lieferung, übernimmt den Preis und erhöht den
Vorrat an der Anlage um die gelieferte Menge.
"""

from __future__ import annotations

from datetime import date

import pytest
from homeassistant.exceptions import HomeAssistantError

from eta_heating_ws import entitaet_vorgesehen
from eta_heating_ws import number as number_platform
from eta_heating_ws.const import (
    CONF_LIEFERUNGEN,
    CONF_PELLET_PREIS,
    MAX_LIEFERUNGEN,
)

from .test_config_flow import optionen, options_schritt
from .test_sensors import setup_integration

VORRAT = "/264/10201/0/0/12015"
HEUTE = date(2026, 11, 15)


async def lager_von(hass, entry, vorrat_schreibbar=True, schreibzugriff=True, preis=None):
    """Richtet Kessel und Pelletlager ein und gibt Koordinator und Zahlenfelder nach Schlüssel zurück."""
    hass.session.vorrat_schreibbar = vorrat_schreibbar
    entry.data["components"] = [*entry.data["components"], "lager"]
    entry.data["enable_switches"] = schreibzugriff
    if preis is not None:
        entry.data[CONF_PELLET_PREIS] = preis
    coordinator, _ = await setup_integration(hass, entry)
    gesammelt: list = []
    await number_platform.async_setup_entry(hass, entry, gesammelt.extend)
    for zahl in gesammelt:
        zahl.async_write_ha_state = lambda: None
    hass.session.gesetzte_werte.clear()
    return coordinator, {zahl.translation_key: zahl for zahl in gesammelt}


async def test_vorrat_laesst_sich_einstellen(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry)
    vorrat = zahlen["lager_vorrat_stellen"]

    assert coordinator.zahl_defs["lager_vorrat_stellen"]["uri"] == VORRAT
    assert vorrat.native_value == 3200
    assert vorrat.native_unit_of_measurement == "kg"
    assert (vorrat.native_min_value, vorrat.native_max_value) == (0, 100000), (
        "die Anlage ließe auch negative Werte zu - hier nicht"
    )
    assert vorrat.entity_id == "number.eta_heizung_lager_vorrat"

    await vorrat.async_set_native_value(5000)

    assert hass.session.gesetzte_werte == [(VORRAT, "50000")]


@pytest.mark.parametrize(
    "vorrat_schreibbar, schreibzugriff", [(False, True), (True, False)]
)
async def test_vorrat_nur_wenn_die_anlage_ihn_beschreibbar_meldet_und_mit_schreibzugriff(
    hass, entry, vorrat_schreibbar, schreibzugriff
):
    coordinator, zahlen = await lager_von(hass, entry, vorrat_schreibbar, schreibzugriff)

    assert "lager_vorrat_stellen" not in zahlen
    assert coordinator.vorrat_an_der_anlage is False


async def test_pelletpreis_steht_im_zahlenfeld_und_uebersteht_den_neustart(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)
    preis = zahlen["pellet_preis"]

    assert preis.native_value == 310.0
    assert preis.native_unit_of_measurement == "EUR/t"
    assert preis.entity_id == "number.eta_heizung_pelletpreis"
    assert preis.unique_id == "eta_static_testeintrag_pellet_preis"

    await preis.async_set_native_value(289.5)

    assert coordinator.pellet_preis == 289.5
    assert entry.options[CONF_PELLET_PREIS] == 289.5, "gespeichert in der Einrichtung"
    assert not getattr(hass.config_entries, "neu_laden_bestellt", 0), (
        "die Kostensensoren rechnen sofort mit dem neuen Preis"
    )
    assert hass.session.gesetzte_werte == [], "der Preis steht nur in Home Assistant"


@pytest.mark.parametrize("vorher, nachher", [(0.0, 300.0), (300.0, 0.0)])
async def test_preis_von_oder_auf_null_laedt_neu(hass, entry, vorher, nachher):
    """Dann entstehen die Kostensensoren - oder fallen weg."""
    _, zahlen = await lager_von(hass, entry, preis=vorher)

    await zahlen["pellet_preis"].async_set_native_value(nachher)

    assert hass.config_entries.neu_laden_bestellt == 1


async def test_preis_ausserhalb_der_grenzen_wird_nicht_gemerkt(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)

    with pytest.raises(HomeAssistantError):
        await zahlen["pellet_preis"].async_set_native_value(5000)

    assert coordinator.pellet_preis == 310.0


def test_pelletpreis_bleibt_mit_kessel_oder_lager():
    assert entitaet_vorgesehen("pellet_preis", ["kessel"], False, True) is True
    assert entitaet_vorgesehen("pellet_preis", ["lager"], False, True) is True
    assert entitaet_vorgesehen("pellet_preis", ["puffer"], False, True) is False


async def test_lieferung_erhoeht_den_vorrat_an_der_anlage(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)

    neu = await coordinator.async_lieferung_eintragen(HEUTE, 4000, 289.5)

    assert neu == 7200
    assert hass.session.gesetzte_werte == [(VORRAT, "72000")], "3200 kg + 4000 kg, roh mit Skalierung 10"
    assert coordinator.pellet_preis == 289.5
    gemerkt = {
        "datum": "2026-11-15",
        "menge": 4000.0,
        "preis": 289.5,
        "preis_davor": 310.0,
        "vorrat_geschrieben": True,
    }
    assert entry.options[CONF_LIEFERUNGEN] == [gemerkt]
    assert zahlen["pellet_preis"].extra_state_attributes == {"lieferungen": [gemerkt]}


async def test_lieferung_ohne_preis_laesst_den_preis_stehen(hass, entry):
    coordinator, _ = await lager_von(hass, entry, preis=310.0)

    await coordinator.async_lieferung_eintragen(HEUTE, 2000)

    assert coordinator.pellet_preis == 310.0
    assert entry.options[CONF_LIEFERUNGEN] == [
        {"datum": "2026-11-15", "menge": 2000.0, "vorrat_geschrieben": True}
    ]


@pytest.mark.parametrize(
    "vorrat_schreibbar, schreibzugriff", [(False, True), (True, False)]
)
async def test_ohne_beschreibbaren_vorrat_wird_nur_gemerkt(
    hass, entry, vorrat_schreibbar, schreibzugriff
):
    """Dann stellt man den Vorrat wie bisher am Display ein."""
    coordinator, _ = await lager_von(hass, entry, vorrat_schreibbar, schreibzugriff)

    neu = await coordinator.async_lieferung_eintragen(HEUTE, 4000, 300)

    assert neu is None
    assert hass.session.gesetzte_werte == []
    assert entry.options[CONF_LIEFERUNGEN] == [
        {
            "datum": "2026-11-15",
            "menge": 4000.0,
            "preis": 300.0,
            "preis_davor": 0.0,
            "vorrat_geschrieben": False,
        }
    ], "gemerkt, dass der Vorrat nicht erhöht wurde - eine Rücknahme zieht dann nichts ab"
    assert coordinator.pellet_preis == 300.0


async def test_lehnt_die_anlage_ab_ist_nichts_gemerkt(hass, entry):
    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    hass.session.fail_uris.add("0/0/12015")

    with pytest.raises(HomeAssistantError):
        await coordinator.async_lieferung_eintragen(HEUTE, 4000, 289.5)

    assert CONF_LIEFERUNGEN not in entry.options
    assert coordinator.pellet_preis == 310.0


async def test_mehr_als_die_anlage_annimmt_wird_nicht_geschrieben(hass, entry):
    coordinator, _ = await lager_von(hass, entry)

    with pytest.raises(HomeAssistantError, match="höchstens 100000 kg"):
        await coordinator.async_lieferung_eintragen(HEUTE, 99000)

    assert hass.session.gesetzte_werte == []
    assert CONF_LIEFERUNGEN not in entry.options


async def test_ohne_gemeldeten_vorrat_wird_nichts_eingetragen(hass, entry):
    coordinator, _ = await lager_von(hass, entry)
    coordinator.data.pop("lager_vorrat")

    with pytest.raises(HomeAssistantError):
        await coordinator.async_lieferung_eintragen(HEUTE, 4000)

    assert hass.session.gesetzte_werte == []
    assert CONF_LIEFERUNGEN not in entry.options


async def test_nur_die_letzten_lieferungen_bleiben(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry, vorrat_schreibbar=False)

    for tag in range(MAX_LIEFERUNGEN + 3):
        await coordinator.async_lieferung_eintragen(date(2026, 1, 1 + tag), 100 + tag)

    gemerkt = entry.options[CONF_LIEFERUNGEN]
    assert len(gemerkt) == MAX_LIEFERUNGEN
    assert gemerkt[-1] == {"datum": "2026-01-23", "menge": 122.0, "vorrat_geschrieben": False}
    assert zahlen["pellet_preis"].extra_state_attributes["lieferungen"][0]["datum"] == "2026-01-23", (
        "die neueste zuerst"
    )


async def test_konfigurieren_behaelt_die_lieferungen(monkeypatch):
    """Die Optionen werden beim Speichern ersetzt - die Lieferungen stehen in keinem Formular."""
    lieferungen = [{"datum": "2026-11-15", "menge": 4000.0, "preis": 289.5}]
    bisher = {**optionen(), CONF_LIEFERUNGEN: lieferungen}
    flow, ergebnis = await options_schritt(monkeypatch, bisher, optionen())
    for _ in range(6):
        if ergebnis["type"] == "create_entry":
            break
        schema = ergebnis.get("data_schema")
        vorgaben = {str(feld): feld.default() for feld in schema.schema} if schema else {}
        ergebnis = await getattr(flow, f"async_step_{ergebnis['step_id']}")(vorgaben)

    assert ergebnis["type"] == "create_entry"
    assert ergebnis["data"][CONF_LIEFERUNGEN] == lieferungen


async def test_aktion_nimmt_datum_menge_und_preis(hass, entry):
    """Die Aktion ist bei Home Assistant angemeldet und reicht an den Koordinator weiter."""
    from types import SimpleNamespace

    from eta_heating_ws import aktionen

    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    entry.runtime_data = coordinator
    angemeldet: dict = {}

    class Dienste:
        def async_register(self, domain, name, funktion, schema=None, **kwargs):
            angemeldet[name] = (funktion, schema)

    geladen = SimpleNamespace(async_loaded_entries=lambda domain: [entry])
    aktionen.async_aktionen_registrieren(SimpleNamespace(services=Dienste(), config_entries=geladen))
    funktion, schema = angemeldet["lieferung_eintragen"]

    daten = schema({"datum": "2026-11-15", "menge": "4000", "preis": 289.5})
    antwort = await funktion(SimpleNamespace(data=daten))

    assert antwort == {"vorrat_geschrieben": True, "vorrat": 7200}
    assert entry.options[CONF_LIEFERUNGEN][-1] == {
        "datum": "2026-11-15",
        "menge": 4000.0,
        "preis": 289.5,
        "preis_davor": 310.0,
        "vorrat_geschrieben": True,
    }

    import voluptuous as vol

    for falsch in ({"menge": 0}, {"menge": 4000, "preis": -1}, {"preis": 300}):
        with pytest.raises(vol.Invalid):
            schema(falsch)


async def test_im_lager_steht_nichts_nach_dem_komma(hass, entry):
    """Die Anlage führt den Vorrat auf 100 Gramm genau - gezeigt werden ganze Kilogramm."""
    from eta_heating_ws.sensor import ETALagerMaximumSensor, ETAMeasurementSensor

    coordinator, zahlen = await lager_von(hass, entry)
    for key in ("lager_vorrat", "lager_warngrenze", "lager_maximum"):
        coordinator.data[key].dec_places = 1

    for key in ("lager_vorrat", "lager_warngrenze"):
        sensor = ETAMeasurementSensor(coordinator, key, coordinator.sensor_defs[key])
        assert sensor.suggested_display_precision == 0, key
    maximum = ETALagerMaximumSensor(coordinator, coordinator.sensor_defs["lager_maximum"])
    assert maximum.suggested_display_precision == 0

    hass.session.geschrieben[VORRAT] = "19167"
    await coordinator.async_refresh()
    assert coordinator.zahl("lager_vorrat") == pytest.approx(1916.7)
    assert zahlen["lager_vorrat_stellen"].native_value == 1917, "das Zahlenfeld zeigt ganze Kilogramm"

    neu = await coordinator.async_lieferung_eintragen(HEUTE, 4000)
    assert neu == pytest.approx(5916.7), "gerechnet wird mit dem genauen Wert"
    assert hass.session.gesetzte_werte[-1] == (VORRAT, "59167")


@pytest.mark.parametrize("vorrat_schreibbar", [True, False])
async def test_karte_erfaehrt_ob_die_lieferung_den_vorrat_aendert(hass, entry, vorrat_schreibbar):
    """Danach richtet sich der Hinweis vor dem OK - nicht danach, ob das Zahlenfeld gerade da ist."""
    from eta_heating_ws.uebersicht import anlage

    coordinator, _ = await lager_von(hass, entry, vorrat_schreibbar)
    entry.runtime_data = coordinator

    assert anlage(hass, entry)["vorrat_schreibbar"] is vorrat_schreibbar


async def test_karte_kennt_die_version_fuer_anlage_melden(hass, entry):
    """Anlage melden trägt sie ins Formular auf GitHub ein."""
    from eta_heating_ws.const import VERSION
    from eta_heating_ws.uebersicht import anlage

    coordinator, _ = await lager_von(hass, entry)
    entry.runtime_data = coordinator

    assert anlage(hass, entry)["version"] == VERSION


async def test_pelletpreis_bleibt_stellbar_wenn_die_anlage_fehlt(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)
    coordinator.last_update_success = False

    assert zahlen["pellet_preis"].available is True


async def test_zwei_lieferungen_kurz_hintereinander_zaehlen_beide(hass, entry):
    """Die Anlage meldet nach dem Schreiben noch eine Weile den alten Vorrat."""
    coordinator, _ = await lager_von(hass, entry)
    hass.session.traege = True

    erste = await coordinator.async_lieferung_eintragen(HEUTE, 1000)
    zweite = await coordinator.async_lieferung_eintragen(HEUTE, 2000)

    assert (erste, zweite) == (4200, 6200)
    assert hass.session.gesetzte_werte == [(VORRAT, "42000"), (VORRAT, "62000")]


async def test_nach_der_uebernahme_zaehlt_wieder_was_die_anlage_meldet(hass, entry):
    """Verbraucht der Kessel inzwischen Pellets, gilt der gemeldete Vorrat - nicht der geschriebene."""
    coordinator, _ = await lager_von(hass, entry)
    await coordinator.async_lieferung_eintragen(HEUTE, 1000)
    hass.session.geschrieben[VORRAT] = "41900"
    await coordinator.async_refresh()
    hass.session.gesetzte_werte.clear()

    assert await coordinator.async_lieferung_eintragen(HEUTE, 500) == 4690
    assert hass.session.gesetzte_werte == [(VORRAT, "46900")]


async def test_lieferung_gleich_nach_dem_einstellen_des_vorrats(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry)
    hass.session.traege = True
    await zahlen["lager_vorrat_stellen"].async_set_native_value(500)
    hass.session.gesetzte_werte.clear()

    assert await coordinator.async_lieferung_eintragen(HEUTE, 1000) == 1500
    assert hass.session.gesetzte_werte == [(VORRAT, "15000")]


async def test_negativer_vorrat_zaehlt_als_leeres_lager(hass, entry):
    """Die Anlage rechnet auch unter null weiter - geliefert wird in ein leeres Lager."""
    coordinator, _ = await lager_von(hass, entry)
    hass.session.geschrieben[VORRAT] = "-2500"
    await coordinator.async_refresh()
    hass.session.gesetzte_werte.clear()

    assert await coordinator.async_lieferung_eintragen(HEUTE, 3000) == 3000
    assert hass.session.gesetzte_werte == [(VORRAT, "30000")]


async def test_ruecknahme_zieht_die_menge_wieder_ab(hass, entry):
    """Nach einem Tippfehler: Die Lieferung verschwindet, der Vorrat sinkt wieder."""
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)
    await coordinator.async_lieferung_eintragen(HEUTE, 4000, 289.5)
    hass.session.gesetzte_werte.clear()

    lieferung, vorrat = await coordinator.async_lieferung_zuruecknehmen()

    assert (lieferung["menge"], lieferung["preis"]) == (4000.0, 289.5)
    assert vorrat == 3200
    assert hass.session.gesetzte_werte == [(VORRAT, "32000")]
    assert entry.options[CONF_LIEFERUNGEN] == []
    assert zahlen["pellet_preis"].extra_state_attributes == {"lieferungen": []}
    assert coordinator.pellet_preis == 310.0, "der Preis von vor der Lieferung gilt wieder"


async def test_ruecknahme_holt_den_preis_der_vorigen_lieferung(hass, entry):
    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    await coordinator.async_lieferung_eintragen(date(2026, 3, 2), 3000, 300)
    await coordinator.async_lieferung_eintragen(HEUTE, 2000, 2890)

    await coordinator.async_lieferung_zuruecknehmen()

    assert coordinator.pellet_preis == 300.0
    assert [(l["datum"], l["preis"]) for l in entry.options[CONF_LIEFERUNGEN]] == [("2026-03-02", 300.0)]


async def test_ruecknahme_laesst_einen_neueren_preis_stehen(hass, entry):
    """Wurde der Preis danach von Hand geändert, gilt der."""
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)
    await coordinator.async_lieferung_eintragen(date(2026, 3, 2), 3000, 300)
    await coordinator.async_lieferung_eintragen(HEUTE, 2000, 320)
    await zahlen["pellet_preis"].async_set_native_value(330)

    await coordinator.async_lieferung_zuruecknehmen()

    assert coordinator.pellet_preis == 330.0


async def test_ruecknahme_nie_unter_null(hass, entry):
    """Verbraucht ist inzwischen mehr, als die Lieferung brachte - das Lager ist dann leer."""
    coordinator, _ = await lager_von(hass, entry)
    entry.options[CONF_LIEFERUNGEN] = [
        {"datum": "2026-11-15", "menge": 4000.0, "vorrat_geschrieben": True}
    ]
    hass.session.geschrieben[VORRAT] = "5000"
    await coordinator.async_refresh()

    _, vorrat = await coordinator.async_lieferung_zuruecknehmen()

    assert vorrat == 0
    assert hass.session.gesetzte_werte == [(VORRAT, "0")]


@pytest.mark.parametrize(
    "vorrat_schreibbar, schreibzugriff", [(False, True), (True, False)]
)
async def test_ruecknahme_ohne_beschreibbaren_vorrat_entfernt_nur(
    hass, entry, vorrat_schreibbar, schreibzugriff
):
    coordinator, _ = await lager_von(hass, entry, vorrat_schreibbar, schreibzugriff)
    await coordinator.async_lieferung_eintragen(HEUTE, 4000)

    _, vorrat = await coordinator.async_lieferung_zuruecknehmen()

    assert vorrat is None
    assert hass.session.gesetzte_werte == []
    assert entry.options[CONF_LIEFERUNGEN] == []


async def test_ruecknahme_zieht_nichts_ab_was_nie_aufgeschlagen_wurde(hass, entry):
    """Die Lieferung kam, als der Vorrat noch nicht beschreibbar war."""
    coordinator, _ = await lager_von(hass, entry)
    entry.options[CONF_LIEFERUNGEN] = [
        {"datum": "2026-11-15", "menge": 4000.0, "vorrat_geschrieben": False}
    ]

    _, vorrat = await coordinator.async_lieferung_zuruecknehmen()

    assert vorrat is None
    assert hass.session.gesetzte_werte == []


async def test_ruecknahme_alter_lieferung_zieht_nichts_ab(hass, entry):
    """Lieferungen bis 0.31.2 sagen nicht, ob sie den Vorrat erhöht haben - dann lieber nichts schreiben."""
    coordinator, _ = await lager_von(hass, entry)
    entry.options[CONF_LIEFERUNGEN] = [{"datum": "2026-11-15", "menge": 4000.0}]

    _, vorrat = await coordinator.async_lieferung_zuruecknehmen()

    assert vorrat is None
    assert hass.session.gesetzte_werte == []
    assert entry.options[CONF_LIEFERUNGEN] == []


async def test_ruecknahme_eines_vertippten_ersten_preises(hass, entry):
    """2890 statt 289 €/t bei der ersten Lieferung - nach der Rücknahme gilt der alte Preis."""
    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    await coordinator.async_lieferung_eintragen(HEUTE, 4000, 2890)

    await coordinator.async_lieferung_zuruecknehmen()

    assert coordinator.pellet_preis == 310.0


async def test_ruecknahme_ohne_lieferung(hass, entry):
    coordinator, _ = await lager_von(hass, entry)

    with pytest.raises(HomeAssistantError, match="keine Lieferung"):
        await coordinator.async_lieferung_zuruecknehmen()


async def test_ruecknahme_lehnt_die_anlage_ab_bleibt_die_lieferung(hass, entry):
    coordinator, _ = await lager_von(hass, entry)
    await coordinator.async_lieferung_eintragen(HEUTE, 4000)
    hass.session.fail_uris.add("0/0/12015")

    with pytest.raises(HomeAssistantError):
        await coordinator.async_lieferung_zuruecknehmen()

    assert len(entry.options[CONF_LIEFERUNGEN]) == 1


async def test_nachtrag_kommt_nur_in_die_uebersicht(hass, entry):
    """Die Pellets von damals sind verheizt, ihr Preis gilt nicht mehr."""
    coordinator, zahlen = await lager_von(hass, entry, preis=310.0)

    assert await coordinator.async_lieferung_eintragen(date(2024, 9, 3), 5000, 249, True) is None

    assert hass.session.gesetzte_werte == []
    assert coordinator.pellet_preis == 310.0
    assert entry.options[CONF_LIEFERUNGEN] == [
        {
            "datum": "2024-09-03",
            "menge": 5000.0,
            "preis": 249.0,
            "vorrat_geschrieben": False,
            "nachtrag": True,
        }
    ]
    assert zahlen["pellet_preis"].extra_state_attributes["lieferungen"][0]["menge"] == 5000.0


async def test_nachtrag_geht_auch_ohne_gemeldeten_vorrat(hass, entry):
    coordinator, _ = await lager_von(hass, entry)
    coordinator.zahl = lambda key: None

    await coordinator.async_lieferung_eintragen(date(2024, 9, 3), 5000, None, True)

    assert len(entry.options[CONF_LIEFERUNGEN]) == 1


async def test_nachtrag_zuruecknehmen_aendert_weder_vorrat_noch_preis(hass, entry):
    """Auch nicht, wenn der Preis von damals zufällig der heutige ist."""
    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    await coordinator.async_lieferung_eintragen(HEUTE, 4000, 300)
    await coordinator.async_lieferung_eintragen(date(2024, 9, 3), 5000, 300, True)
    hass.session.gesetzte_werte.clear()

    lieferung, vorrat = await coordinator.async_lieferung_zuruecknehmen()

    assert (lieferung["datum"], vorrat) == ("2024-09-03", None)
    assert hass.session.gesetzte_werte == []
    assert coordinator.pellet_preis == 300.0
    assert [l["datum"] for l in entry.options[CONF_LIEFERUNGEN]] == ["2026-11-15"]


async def test_nach_einem_nachtrag_faellt_die_aelteste_lieferung_weg(hass, entry):
    """Es zählt das Datum, nicht die Reihenfolge des Eintragens."""
    coordinator, _ = await lager_von(hass, entry, vorrat_schreibbar=False)
    await coordinator.async_lieferung_eintragen(HEUTE, 4000)
    for jahr in range(MAX_LIEFERUNGEN - 1):
        await coordinator.async_lieferung_eintragen(date(2024 - jahr, 9, 3), 5000, None, True)

    await coordinator.async_lieferung_eintragen(date(2025, 9, 3), 6000, None, True)

    daten = [l["datum"] for l in entry.options[CONF_LIEFERUNGEN]]
    assert len(daten) == MAX_LIEFERUNGEN
    assert "2026-11-15" in daten and "2025-09-03" in daten
    assert min(daten) == "2007-09-03", "2006 ist weggefallen"


async def test_nachtrag_der_gleich_wieder_wegfiele_wird_abgelehnt(hass, entry):
    coordinator, _ = await lager_von(hass, entry, vorrat_schreibbar=False)
    for tag in range(MAX_LIEFERUNGEN):
        await coordinator.async_lieferung_eintragen(date(2026, 1, 1 + tag), 100)
    vorher = entry.options[CONF_LIEFERUNGEN]

    with pytest.raises(HomeAssistantError, match="neuere Lieferungen"):
        await coordinator.async_lieferung_eintragen(date(2024, 9, 3), 5000, None, True)
    assert entry.options[CONF_LIEFERUNGEN] == vorher


async def test_aktion_traegt_eine_fruehere_lieferung_nach(hass, entry):
    from types import SimpleNamespace

    from eta_heating_ws import aktionen

    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    entry.runtime_data = coordinator
    angemeldet: dict = {}

    class Dienste:
        def async_register(self, domain, name, funktion, schema=None, **kwargs):
            angemeldet[name] = (funktion, schema)

    geladen = SimpleNamespace(async_loaded_entries=lambda domain: [entry])
    aktionen.async_aktionen_registrieren(SimpleNamespace(services=Dienste(), config_entries=geladen))
    funktion, schema = angemeldet["lieferung_eintragen"]

    daten = schema({"datum": "2024-09-03", "menge": 5000, "preis": 249, "nachtragen": True})
    antwort = await funktion(SimpleNamespace(data=daten))

    assert antwort == {"vorrat_geschrieben": False, "vorrat": None}
    assert entry.options[CONF_LIEFERUNGEN][-1]["nachtrag"] is True
    assert coordinator.pellet_preis == 310.0


async def test_aktion_nimmt_die_letzte_lieferung_zurueck(hass, entry):
    from types import SimpleNamespace

    from eta_heating_ws import aktionen

    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    entry.runtime_data = coordinator
    await coordinator.async_lieferung_eintragen(HEUTE, 4000, 289.5)
    angemeldet: dict = {}

    class Dienste:
        def async_register(self, domain, name, funktion, schema=None, **kwargs):
            angemeldet[name] = (funktion, schema)

    geladen = SimpleNamespace(async_loaded_entries=lambda domain: [entry])
    aktionen.async_aktionen_registrieren(SimpleNamespace(services=Dienste(), config_entries=geladen))
    funktion, schema = angemeldet["lieferung_zuruecknehmen"]

    antwort = await funktion(SimpleNamespace(data=schema({})))

    assert antwort == {
        "lieferung": {
            "datum": "2026-11-15",
            "menge": 4000.0,
            "preis": 289.5,
            "preis_davor": 310.0,
            "vorrat_geschrieben": True,
        },
        "vorrat_geschrieben": True,
        "vorrat": 3200,
    }
