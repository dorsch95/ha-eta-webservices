"""Ob eine Pumpe läuft, wenn die Heizung es nur über einen Zustand oder eine Drehzahl sagt, siehe pumpen.py."""

from __future__ import annotations

import pytest

from eta_heating_ws.api import ETAValue
from eta_heating_ws.diagnostics import async_get_config_entry_diagnostics
from eta_heating_ws.pumpen import HEIZKREIS_LAEUFT, ein_oder_aus

from .conftest import ohne_objekt
from .test_alte_menuestruktur import HK_1, HK_2, MENU, NAMEN
from .test_sensors import setup_integration

HK = "/120/10101/0/0/12090"

ZUSTAENDE = {
    2200: "Aus", 2201: "Ein [Heizen]", 2202: "Ein [Absenken]", 2203: "Ein Urlaub", 2204: "Aus nach Warmwasser",
    2205: "Aus Freigabe", 2206: "Aus Soll [Heizen]", 2207: "Aus Soll [Absenken]", 2208: "Aus Soll Urlaub",
    2209: "Aus Raum [Heizen]", 2210: "Aus Raum [Absenken]", 2211: "Aus Raum Urlaub", 2212: "Aus Heizgrenze [Heizen]",
    2213: "Aus Heizgrenze [Absenken]", 2214: "Aus Heizgrenze Urlaub", 2215: "Aus Sommer", 2216: "Aus Warmwasser",
    2217: "Ein Frostschutz", 2218: "Ein Frostschutz Vorlauf", 2219: "Ein Restwärme", 2220: "Ein Abschöpfen",
    2221: "Ein Estrich", 2222: "Ein Fühlerfehler", 2223: "Ein Frostschutz Vorlauf", 2224: "Solar abschöpfen",
    2225: "Aus Verriegelt", 2226: "Ein", 2227: "Bereit", 2228: "Ventile öffnen", 2229: "VL-hoch, Mischer schließen",
}
"""Alle Zustände eines Heizkreises, wie sie die zweite Anlage des Entwicklers nennt (menu_zweitanlage.xml)."""


@pytest.mark.parametrize("nummer, wort", ZUSTAENDE.items())
def test_der_heizkreis_laeuft_wenn_sein_zustand_mit_ein_beginnt(nummer, wort):
    laeuft = wort.startswith("Ein") or wort == "Solar abschöpfen"
    wert = ein_oder_aus(HK, ETAValue(float(nummer), wort, "", True))
    assert (wert.text, wert.is_text) == ("Ein" if laeuft else "Aus", True)
    assert (nummer in HEIZKREIS_LAEUFT) is laeuft


def test_es_zaehlt_die_nummer_nicht_das_wort():
    """Eine alte Regelung sagt "Ein Tag", eine andere Sprache etwas ganz anderes."""
    assert ein_oder_aus(HK, ETAValue(2201.0, "Ein Tag", "", True)).text == "Ein"
    assert ein_oder_aus(HK, ETAValue(2212.0, "Off heating limit", "", True)).text == "Aus"
    assert ein_oder_aus(HK, ETAValue(9999.0, "Unbekannter Zustand", "", True)).text == "Aus"


@pytest.mark.parametrize(
    "uri, wert, erwartet",
    [
        ("/121/10111/0/0/12274", ETAValue(100.0, "100", "%", False), "Ein"),
        ("/121/10111/0/0/12274", ETAValue(0.0, "0", "%", False), "Aus"),
        ("/121/10221/0/0/12278", ETAValue(35.0, "35", "%", False), "Ein"),
        ("/121/10221/0/0/12278", ETAValue(None, "---", "%", False), "---"),
        ("/121/10111/0/0/12274", ETAValue(1041.0, "Ein", "", True), "Ein"),
        ("/120/10101/0/11124/2001", ETAValue(950.0, "Aus", "", True), "Aus"),
        ("/120/10101/0/0/12092", ETAValue(1005.0, "Heizen", "", True), "Heizen"),
        ("", ETAValue(12.0, "12", "°C", False), "12"),
    ],
)
def test_eine_drehzahl_wird_zu_ein_oder_aus_alles_andere_bleibt(uri, wert, erwartet):
    assert ein_oder_aus(uri, wert).text == erwartet


async def test_ein_heizkreis_ohne_eigene_pumpe_zeigt_ob_er_laeuft(hass, entry):
    """Bis zum Sensor: Heizkreis 1 hat keine Pumpe im Menü, Heizkreis 2 schon. Beide sagen "Ein" oder "Aus"."""
    hass.session.menu = ohne_objekt(MENU, f"{HK_1}/0/11124/0")
    hass.session.varinfo_unterstuetzt = False
    hass.session.nur_lesen = True
    hass.session.werte[f"{HK_1}/0/0/12090"] = {"value": "2212", "str_value": "Aus Heizgrenze Tag", "text_offset": "2200"}
    entry.data["components"] = ["kessel", "hk1", "hk2"]
    entry.data["fub_names"] = {k: v for k, v in NAMEN.items() if k.startswith("hk")}
    coordinator, by_name = await setup_integration(hass, entry)

    assert coordinator.discovered_uris["heizkreis2_anforderung"] == f"{HK_2}/0/11124/2001"
    assert by_name["Heizkreis Anforderung"].native_value == "Aus"

    entry.runtime_data = coordinator
    messwerte = (await async_get_config_entry_diagnostics(hass, entry))["messwerte"]
    assert messwerte["heizkreis_anforderung"]["letzter_wert"] == "Aus Heizgrenze Tag", "die Diagnose nennt die Worte der Heizung"
    assert messwerte["heizkreis_anforderung"]["umgerechnet"] == "Aus"
    assert "umgerechnet" not in messwerte["heizkreis2_anforderung"]

    hass.session.werte[f"{HK_1}/0/0/12090"] = {"value": "2202", "str_value": "Ein Nacht", "text_offset": "2200"}
    coordinator.data = await coordinator._async_update_data()
    assert by_name["Heizkreis Anforderung"].native_value == "Ein"
