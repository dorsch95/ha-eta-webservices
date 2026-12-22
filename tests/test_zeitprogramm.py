"""Tests für das Zeitprogramm eines Heizkreises: Heizzeit oder Absenkzeit."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass

from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.uri_discovery import async_discover_uris

from .test_sensors import setup_integration
from .test_thermostat import aufbauen

SCHALTZUSTAND = "/120/10101/12113/0/1109"


async def test_zeitprogramm_zeigt_heizzeit_und_absenkzeit(hass, entry):
    coordinator, by_name = await setup_integration(hass, entry)
    sensor = by_name["Heizkreis Zeitprogramm"]
    assert sensor.device_class == SensorDeviceClass.ENUM
    assert sensor.options == ["heizzeit", "absenkzeit"]
    assert sensor.native_unit_of_measurement is None
    assert sensor.native_value == "heizzeit"

    hass.session.geschrieben[SCHALTZUSTAND] = "1802"
    await coordinator.async_refresh()
    assert sensor.native_value == "absenkzeit"


async def test_zeitprogramm_nur_wo_der_menuebaum_es_hat(hass, entry):
    """HK2 der Testanlage führt keine Heizzeiten - dann kein Sensor mit "-"."""
    coordinator, by_name = await setup_integration(hass, entry)
    assert "Heizkreis 2 Zeitprogramm" not in by_name
    assert "heizkreis2_zeitprogramm" not in coordinator.sensor_defs


async def test_unbekannter_schaltzustand_ist_kein_zustand(hass, entry):
    coordinator, by_name = await setup_integration(hass, entry)
    coordinator.data["heizkreis_zeitprogramm"].text = "Störung"
    assert by_name["Heizkreis Zeitprogramm"].native_value is None
    assert coordinator.zustand("heizkreis_zeitprogramm") is None
    assert coordinator.zustand("kessel_zustand") is None, "ohne feste Zustände"


async def test_zeitprogramm_wird_auch_ueber_die_kennung_gefunden(hass, menu_xml):
    """Etwa bei einem Display in anderer Sprache."""
    hass.session.menu = menu_xml.replace('name="Heizzeiten"', 'name="Heating times"')
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    ueber_kennung: set = set()
    uris, _ = await async_discover_uris(client, {}, ueber_kennung)
    assert uris["heizkreis_zeitprogramm"] == SCHALTZUSTAND
    assert "heizkreis_zeitprogramm" in ueber_kennung


async def test_thermostat_nennt_das_zeitprogramm(hass, entry, menu_xml):
    coordinator, _, thermostate = await aufbauen(hass, entry, menu_xml)
    thermostat = thermostate["heizkreis_thermostat"]
    assert thermostat.extra_state_attributes["zeitprogramm"] == "heizzeit"
    hass.session.geschrieben[SCHALTZUSTAND] = "1802"
    await coordinator.async_refresh()
    assert thermostat.extra_state_attributes["zeitprogramm"] == "absenkzeit"


