"""Störungen, die nur in Home Assistant quittiert sind.

Quittiert zählen sie nicht mehr mit, stehen aber als eigene Liste da. An
die Heizung geht dabei nie etwas.
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import Unauthorized

from eta_heating_ws.api import ETAError
from eta_heating_ws.binary_sensor import ETAProblemBinarySensor
from eta_heating_ws.quittierung import _ws_quittieren, async_quittieren, kennung
from eta_heating_ws.sensor import ETAErrorSensor

from .test_api import FEHLER_XML
from .test_logbuch import MELDER, eintraege, fehler_lesen, person
from .test_sensors import setup_integration

FUEHLER = "Abgasfühler unterbrochen"
DRUCK = "Wasserdruck zu niedrig 0,00 bar"
SPEICHER = "eta_heating_ws.quittiert_testeintrag"


@pytest.fixture
async def anlage(hass, entry):
    hass.session.errors_xml = FEHLER_XML
    coordinator, _ = await setup_integration(hass, entry)
    hass.entity_registry.anlegen(MELDER, "eta_static_testeintrag_stoerung", "testeintrag")
    await fehler_lesen(coordinator)
    hass.ereignisse.clear()
    hass.session.gesetzte_werte.clear()
    return coordinator


def meldungen(liste) -> list[str]:
    return [fehler.msg for fehler in liste]


async def test_quittiert_zaehlt_nicht_mehr_und_steht_als_eigene_liste_da(hass, anlage):
    assert await async_quittieren(anlage, "Kessel", FUEHLER, True)

    melder, zaehler = ETAProblemBinarySensor(anlage), ETAErrorSensor(anlage)
    assert melder.is_on and zaehler.native_value == 1
    for entitaet in (melder, zaehler):
        attribute = entitaet.extra_state_attributes
        assert [f["meldung"] for f in attribute["fehler"]] == [DRUCK]
        assert [f["meldung"] for f in attribute["quittiert"]] == [FUEHLER]

    assert await async_quittieren(anlage, "Kessel", DRUCK, True)
    assert not melder.is_on and zaehler.native_value == 0
    assert hass.session.gesetzte_werte == [], "an die Heizung geht nichts"


async def test_es_bleibt_bei_der_naechsten_abfrage_und_nach_einem_neustart(hass, entry, anlage):
    await async_quittieren(anlage, "Kessel", FUEHLER, True)
    hass.session.errors_xml = FEHLER_XML.replace("12:47:50", "18:00:00")
    await fehler_lesen(anlage)
    assert meldungen(anlage.quittiert) == [FUEHLER], "die Uhrzeit zählt nicht"

    neu, _ = await setup_integration(hass, entry)
    await fehler_lesen(neu)
    assert (meldungen(neu.errors), meldungen(neu.quittiert)) == ([DRUCK], [FUEHLER])


async def test_verschwindet_die_meldung_verfaellt_es(hass, anlage, aschebox_ohne_hass):
    await async_quittieren(anlage, "Kessel", FUEHLER, True)
    hass.session.errors_xml = hass.session.LEERE_FEHLER
    await fehler_lesen(anlage)
    assert anlage.quittiert == [] and aschebox_ohne_hass.speicher[SPEICHER] == {"stoerungen": []}

    hass.session.errors_xml = FEHLER_XML
    await fehler_lesen(anlage)
    assert meldungen(anlage.errors) == [DRUCK, FUEHLER], "kommt sie wieder, ist sie neu"


async def test_antwortet_die_heizung_nicht_bleibt_es(hass, anlage):
    await async_quittieren(anlage, "Kessel", FUEHLER, True)
    hass.session.fail_uris = {"/user/errors"}
    await fehler_lesen(anlage)
    hass.session.fail_uris = set()
    await fehler_lesen(anlage)
    assert meldungen(anlage.quittiert) == [FUEHLER]


async def test_zuruecknehmen(anlage):
    await async_quittieren(anlage, "Kessel", FUEHLER, True)
    assert await async_quittieren(anlage, "Kessel", FUEHLER, False)
    assert anlage.quittiert == [] and FUEHLER in meldungen(anlage.errors)
    assert not await async_quittieren(anlage, "Kessel", FUEHLER, False)
    assert not await async_quittieren(anlage, "HK1", FUEHLER, True), "anderer Funktionsblock"


async def test_das_logbuch_nennt_die_person_und_kein_ende_der_stoerung(hass, anlage):
    wer = person(hass)
    await async_quittieren(anlage, "Kessel", FUEHLER, True, wer)
    await fehler_lesen(anlage)
    await async_quittieren(anlage, "Kessel", FUEHLER, False, wer)
    await fehler_lesen(anlage)
    assert [e["message"] for e in eintraege(hass)] == [
        f"Kessel: {FUEHLER} – in Home Assistant quittiert, an der Heizung steht sie weiter an – Anna",
        f"Kessel: {FUEHLER} – Quittierung in Home Assistant zurückgenommen – Anna",
    ]
    assert {e["entity_id"] for e in eintraege(hass)} == {MELDER}


async def test_aendert_sich_nur_der_messwert_ist_es_dieselbe_meldung(hass, anlage):
    """Zwischen Anzeige und Tippen kann die Anlage einen neuen Wert in die Meldung schreiben."""
    hass.session.errors_xml = FEHLER_XML.replace("0,00 bar", "0,40 bar")
    await fehler_lesen(anlage)
    assert await async_quittieren(anlage, "Kessel", DRUCK, True)
    assert meldungen(anlage.quittiert) == ["Wasserdruck zu niedrig 0,40 bar"]
    hass.session.errors_xml = FEHLER_XML.replace("0,00 bar", "0,85 bar")
    await fehler_lesen(anlage)
    assert meldungen(anlage.quittiert) == ["Wasserdruck zu niedrig 0,85 bar"], "sie bleibt quittiert"
    assert await async_quittieren(anlage, "Kessel", DRUCK, False)
    assert anlage.quittiert == []


@pytest.mark.parametrize(
    ("eine", "andere", "gleich"),
    [
        ("Druck zu niedrig 0,85 bar", "Druck zu niedrig 0,40 bar", True),
        ("Übertemperatur 95 °C", "Übertemperatur 96 °C", True),
        ("Durchfluss zu gering 3 l/min", "Durchfluss zu gering 12 l/min", True),
        ("Strom zu hoch 5 mA", "Strom zu hoch 6 mA", True),
        ("Spannung 12kV", "Spannung 14kV", True),
        ("Fühler 1 unterbrochen", "Fühler 2 unterbrochen", False),
        ("Netzteil 1 Ausfall", "Netzteil 2 Ausfall", False),
        ("Zone 1 Vorlauf", "Zone 2 Vorlauf", False),
        ("Stufe 1 Weiter", "Stufe 2 Weiter", False),
        ("Ausgang 1 A defekt", "Ausgang 2 A defekt", False),
        ("Kreis 1 K", "Kreis 2 K", False),
    ],
)
def test_ein_messwert_macht_keine_andere_meldung_daraus(eine, andere, gleich):
    a, b = (ETAError("Kessel", text, "Error", "", "") for text in (eine, andere))
    assert (kennung(a) == kennung(b)) is gleich


async def test_der_befehl_der_karte(hass, entry, anlage):
    antworten = []
    verbindung = SimpleNamespace(
        context=lambda msg: person(hass),
        send_result=lambda nummer, ergebnis: antworten.append(ergebnis),
        send_error=lambda nummer, grund, text: antworten.append(grund),
    )
    hass.config_entries.async_loaded_entries = lambda domain: [entry]
    entry.runtime_data = anlage
    befehl = {"id": 1, "eintrag": entry.entry_id, "block": "Kessel", "meldung": FUEHLER, "quittiert": True}
    quittieren = inspect.unwrap(_ws_quittieren)
    await quittieren(hass, verbindung, befehl)
    await quittieren(hass, verbindung, {**befehl, "eintrag": "fremd"})
    assert antworten == [{"erledigt": True}, "nicht_gefunden"]
    assert meldungen(anlage.quittiert) == [FUEHLER]


def test_nur_administratoren_quittieren(hass):
    """Danach sieht die Störung niemand mehr, und zurücknehmen lässt sie sich nur in den Einstellungen."""
    with pytest.raises(Unauthorized):
        _ws_quittieren(hass, SimpleNamespace(user=SimpleNamespace(is_admin=False)), {"id": 1})
