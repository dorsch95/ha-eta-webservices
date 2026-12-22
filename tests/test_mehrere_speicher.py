"""Mehrere Puffer und Warmwasser - mit dem Menübaum einer Testanlage.

Die Anlage hat zwei PufferFlex ("PufferFlex", "PufferFlex 2") und zwei
ältere Puffer ("Puffer", "Puffer 2"), alle als Kombispeicher, dazu zwei
Warmwasserspeicher: "WW" mit Zirkulation, "WW 2" ohne. "WW 2" führt die
Zirkulationszeiten trotzdem im Menübaum, ihr Zustand meldet "xxx".
"""

from __future__ import annotations

import xml.etree.ElementTree as ET


from .conftest import FIXTURES, namen_wie_im_dialog
from .test_sensors import setup_integration

MENU = (FIXTURES / "menu_mehrfach.xml").read_text(encoding="utf-8")
NS = "{http://www.eta.co.at/rest/v1}"
KOMPONENTEN = ["kessel", "puffer", "puffer2", "puffer3", "puffer4", "fwm", "fwm2"]
ZIRKULATION_WW2 = "/120/10112/0/0/12273"


def fenster_der_anlage() -> dict[str, tuple[int, int, int | None]]:
    """Je Zeitfenster ein Startwert; Temperatur nur bei den Ladezeiten fürs Warmwasser."""
    werte = {}

    def gehen(knoten, weg):
        for kind in knoten.findall(f"{NS}object"):
            name = kind.get("name")
            if name.startswith("Zeitfenster "):
                warm = any("Warmwasser" in teil for teil in weg) and not any(
                    "Zirkulation" in teil for teil in weg
                )
                erstes = name.endswith("1")
                wert = (550 if erstes else 0) if warm else None
                werte[kind.get("uri")] = (0, 96, wert) if erstes else (0, 0, wert)
            gehen(kind, [*weg, name])

    for fub in ET.fromstring(MENU).iter(f"{NS}fub"):
        gehen(fub, [fub.get("name")])
    return werte


async def aufbauen(hass, entry):
    hass.session.menu = MENU
    hass.session.zeitfenster.update(fenster_der_anlage())
    hass.session.texte[ZIRKULATION_WW2] = "xxx"
    entry.data["components"] = KOMPONENTEN
    entry.data["fub_names"] = namen_wie_im_dialog(MENU, KOMPONENTEN)
    coordinator, _ = await setup_integration(hass, entry)
    hass.config_entries.geladen.append(entry)
    return coordinator


def test_namen_kommen_der_reihe_nach_aus_der_anlage():
    assert namen_wie_im_dialog(MENU, KOMPONENTEN) == {
        "kessel": "Kessel",
        "sys": "Sys",
        "pufferflex": "PufferFlex",
        "pufferflex2": "PufferFlex 2",
        "pufferflex3": "Puffer",
        "pufferflex4": "Puffer 2",
        "fwm": "WW",
        "fwm2": "WW 2",
    }


async def test_jeder_speicher_bekommt_seine_werte(hass, entry):
    coordinator = await aufbauen(hass, entry)
    uris = coordinator.discovered_uris

    assert uris["fwm_warmwasser"] == "/120/10111/0/11129/0"
    assert uris["fwm2_warmwasser"] == "/120/10112/0/11129/0"
    assert uris["fwm_zirkulationspumpe"] == "/120/10111/0/11137/2001"
    assert "fwm2_zirkulationspumpe" not in uris, "WW 2 hat keine Zirkulation"
    assert "fwm2_zirkulationspumpe" not in coordinator.sensor_defs
    for komponente, block in (
        ("puffer", "/120/10601/"),
        ("puffer2", "/120/10602/"),
        ("puffer3", "/120/10251/"),
        ("puffer4", "/120/10252/"),
    ):
        assert uris[f"{komponente}_fuehler_1"].startswith(block), komponente
    assert coordinator.funktionsblock("puffer4") == "Puffer 2"
    assert coordinator.funktionsblock("fwm2") == "WW 2"


async def test_zeitprogramme_aller_speicher(hass, entry):
    coordinator = await aufbauen(hass, entry)

    assert "fwm2_12175" not in coordinator.zeitprogramm_defs, "WW 2 ohne Zirkulation"
    assert "nicht aktiviert" in coordinator.zeitprogramm_pruefung["fwm2_12175"]["grund"]
    for programm in (
        "fwm_12130",
        "fwm_12175",
        "fwm2_12130",
        "puffer_12235",
        "puffer2_12235",
        "puffer3_12235",
        "puffer4_12235",
        "puffer4_12130",
    ):
        assert programm in coordinator.zeitprogramm_defs, programm
    assert coordinator.zeitprogramm_art("fwm2_12130") == "warmwasser"
    assert coordinator.zeitprogramm_name("fwm2_12130") == "WW 2 › Warmwasserspeicher › Ladezeiten"
    assert coordinator.zeitprogramm_name("puffer4_12235") == "Puffer 2 › Warmwasser › Ladezeiten"


async def test_karte_liest_nur_was_sie_zeigt(hass, entry):
    """Jedes Programm kostet rund 30 Anfragen - die Karte fragt nur nach ihren."""
    from eta_heating_ws.zeitprogramm import _ws_zeitprogramme

    from .test_zeitprogramm_karte import befehl

    coordinator = await aufbauen(hass, entry)
    zirkulation = [p for p in coordinator.zeitprogramm_defs if coordinator.zeitprogramm_art(p) == "zirkulation"]
    vorher = hass.session.count

    verbindung = await befehl(
        hass, _ws_zeitprogramme, type="eta_heating_ws/zeitprogramme", arten=["zirkulation"]
    )
    gelesen = hass.session.count - vorher

    assert "fwm_12175" in zirkulation
    assert [p["programm"] for p in verbindung.ergebnisse[0][1]["programme"]] == zirkulation
    vorher = hass.session.count
    await befehl(hass, _ws_zeitprogramme, type="eta_heating_ws/zeitprogramme")
    assert gelesen < (hass.session.count - vorher) / 2
