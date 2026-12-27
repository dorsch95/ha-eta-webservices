"""Mehr als vier Heizkreise - bis zu acht, auch an zwei Reglern.

Der Funktionsblock stammt aus dem Menübaum einer echten Anlage. Dass eine
Anlage fünf Heizkreise hat, einen am ersten Regler und vier am zweiten,
zeigt eine gemeldete.
"""

from __future__ import annotations

import re

import pytest
import xmltodict

from eta_heating_ws import number as number_platform
from eta_heating_ws import select as select_platform
from eta_heating_ws.bloecke import bloecke_im_menue, einrichtung, vorschlagen
from eta_heating_ws.uebersicht import anlage

from .conftest import FIXTURES, FakeConfigEntry
from .test_hackgut import einrichten
from .test_heizkurve import varinfo

EPE = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
HEIZKREIS = re.search(r'<fub uri="/120/10101" name="HK">.*?</fub>', EPE, re.DOTALL)[0]

FUENF = [("/120/10101", "HK"), ("/121/10101", "Keller"), ("/121/10102", "HK2"), ("/121/10103", "HK3"), ("/121/10104", "HK4")]
"""Die Adressen wie an der gemeldeten Anlage. Die Nummer 1 ist doppelt, der zweite Block bekommt Platz 5."""

ACHT = [(f"/{regler}/1010{n}", "HK" if n == 1 else f"HK{n}") for regler in (120, 121) for n in range(1, 5)]


def menu(bloecke: list[tuple[str, str]]) -> str:
    neue = [
        HEIZKREIS.replace('name="HK"', f'name="{name}"', 1).replace("/120/10101", adresse) for adresse, name in bloecke
    ]
    return EPE.replace(HEIZKREIS, "".join(neue))


def eintrag(menue: str) -> FakeConfigEntry:
    """Eingerichtet, wie der Dialog es vorschlägt."""
    bloecke = bloecke_im_menue(xmltodict.parse(menue))
    komponenten, namen, adressen = einrichtung(bloecke, vorschlagen(bloecke))
    return FakeConfigEntry(
        data={
            "host": "192.0.2.10", "port": 8080, "components": komponenten,
            "fub_names": namen, "fub_adressen": adressen, "fehlende_ausblenden": True,
        }
    )


def heizkreise(hass, eingerichtet) -> dict[str, dict]:
    return {teil["id"]: teil for teil in anlage(hass, eingerichtet)["teile"] if teil["art"] == "heizkreis"}


@pytest.mark.parametrize(("bloecke", "plaetze"), [(FUENF, [1, 5, 2, 3, 4]), (ACHT, list(range(1, 9)))], ids=["fünf", "acht"])
async def test_jeder_heizkreis_liest_seinen_eigenen_block(hass, bloecke, plaetze):
    menue = menu(bloecke)
    hass.session.menu = menue
    for (adresse, _name), platz in zip(bloecke, plaetze):
        hass.session.werte[f"{adresse}/0/11060/0"] = {
            "value": str(300 + platz), "str_value": f"{30 + platz / 10}", "unit": "°C", "scale": "10"
        }
    eingerichtet = eintrag(menue)
    coordinator, nach_schluessel = await einrichten(hass, eingerichtet)

    for (adresse, _name), platz in zip(bloecke, plaetze):
        praefix, anhang = ("heizkreis", "") if platz == 1 else (f"heizkreis{platz}", f"_{platz}")
        assert coordinator.discovered_uris[f"{praefix}_vorlauf"] == f"{adresse}/0/11060/0"
        vorlauf = nach_schluessel[f"{praefix}_vorlauf"]
        assert vorlauf.native_value == pytest.approx(30 + platz / 10)
        assert vorlauf.entity_id == f"sensor.eta_heizung_heizkreis{anhang}_vorlauftemperatur"
        assert coordinator.discovered_uris[f"{praefix}_zeitprogramm"] == f"{adresse}/12113/0/1109"
        assert nach_schluessel[f"{praefix}_zeitprogramm"].entity_id == f"sensor.eta_heizung_heizkreis{anhang}_zeitprogramm"
    gezeigt = heizkreise(hass, eingerichtet)
    assert [teil["nummer"] for teil in gezeigt.values()] == sorted(plaetze)
    assert {teil["von"] for teil in gezeigt.values()} == {"puffer"}
    if len(bloecke) == 5:
        assert gezeigt["hk5"]["bezeichnung"] == "Keller"


async def test_betriebsart_und_heizkurve_des_fuenften_schreiben_in_seinen_block(hass):
    menue = menu(FUENF)
    hass.session.menu = menue
    kurve = "/121/10101/0/0/12104"
    hass.session.werte[kurve] = {"value": "550", "str_value": "55,0", "unit": "°C", "scale": "10"}
    hass.session.varinfos[kurve] = varinfo("Vorlauf bei -10°C")
    eingerichtet = eintrag(menue)
    await einrichten(hass, eingerichtet)
    auswahlen: list = []
    await select_platform.async_setup_entry(hass, eingerichtet, auswahlen.extend)
    betriebsart = next(e for e in auswahlen if e.translation_key == "heizkreis5_betriebsart")
    betriebsart.async_write_ha_state = lambda: None
    assert betriebsart.entity_id == "select.eta_heizung_heizkreis_5_betriebsart"
    hass.session.gesetzte_werte.clear()
    await betriebsart.async_select_option("absenken")
    assert [uri for uri, _wert in hass.session.gesetzte_werte] == ["/121/10101/0/0/12230"]

    zahlen: list = []
    await number_platform.async_setup_entry(hass, eingerichtet, zahlen.extend)
    [steilheit] = [e for e in zahlen if e.translation_key == "heizkreis5_kurve_minus10_stellen"]
    steilheit.async_write_ha_state = lambda: None
    assert steilheit.entity_id == "number.eta_heizung_heizkreis_5_vorlauf_bei_minus_10_grad"
    hass.session.gesetzte_werte.clear()
    await steilheit.async_set_native_value(52)
    assert hass.session.gesetzte_werte == [(kurve, "520")]


async def test_mit_bis_zu_vier_heizkreisen_bleibt_alles_wie_es_war(hass):
    menue = menu(FUENF[:1] + FUENF[2:])
    hass.session.menu = menue
    coordinator, nach_schluessel = await einrichten(hass, eintrag(menue))
    assert [k for k in coordinator.components if k.startswith("hk")] == ["hk1", "hk2", "hk3", "hk4"]
    assert not [key for key in nach_schluessel if re.match(r"heizkreis[5-8]_", key)]
