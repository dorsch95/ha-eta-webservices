"""Heizen und Absenken nur bis zur nächsten Schaltzeit, über die Tasten "Kommen" und "Gehen"."""

from __future__ import annotations

import pytest
from homeassistant.components.climate import HVACMode

from .conftest import load_menu
from .test_select import aufbauen

KOMMEN, GEHEN = "heizen_bis_absenkzeit", "absenken_bis_heizzeit"
EIN, AUS = "950", "949"


@pytest.fixture
async def auswahl(hass, entry):
    """Ein Heizkreis, dessen Menü beide Tasten führt."""
    hass.session.menu = load_menu().replace(
        '<object uri="/120/10101/0/0/12080" name="Ein/Aus Taste"/>',
        '<object uri="/120/10101/0/0/12080" name="Ein/Aus Taste"/>'
        '<object uri="/120/10101/0/0/12218" name="Kommen Taste"/><object uri="/120/10101/0/0/12231" name="Gehen Taste"/>',
    )
    coordinator, alle = await aufbauen(hass, entry)
    eine = alle["heizkreis_betriebsart"]
    hass.session.gesetzte_werte.clear()
    return eine


def tasten(auswahl) -> dict[str, str]:
    definition = auswahl.coordinator.select_defs["heizkreis_betriebsart"]
    namen = {taste["uri"]: modus for modus, taste in {**definition["tasten"], **definition["bis"]}.items()}
    return namen | {auswahl.coordinator.switch_defs["heizkreis_schalter"]["uri"]: "schalter"}


def gedrueckt(hass, auswahl) -> list[tuple[str, str]]:
    return [(tasten(auswahl)[uri], wert) for uri, wert in hass.session.gesetzte_werte]


async def waehlen(hass, auswahl, option) -> list[tuple[str, str]]:
    hass.session.gesetzte_werte.clear()
    await auswahl.async_select_option(option)
    await auswahl.coordinator.async_refresh()
    auswahl._handle_coordinator_update()
    return gedrueckt(hass, auswahl)


async def test_beide_stehen_zur_wahl(auswahl):
    assert auswahl.options == ["aus", "automatik", "heizen", "absenken", KOMMEN, GEHEN]
    assert auswahl.current_option == "automatik"


async def test_ohne_schreibrecht_oder_ohne_tasten_bleibt_es_bei_vier(hass, entry):
    _, alle = await aufbauen(hass, entry)
    assert alle["heizkreis_betriebsart"].options == ["aus", "automatik", "heizen", "absenken"]


@pytest.mark.parametrize("option", [KOMMEN, GEHEN])
async def test_aus_dem_zeitprogramm_genuegt_die_eine_taste(hass, auswahl, option):
    assert await waehlen(hass, auswahl, option) == [(option, EIN)]
    assert auswahl._erwartet is None and auswahl.current_option == option


@pytest.mark.parametrize("vorher", ["heizen", "absenken"])
async def test_sonst_wird_zuerst_das_zeitprogramm_gewaehlt(hass, auswahl, vorher):
    await waehlen(hass, auswahl, vorher)
    assert await waehlen(hass, auswahl, KOMMEN) == [("automatik", EIN), (KOMMEN, EIN)]
    assert auswahl.current_option == KOMMEN


async def test_ein_ausgeschalteter_heizkreis_geht_zuerst_an(hass, auswahl):
    for uri, name in tasten(auswahl).items():
        hass.session.geschrieben[uri] = AUS
    await auswahl.coordinator.async_refresh()
    assert auswahl.current_option == "aus"
    folge = await waehlen(hass, auswahl, KOMMEN)
    assert folge == [("schalter", EIN), ("automatik", EIN), (KOMMEN, EIN)]


async def test_wechsel_zwischen_beiden(hass, auswahl):
    await waehlen(hass, auswahl, KOMMEN)
    assert await waehlen(hass, auswahl, GEHEN) == [(GEHEN, EIN)], "die Anlage nimmt Kommen selbst zurück"
    assert auswahl.current_option == GEHEN


@pytest.mark.parametrize("danach", ["automatik", "heizen", "absenken"])
async def test_etwas_anderes_beendet_es(hass, auswahl, danach):
    await waehlen(hass, auswahl, KOMMEN)
    assert await waehlen(hass, auswahl, danach) == [(KOMMEN, AUS), (danach, EIN)]
    assert auswahl.current_option == danach


async def test_steht_die_taste_noch_auf_ein_wird_sie_immer_zurueckgestellt(hass, auswahl):
    """Jemand hat am Display auf dauerndes Heizen gestellt, die Taste "bis zur nächsten Schaltzeit" blieb an.

    Ohne das Zurückstellen stünde nach "Auto" wieder "bis zur nächsten Absenkzeit" da.
    """
    await waehlen(hass, auswahl, KOMMEN)
    definition = auswahl.coordinator.select_defs["heizkreis_betriebsart"]["tasten"]
    hass.session.geschrieben[definition["automatik"]["uri"]] = AUS
    hass.session.geschrieben[definition["heizen"]["uri"]] = EIN
    await auswahl.coordinator.async_refresh()
    auswahl._handle_coordinator_update()
    assert auswahl.current_option == "heizen"
    assert await waehlen(hass, auswahl, "automatik") == [(KOMMEN, AUS), ("automatik", EIN)]
    assert auswahl.current_option == "automatik"


async def test_ohne_voreinstellung_geht_der_thermostat_nur_aus_eco_zurueck(hass, auswahl):
    """Eine Automatisierung, die die Voreinstellung nur aufhebt, stellt nichts um, was nicht auf Eco steht."""
    from eta_heating_ws.climate import ETAThermostat

    thermostat = object.__new__(ETAThermostat)
    thermostat.coordinator = auswahl.coordinator
    thermostat._betriebsart = "heizkreis_betriebsart"
    thermostat._context = None
    thermostat.async_write_ha_state = lambda: None
    auswahl.coordinator.betriebsart_auswahl["heizkreis_betriebsart"] = auswahl

    async def ohne(vorher: str) -> str:
        await waehlen(hass, auswahl, vorher)
        hass.session.gesetzte_werte.clear()
        await thermostat.async_set_preset_mode("none")
        await auswahl.coordinator.async_refresh()
        auswahl._handle_coordinator_update()
        return auswahl.current_option

    for vorher in ("automatik", "heizen", KOMMEN, "aus"):
        assert await ohne(vorher) == vorher, vorher
        assert hass.session.gesetzte_werte == [], vorher
    assert await ohne("absenken") == "heizen"
    assert await ohne(GEHEN) == "automatik"


async def test_zur_schaltzeit_schreibt_die_integration_nichts(hass, auswahl):
    """Die Anlage stellt die Taste selbst zurück, danach gilt wieder das Zeitprogramm."""
    await waehlen(hass, auswahl, KOMMEN)
    hass.session.gesetzte_werte.clear()
    hass.session.geschrieben["/120/10101/0/0/12218"] = AUS
    await auswahl.coordinator.async_refresh()
    auswahl._handle_coordinator_update()
    assert auswahl.current_option == "automatik"
    assert hass.session.gesetzte_werte == []


async def test_nachgelesen_werden_alle_fuenf_tasten(auswahl):
    assert len(auswahl._nachzulesen()) == 5


async def test_der_thermostat_zeigt_dabei_das_zeitprogramm(hass, auswahl):
    from eta_heating_ws.climate import ETAThermostat

    thermostat = object.__new__(ETAThermostat)
    thermostat.coordinator = auswahl.coordinator
    thermostat._betriebsart = "heizkreis_betriebsart"
    for option, voreinstellung in ((KOMMEN, "none"), (GEHEN, "eco"), ("automatik", "none")):
        await waehlen(hass, auswahl, option)
        assert thermostat.hvac_mode == HVACMode.AUTO
        assert thermostat.preset_mode == voreinstellung


WORTE = {
    "automatik": "Auto",
    "heizen": "Heizen: Dauernd",
    "absenken": "Absenken: Dauernd",
    "aus": "Aus",
    KOMMEN: "Heizen: Bis zur nächsten Absenkzeit",
    GEHEN: "Absenken: Bis zur nächsten Heizzeit",
}


def test_auswahl_und_karte_nennen_die_betriebsart_gleich():
    """Dieselben Worte wie am Display der Heizung, an jedem Heizkreis und in der Karte."""
    import json
    import pathlib

    ordner = pathlib.Path(__file__).parent.parent / "custom_components" / "eta_heating_ws"
    texte = json.loads((ordner / "translations" / "de.json").read_text(encoding="utf-8"))["entity"]
    karte = (ordner / "oberflaeche" / "eta-uebersicht-karte.js").read_text(encoding="utf-8")
    for nummer in ("", *range(2, 9)):
        assert texte["select"][f"heizkreis{nummer}_betriebsart"]["state"] == WORTE
        assert texte["sensor"][f"heizkreis{nummer}_zeitprogramm"]["state"] == {"heizzeit": "Heizen", "absenkzeit": "Absenken"}
        assert texte["climate"][f"heizkreis{nummer}_thermostat"]["state_attributes"] == {"preset_mode": {"state": {"eco": "Absenken"}}}
    for schluessel, wort in WORTE.items():
        assert f'    modus_{schluessel}: "{wort}",' in karte
