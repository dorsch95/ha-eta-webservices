"""Eine Solaranlage mit zwei Kollektorfeldern.

Ein zweites Feld führt bisher eine gemeldete Anlage: "Kollektor 2" unter
"Eingänge" und je Feld ein Ventil unter "Ausgänge". Die Pumpe ist
gemeinsam, welches Feld gerade läuft, sagen die Ventile.
"""

from __future__ import annotations

import pytest

from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.uri_discovery import async_discover_uris

from .conftest import FakeConfigEntry, load_menu
from .test_sensors import setup_integration

SOLAR = "/120/10221"
FELD_2, VENTIL_1, VENTIL_2 = f"{SOLAR}/0/11249/0", f"{SOLAR}/0/11251/0", f"{SOLAR}/0/11256/0"
VENTILE = [("solar_ventil_1", VENTIL_1), ("solar_ventil_2", VENTIL_2)]


def zwei_felder(sprache: str = "de") -> str:
    """Der Menübaum einer echten Anlage, um das zweite Feld ergänzt."""
    feld, ventil = {"de": ("Kollektor 2", "Ventil Kollektor"), "en": ("Collector 2", "Valve collector")}[sprache]
    menu = load_menu()
    for stelle, neu in (
        (f'<object uri="{SOLAR}/0/11139/0"', f'<object uri="{FELD_2}" name="{feld}"/>'),
        (
            f'<object uri="{SOLAR}/0/11142/0"',
            f'<object uri="{VENTIL_1}" name="{ventil} 1"/><object uri="{VENTIL_2}" name="{ventil} 2"/>',
        ),
    ):
        assert menu.count(stelle) == 1
        menu = menu.replace(stelle, neu + stelle)
    return menu


def melden(hass, temperatur=("412", "41,2", "°C"), ventil_1="Aus", ventil_2="Ein") -> None:
    roh, text, einheit = temperatur
    hass.session.werte[FELD_2] = {"value": roh, "str_value": text, "unit": einheit, "scale": "10"}
    hass.session.texte.update({VENTIL_1: ventil_1, VENTIL_2: ventil_2})


async def solar(hass, menu: str):
    hass.session.menu = menu
    entry = FakeConfigEntry({"host": "192.0.2.10", "port": 8080, "scan_interval": 60, "components": ["kessel", "solar"], "fub_names": {}})
    return await setup_integration(hass, entry)


@pytest.mark.parametrize("sprache", ["de", "en"])
async def test_kollektor_2_und_die_ventile_werden_gefunden(hass, sprache):
    hass.session.menu = zwei_felder(sprache)
    uris, _ = await async_discover_uris(ETAApiClient(hass, hass.session, "192.0.2.10", 8080), {})
    assert uris["solar_kollektor"] == f"{SOLAR}/0/11139/0", "das erste Feld bleibt, wo es war"
    assert uris["solar_kollektor_2"] == FELD_2
    assert (uris["solar_ventil_1"], uris["solar_ventil_2"]) == (VENTIL_1, VENTIL_2)


async def test_sie_werden_zu_sensoren(hass):
    melden(hass)
    _, by_name = await solar(hass, zwei_felder())
    assert by_name["Kollektor 2 Temperatur"].native_value == 41.2
    assert by_name["Kollektor 1 Ventil"].native_value == "Aus"
    assert by_name["Kollektor 2 Ventil"].native_value == "Ein"


async def test_mit_nur_einem_feld_gibt_es_sie_nicht(hass):
    coordinator, by_name = await solar(hass, load_menu())
    assert not [key for key in coordinator.discovered_uris if key.startswith(("solar_ventil", "solar_kollektor_2"))]
    assert not [name for name in by_name if "Kollektor 2" in name or "Ventil" in name]


@pytest.mark.parametrize("temperatur", [("0", "---", ""), ("0", "xxx", "")])
async def test_ohne_fuehler_am_zweiten_feld_fallen_auch_die_ventile_weg(hass, temperatur):
    """Im Menü kann das zweite Feld stehen, ohne dass es eines gibt."""
    melden(hass, temperatur)
    coordinator, _ = await solar(hass, zwei_felder())
    assert not {"solar_kollektor_2", "solar_ventil_1", "solar_ventil_2"} & coordinator.discovered_uris.keys()
    assert "solar_kollektor" in coordinator.discovered_uris


async def test_ein_gestoerter_fuehler_bleibt(hass):
    """Mit Einheit ist es ein Fühler mit Unterbrechung oder Kurzschluss. Er kommt nach der Reparatur wieder."""
    melden(hass, ("600", "---", "°C"))
    coordinator, by_name = await solar(hass, zwei_felder())
    assert "solar_kollektor_2" in coordinator.discovered_uris
    assert by_name["Kollektor 2 Temperatur"].native_value is None


async def test_ein_ventil_ohne_klemme_faellt_einzeln_weg(hass):
    melden(hass, ventil_1="Keine Klemme zugewiesen")
    coordinator, _ = await solar(hass, zwei_felder())
    assert "solar_ventil_1" not in coordinator.discovered_uris
    assert {"solar_ventil_2", "solar_kollektor_2"} <= coordinator.discovered_uris.keys()


ALT = """<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1"><menu uri="/user/menu">
<fub uri="/40/10221" name="Solar">
  <object uri="/40/10221/0/0/12183" name="Zustand">
    <object uri="/40/10221/0/0/12275" name="Kollektor">
      <object uri="/40/10221/0/0/12755" name="Kollektor 1"/><object uri="/40/10221/0/0/12754" name="Ventil Kollektor 1"/>
      <object uri="/40/10221/0/0/12756" name="Kollektor 2"/><object uri="/40/10221/0/0/12777" name="Ventil Kollektor 2"/>
    </object>
    <object uri="/40/10221/0/0/12278" name="Kollektorpumpe"/>
  </object>
</fub>
</menu></eta>"""
"""Eine Regelung ohne Ein- und Ausgänge mit zwei Feldern. Ausgedacht: Gemeldet ist so eine Anlage noch nicht."""


async def test_an_einer_alten_regelung_stehen_beide_felder_unter_kollektor(hass):
    hass.session.menu = ALT
    uris, _ = await async_discover_uris(ETAApiClient(hass, hass.session, "192.0.2.10", 8080), {})
    assert {key: uri.rsplit("/", 1)[1] for key, uri in uris.items() if key.startswith("solar_")} == {
        "solar_kollektor": "12755",
        "solar_kollektor_2": "12756",
        "solar_ventil_1": "12754",
        "solar_ventil_2": "12777",
        "solar_pumpe": "12278",
        "solar_zustand": "12183",
    }
