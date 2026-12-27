"""Mehrere Fernleitungen - bis zu acht, jede mit Zustand und Fernpumpe.

Der Funktionsblock stammt aus dem Menübaum der zweiten Anlage des
Entwicklers. Dass eine Anlage zwei davon führt, mit den Nummern 10331 und
10332 und eigenen Namen, zeigt eine gemeldete Anlage.
"""

from __future__ import annotations

import re

import pytest
import xmltodict

from eta_heating_ws.bloecke import bloecke_im_menue, einrichtung, vorschlagen
from eta_heating_ws.uebersicht import anlage

from .conftest import FIXTURES, FakeConfigEntry
from .test_hackgut import einrichten

ZWEITANLAGE = (FIXTURES / "menu_zweitanlage.xml").read_text(encoding="utf-8")
FERNLEITUNG = re.search(r'<fub name="Fernl" uri="/121/10331">.*?</fub>', ZWEITANLAGE, re.DOTALL)[0]


def menu(*namen: str) -> str:
    """Der Menübaum mit so vielen Fernleitungen, wie Namen angegeben sind, die erste mit der höchsten Nummer."""
    neue = [
        FERNLEITUNG.replace('name="Fernl"', f'name="{name}"', 1).replace("/121/10331", f"/121/1033{nummer}")
        for nummer, name in reversed(list(enumerate(namen, start=1)))
    ]
    return ZWEITANLAGE.replace(FERNLEITUNG, "".join(neue))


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


def teile(hass, eingerichtet) -> dict[str, dict]:
    return {teil["id"]: teil for teil in anlage(hass, eingerichtet)["teile"] if teil["art"] == "fernleitung"}


async def test_eine_fernleitung_behaelt_ihre_schluessel_und_nennt_jetzt_ihren_zustand(hass):
    hass.session.menu = ZWEITANLAGE
    hass.session.texte |= {"/121/10331/0/0/12424": "Bereit", "/121/10331/0/11106/2001": "Aus"}
    eingerichtet = eintrag(ZWEITANLAGE)
    coordinator, nach_schluessel = await einrichten(hass, eingerichtet)

    assert nach_schluessel["fernleitung_pumpe"].entity_id == "sensor.eta_heizung_fernleitung_pumpe"
    assert nach_schluessel["fernleitung_pumpe"].native_value == "Aus"
    assert nach_schluessel["fernleitung_zustand"].native_value == "Bereit"
    assert not [key for key in nach_schluessel if key.startswith("fernleitung2")]
    assert list(teile(hass, eingerichtet)) == ["fernleitung"]


@pytest.mark.parametrize("anzahl", [2, 8])
async def test_jede_fernleitung_liest_ihren_eigenen_block(hass, anzahl):
    namen = ["Werkstatt", "Haus Nord", "Fernl 3", "Fernl 4", "Fernl 5", "Fernl 6", "Fernl 7", "Stall"][:anzahl]
    menue = menu(*namen)
    hass.session.menu = menue
    hass.session.texte |= {f"/121/1033{n}/0/0/12424": f"Zustand {n}" for n in range(1, anzahl + 1)}
    eingerichtet = eintrag(menue)
    coordinator, nach_schluessel = await einrichten(hass, eingerichtet)

    for nummer in range(1, anzahl + 1):
        teil = "fernleitung" if nummer == 1 else f"fernleitung{nummer}"
        assert coordinator.discovered_uris[f"{teil}_pumpe"] == f"/121/1033{nummer}/0/11106/2001"
        assert nach_schluessel[f"{teil}_zustand"].native_value == f"Zustand {nummer}"
        anhang = "" if nummer == 1 else f"_{nummer}"
        assert nach_schluessel[f"{teil}_zustand"].entity_id == f"sensor.eta_heizung_fernleitung{anhang}_zustand"
    gezeigt = teile(hass, eingerichtet)
    assert [teil["nummer"] for teil in gezeigt.values()] == list(range(1, anzahl + 1))
    assert gezeigt["fernleitung"]["bezeichnung"] == "Werkstatt"
    assert gezeigt["fernleitung2"]["bezeichnung"] == "Haus Nord"
    assert all("bezeichnung" not in gezeigt[f"fernleitung{n}"] for n in range(3, min(anzahl, 7) + 1)), "Namen ab Werk"
    assert {teil["von"] for teil in gezeigt.values()} == {"puffer"}


async def test_eine_neunte_fernleitung_bleibt_uebrig():
    bloecke = bloecke_im_menue(xmltodict.parse(menu(*[f"Leitung {n}" for n in range(1, 10)])))
    teile_je_block = vorschlagen(bloecke)
    assert [block.name for block in bloecke if block.art == "fernleitung" and block.uri not in teile_je_block] == ["Leitung 9"]
