"""Die Heizkurve eines Heizkreises: lesen, in der Karte zeigen, mit Schreibzugriff stellen.

Mit dem Menübaum der Anlage des Nutzers: Unter HK > Heizkreis > Heizkurve
stehen "Vorlauf bei -10°C", "Vorlauf bei +10°C" und "Vorlauf Absenkung",
unter Heizkreis die Heizgrenzen und unter Heizkreis > Vorlauf "Vorlauf
Max". Den stellt am Display nur, wer das Passwort hat: Er wird nur
gelesen und in der Karte gezeigt. Wie die Anlage sie in /user/varinfo meldet, ist hier
angenommen: in °C mit Skalierung 10, wie die Temperaturen der Zeitfenster.
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import HomeAssistantError

from eta_heating_ws import number as number_platform
from eta_heating_ws.uebersicht import _teil
from eta_heating_ws.uri_discovery import async_discover_uris
from eta_heating_ws.api import ETAApiClient

from .conftest import FIXTURES
from .test_alte_menuestruktur import suchen
from .test_sensors import setup_integration

HK = "/120/10101/0/0"
URIS = {
    "kurve_minus10": f"{HK}/12104",
    "kurve_plus10": f"{HK}/12103",
    "vorlauf_absenkung": f"{HK}/12107",
    "heizgrenze_heizen": f"{HK}/12096",
    "heizgrenze_absenken": f"{HK}/12097",
    "vorlauf_max": f"{HK}/12108",
}
ROH = {
    "kurve_minus10": 550,
    "kurve_plus10": 320,
    "vorlauf_absenkung": 100,
    "heizgrenze_heizen": 160,
    "heizgrenze_absenken": 50,
    "vorlauf_max": 700,
}


def varinfo(name: str, schreibbar: bool = True) -> str:
    """So meldet die Testanlage einen Wert der Heizkurve in /user/varinfo."""
    return (
        f'<eta version="1.0"><varInfo uri="/u"><variable uri="/u" name="{name}" unit="°C" '
        f'decPlaces="1" fullName="Heizkreis > {name}" scaleFactor="10" advTextOffset="0" '
        f'isWritable="{1 if schreibbar else 0}"><type>DEFAULT</type><validValues>'
        '<min strValue="-20,0" unit="°C">-200</min><def strValue="0,0" unit="°C">0</def>'
        '<max strValue="90,0" unit="°C">900</max></validValues></variable></varInfo></eta>'
    )


async def einrichten(hass, entry, schreiben: bool = True, schreibbar: bool = True):
    """Richtet die Anlage des Nutzers ein; die Werte der Heizkurve stehen wie in ROH."""
    hass.session.menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    for teil, uri in URIS.items():
        hass.session.werte[uri] = {
            "value": str(ROH[teil]),
            "str_value": f"{ROH[teil] / 10:g}".replace(".", ","),
            "unit": "°C",
            "scale": "10",
        }
        hass.session.varinfos[uri] = varinfo(teil, schreibbar)
    entry.data["components"] = ["kessel", "hk1"]
    entry.data["enable_switches"] = schreiben
    coordinator, _ = await setup_integration(hass, entry)
    gesammelt: list = []
    await number_platform.async_setup_entry(hass, entry, gesammelt.extend)
    for zahl in gesammelt:
        zahl.async_write_ha_state = lambda: None
    return coordinator, {zahl.translation_key: zahl for zahl in gesammelt}


async def test_die_anlage_des_nutzers_fuehrt_die_heizkurve(hass):
    hass.session.menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris, _ = await async_discover_uris(client)

    assert {key: uris[f"heizkreis_{key}"] for key in URIS} == URIS


async def test_die_aeltere_anlage_nennt_die_heizgrenzen_tag_und_nacht(hass):
    """Software 3.42 von 2017: "Heizgrenze Tag" und "Heizgrenze Nacht" statt [Heizen] und [Absenken]."""
    uris, _ = await suchen(hass)

    assert uris["heizkreis_heizgrenze_heizen"] == "/121/10102/0/0/12096"
    assert uris["heizkreis_heizgrenze_absenken"] == "/121/10102/0/0/12097"
    assert uris["heizkreis2_kurve_minus10"] == "/121/10101/0/0/12104"


async def test_die_karte_bekommt_die_heizkurve_auch_ohne_schreibzugriff(hass, entry):
    coordinator, zahlen = await einrichten(hass, entry, schreiben=False)

    assert _teil(coordinator, "hk1", None)["heizkurve"] == {
        "kurve_minus10": 55.0,
        "kurve_plus10": 32.0,
        "vorlauf_absenkung": 10.0,
        "heizgrenze_heizen": 16.0,
        "heizgrenze_absenken": 5.0,
        "vorlauf_max": 70.0,
    }
    assert not any("kurve" in key or "heizgrenze" in key for key in zahlen)


async def test_ohne_heizkurve_im_menuebaum_bekommt_die_karte_keine(hass, entry):
    coordinator, _ = await setup_integration(hass, entry)
    assert "heizkurve" not in _teil(coordinator, "hk1", None)


async def test_die_heizkurve_bekommt_keine_eigenen_sensoren(hass, entry):
    hass.session.menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    entry.data["components"] = ["kessel", "hk1"]
    _, by_name = await setup_integration(hass, entry)
    assert not any("Heizgrenze" in name or "Vorlauf bei" in name for name in by_name)


async def test_mit_schreibzugriff_gibt_es_fuenf_zahlenfelder(hass, entry):
    _, zahlen = await einrichten(hass, entry)

    minus10 = zahlen["heizkreis_kurve_minus10_stellen"]
    assert minus10.native_value == 55.0
    assert minus10.native_unit_of_measurement == "°C"
    assert minus10.native_step == 0.5
    assert (minus10.native_min_value, minus10.native_max_value) == (10.0, 90.0), "der engere Bereich"
    assert minus10.entity_id == "number.eta_heizung_heizkreis_vorlauf_bei_minus_10_grad"
    assert zahlen["heizkreis_heizgrenze_heizen_stellen"].entity_id == (
        "number.eta_heizung_heizkreis_heizgrenze_heizen"
    )
    assert zahlen["heizkreis_heizgrenze_absenken_stellen"].native_value == 5.0
    assert zahlen["heizkreis_kurve_plus10_stellen"].native_value == 32.0
    absenkung = zahlen["heizkreis_vorlauf_absenkung_stellen"]
    assert absenkung.native_value == 10.0
    assert absenkung.native_unit_of_measurement == "K", "ein Abstand, keine Temperatur"
    assert absenkung.device_class is None
    assert absenkung.entity_id == "number.eta_heizung_heizkreis_vorlauf_absenkung"
    assert len([key for key in zahlen if key.startswith("heizkreis_")]) == 5
    assert not any("max" in key for key in zahlen), "Vorlauf Max stellt nur, wer das Passwort hat"


async def test_schreibt_den_rohwert_mit_der_skalierung_der_anlage(hass, entry):
    _, zahlen = await einrichten(hass, entry)
    hass.session.gesetzte_werte.clear()

    await zahlen["heizkreis_heizgrenze_heizen_stellen"].async_set_native_value(17.5)

    assert hass.session.gesetzte_werte == [(URIS["heizgrenze_heizen"], "175")]


async def test_ausserhalb_der_grenzen_wird_nicht_geschrieben(hass, entry):
    _, zahlen = await einrichten(hass, entry)
    hass.session.gesetzte_werte.clear()

    with pytest.raises(HomeAssistantError):
        await zahlen["heizkreis_kurve_minus10_stellen"].async_set_native_value(5)
    assert hass.session.gesetzte_werte == []


async def test_meldet_die_anlage_sie_nicht_als_beschreibbar_gibt_es_kein_zahlenfeld(hass, entry):
    coordinator, zahlen = await einrichten(hass, entry, schreibbar=False)

    assert not any("kurve" in key or "heizgrenze" in key for key in zahlen)
    assert _teil(coordinator, "hk1", None)["heizkurve"]["kurve_minus10"] == 55.0
