"""Externe Anforderungen - fremde Geräte, die bei der Heizung Wärme anfordern.

Menüpunkte und Kennungen wie an einer gemeldeten Anlage, die zwei davon hat,
beide mit eigenem Namen. "Angeforderte Temperatur" und "Angeforderte
Leistung" stehen im Block doppelt; der erste Punkt zeigt nur "xxx".
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import xmltodict

from eta_heating_ws import switch as switch_platform
from eta_heating_ws import uebersicht
from eta_heating_ws.bloecke import bloecke_im_menue, einrichtung, vorschlagen
from eta_heating_ws.uebersicht import anlage
from eta_heating_ws.verbindungen import felder, moegliche_quellen, vorgabe

from .conftest import FIXTURES, FakeConfigEntry, load_menu
from .test_hackgut import einrichten

BLOCK = (FIXTURES / "fub_extern.xml").read_text(encoding="utf-8")


def menu(*namen: str) -> str:
    """Der Menübaum mit so vielen externen Anforderungen, wie Namen angegeben sind."""
    neue = [
        BLOCK.replace('name="Lüftung"', f'name="{name}"', 1).replace("/120/10311", f"/120/1031{nummer}")
        for nummer, name in enumerate(namen, start=1)
    ]
    return load_menu().replace("</menu>", f"{''.join(neue)}</menu>")


def eintrag(menue: str, **angaben) -> FakeConfigEntry:
    """Eingerichtet, wie der Dialog es vorschlägt."""
    bloecke = bloecke_im_menue(xmltodict.parse(menue))
    komponenten, namen, adressen = einrichtung(bloecke, vorschlagen(bloecke))
    return FakeConfigEntry(
        data={
            "host": "192.0.2.10", "port": 8080, "components": komponenten,
            "fub_names": namen, "fub_adressen": adressen, "fehlende_ausblenden": True, **angaben,
        }
    )


def melden(hass, block: str, **werte: str) -> None:
    """Was die Heizung zu diesem Block meldet: Zustand, Anforderung und Pumpe als Text, Temperatur und Leistung als Zahl."""
    kennungen = {"zustand": "0/0/12416", "angefordert": "0/11116/0", "pumpe": "0/11071/0"}
    hass.session.texte |= {f"{block}/{kennungen[art]}": text for art, text in werte.items() if art in kennungen}
    for art, kennung, einheit in (("temperatur", "0/0/14557", "°C"), ("leistung", "0/0/14556", "kW")):
        roh = str(int(float(werte.get(art, "0")) * 10))
        hass.session.werte[f"{block}/{kennung}"] = {
            "value": roh, "str_value": werte.get(art, "0"), "unit": einheit, "scale": "10"
        }
    for kennung in ("0/0/12006", "0/0/12077", "0/0/12151"):
        hass.session.werte[f"{block}/{kennung}"] = {"value": "0", "str_value": "xxx", "unit": ""}


async def test_beide_anforderungen_zeigen_ihren_eigenen_block(hass):
    menue = menu("Lüftung", "Schwimmbad")
    hass.session.menu = menue
    melden(hass, "/120/10311", zustand="Laden", angefordert="Ja", pumpe="Ein", temperatur="65", leistung="12.5")
    melden(hass, "/120/10312", zustand="Bereit", angefordert="Nein", pumpe="Aus")
    eingerichtet = eintrag(menue)
    coordinator, nach_schluessel = await einrichten(hass, eingerichtet)

    gezeigt = {key: e.native_value for key, e in nach_schluessel.items() if key.startswith("externe_")}
    assert gezeigt == {
        "externe_anforderung_zustand": "Laden", "externe_anforderung_angefordert": "Ja",
        "externe_anforderung_pumpe": "Ein", "externe_anforderung_temperatur": 65.0,
        "externe_anforderung_leistung": 12.5,
        "externe_anforderung2_zustand": "Bereit", "externe_anforderung2_angefordert": "Nein",
        "externe_anforderung2_pumpe": "Aus", "externe_anforderung2_temperatur": 0.0,
        "externe_anforderung2_leistung": 0.0,
    }
    assert coordinator.discovered_uris["externe_anforderung_temperatur"] == "/120/10311/0/0/14557", (
        "nicht der gleichnamige Punkt ohne Wert"
    )
    temperatur = nach_schluessel["externe_anforderung2_temperatur"]
    assert temperatur.entity_id == "sensor.eta_heizung_externe_anforderung_2_angeforderte_temperatur"
    assert temperatur.native_unit_of_measurement == "°C"
    assert nach_schluessel["externe_anforderung_leistung"].native_unit_of_measurement == "kW"

    teile = {t["id"]: t for t in anlage(hass, eingerichtet)["teile"] if t["art"] == "externe_anforderung"}
    assert [(t["nummer"], t["bezeichnung"], t["von"]) for t in teile.values()] == [
        (1, "Lüftung", "puffer"), (2, "Schwimmbad", "puffer")
    ]


async def test_sie_heissen_in_home_assistant_wie_am_display(hass, monkeypatch):
    """Und wer das Gerät umbenennt, sieht den neuen Namen auch in der Karte. Ohne eigenen Namen heißt sie allgemein."""
    menue = menu("Lüftung", "Externe Anforderung 2")
    hass.session.menu = menue
    eingerichtet = eintrag(menue)
    coordinator, _ = await einrichten(hass, eingerichtet)
    coordinator.geraet_id = "hauptgeraet"
    assert coordinator.geraet("externe_anforderung")["name"] == "Lüftung"
    assert coordinator.geraet("externe_anforderung2")["translation_key"] == "externe_anforderung_nummer"

    def namen() -> list[str | None]:
        return [t.get("bezeichnung") for t in anlage(hass, eingerichtet)["teile"] if t["art"] == "externe_anforderung"]

    assert namen() == ["Lüftung", None]
    umbenannt = {"externe_anforderung": "Lüftung Halle", "externe_anforderung2": "Schwimmbad"}
    monkeypatch.setattr(uebersicht, "_untergeraet", lambda _coordinator, teil: SimpleNamespace(name_by_user=umbenannt.get(teil)))
    assert namen() == ["Lüftung Halle", "Schwimmbad"]


KEINE = "Keine Klemme zugewiesen"


@pytest.mark.parametrize(
    ("meldet", "xxx", "bleibt"),
    [
        ({"angefordert": "Ja", "pumpe": "Ein"}, ("temperatur", "leistung"), {"zustand", "angefordert", "pumpe"}),
        ({"angefordert": KEINE, "pumpe": KEINE, "temperatur": "60"}, ("leistung",), {"zustand", "temperatur"}),
        ({"angefordert": KEINE, "pumpe": "Aus", "leistung": "8"}, ("temperatur",), {"zustand", "pumpe", "leistung"}),
        ({"angefordert": "xxx", "pumpe": "xxx"}, ("temperatur", "leistung"), {"zustand"}),
    ],
    ids=["Kontakt", "Temperatur ohne Pumpe", "Leistung", "nur der Zustand"],
)
async def test_jede_art_zeigt_nur_was_sie_nutzt(hass, meldet, xxx, bleibt):
    """Es gibt mehrere Arten. Was eine nicht nutzt, steht oft trotzdem im Menü."""
    menue = menu("Lüftung")
    hass.session.menu = menue
    melden(hass, "/120/10311", zustand="Bereit", **meldet)
    for art, kennung in (("temperatur", "0/0/14557"), ("leistung", "0/0/14556")):
        if art in xxx:
            hass.session.werte[f"/120/10311/{kennung}"] = {"value": "0", "str_value": "xxx", "unit": ""}
    _, nach_schluessel = await einrichten(hass, eintrag(menue))
    assert {k.removeprefix("externe_anforderung_") for k in nach_schluessel if k.startswith("externe_")} == bleibt


async def test_was_nicht_im_block_steht_gibt_es_nicht(hass):
    """Hier führt er nur seinen Zustand und die Ein/Aus-Taste."""
    anfang, ende = BLOCK.index('  <object uri="/120/10311/0/0/10990"'), BLOCK.index('  <object uri="/120/10311/0/0/19417"')
    menue = load_menu().replace("</menu>", f"{BLOCK[:anfang]}{BLOCK[ende:]}</menu>")
    for kennung in ("14559", "14556", "14557", "12151", "12006", "12077"):
        menue = menue.replace(f"/120/10311/0/0/{kennung}", "/120/10311/0/0/19999")
    hass.session.menu = menue
    eingerichtet = eintrag(menue)
    coordinator, nach_schluessel = await einrichten(hass, eingerichtet)
    assert [k for k in nach_schluessel if k.startswith("externe_")] == ["externe_anforderung_zustand"]
    assert "externe_anforderung_schalter" in coordinator.switch_defs


async def test_antwortet_die_heizung_gerade_nicht_bleibt_alles(hass):
    menue = menu("Lüftung")
    hass.session.menu = menue
    hass.session.fail_uris.update(f"/120/10311/{k}" for k in ("0/11116/0", "0/11071/0", "0/0/14557", "0/0/14556"))
    _, nach_schluessel = await einrichten(hass, eintrag(menue))
    assert len([k for k in nach_schluessel if k.startswith("externe_")]) == 5


async def test_der_schalter_bedient_die_ein_aus_taste_seines_blocks(hass):
    """Nur diese Taste ist beschreibbar, so vom Besitzer der Integration freigegeben."""
    menue = menu("Lüftung", "Schwimmbad")
    hass.session.menu = menue
    eingerichtet = eintrag(menue)
    await einrichten(hass, eingerichtet)
    schalter: list = []
    await switch_platform.async_setup_entry(hass, eingerichtet, schalter.extend)
    gefunden = {s.translation_key: s for s in schalter if s.translation_key.startswith("externe_")}
    assert {key: s.entity_id for key, s in gefunden.items()} == {
        "externe_anforderung_schalter": "switch.eta_heizung_externe_anforderung",
        "externe_anforderung2_schalter": "switch.eta_heizung_externe_anforderung_2",
    }
    zweiter = gefunden["externe_anforderung2_schalter"]
    zweiter.async_write_ha_state = lambda: None
    hass.session.gesetzte_werte.clear()
    await zweiter.async_turn_off()
    assert [uri for uri, _wert in hass.session.gesetzte_werte] == ["/120/10312/0/0/12080"]


async def test_nur_zum_lesen_gibt_es_keinen_schalter(hass):
    menue = menu("Lüftung")
    hass.session.menu = menue
    hass.session.nur_lesen = True
    eingerichtet = eintrag(menue)
    coordinator, nach_schluessel = await einrichten(hass, eingerichtet)
    assert "externe_anforderung_zustand" in nach_schluessel
    assert not [key for key in coordinator.switch_defs if key.startswith("externe_")]


async def test_ohne_externe_anforderung_kommt_nichts_dazu(hass):
    hass.session.menu = load_menu()
    coordinator, nach_schluessel = await einrichten(hass, eintrag(load_menu()))
    assert not [key for key in {*nach_schluessel, *coordinator.switch_defs} if key.startswith("externe_")]


@pytest.mark.parametrize(
    ("bloecke", "erwartet"),
    [
        (["Lüftung"], ["externe_anforderung"]),
        ([f"Gerät {n}" for n in range(1, 10)], ["externe_anforderung", *(f"externe_anforderung{n}" for n in range(2, 9))]),
    ],
    ids=["eine", "neun"],
)
def test_bis_zu_acht_werden_an_ihrer_nummer_erkannt(bloecke, erwartet):
    gelesen = bloecke_im_menue(xmltodict.parse(menu(*bloecke)))
    assert [teil for teil in vorschlagen(gelesen).values() if teil.startswith("externe_")] == erwartet


def test_sie_bekommen_ihre_waerme_wie_ein_heizkreis():
    """Ab Werk vom letzten Puffer. Wärme abgeben können sie nicht."""
    teile = ["kessel", "puffer", "puffer2", "hk1", "externe_anforderung"]
    assert vorgabe(teile)["externe_anforderung"] == "puffer2" == vorgabe(teile)["hk1"]
    assert moegliche_quellen(teile, "externe_anforderung") == ["kessel", "puffer", "puffer2"]
    assert "externe_anforderung" not in moegliche_quellen(teile, "hk1")
    assert "externe_anforderung" in felder(teile)
    assert felder(["kessel", "puffer", "externe_anforderung"]) == [], "mit einem Puffer gibt es nichts zu wählen"
