"""Welchen Kessel die Karte zeichnet: Pelletkessel, ePE, ePE-BW, HACK, eHACK, SH oder eSH.

Die Bauart steht nirgends im Menü. Die Nummer des Funktionsblocks verrät,
was für ein Kessel es ist. Ein ePE mit Brennwert-Wärmetauscher ist ein
ePE-BW. Von den Stückholzkesseln führen eSH und eSH TWIN
einen Block Diagnose, SH und SH TWIN nicht. Gezeigt wird dieser Block
nirgends, siehe weitere_werte.VERBORGEN. Von den Hackgutkesseln misst nur
der eHACK sein Glutbett in Prozent.
"""

from __future__ import annotations

import json
import re

import pytest

from eta_heating_ws.uebersicht import anlage
from eta_heating_ws.uri_discovery import WT_REINIGUNG

from .conftest import FIXTURES, load_menu
from .test_fehlende_werte import STUECKHOLZ, _eintraege, einrichtung
from .test_hackgut import BLOCK, HACKGUT, einrichten, menu_hackgut
from .test_twin import PELLETTEIL

GLUTBETT = f"{BLOCK}/0/0/19999"
"""Eine erfundene Adresse: Gesucht wird nach dem Namen, die echte Nummer ist nicht bekannt."""

DIAGNOSE = '<fub uri="/264/10911" name="Diagnose"><object uri="/264/10911/0/0/1" name="Bus"/></fub>'


def mit(menue: str, *bloecke: str) -> str:
    return menue.replace("</menu>", f"{''.join(bloecke)}</menu>")


def datei(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def andere_nummer(menue: str, alt: str, neu: str) -> str:
    assert f"/{alt}" in menue
    return menue.replace(f"/{alt}", f"/{neu}")


async def kessel_der_karte(hass, menue: str, komponenten=("kessel",), **angaben) -> dict:
    """Was die Karte über den Kessel erfährt, leer ohne Kessel. Vom Block Diagnose erfährt sie nie etwas."""
    hass.session.menu = menue
    eintrag = einrichtung(komponenten, **angaben)
    await einrichten(hass, eintrag)
    assert "Diagnose" not in json.dumps(anlage(hass, eintrag), ensure_ascii=False)
    return next((teil for teil in anlage(hass, eintrag)["teile"] if teil["id"] == "kessel"), {})


async def bauart(hass, menue: str, komponenten=("kessel",), **angaben) -> str:
    return (await kessel_der_karte(hass, menue, komponenten, **angaben)).get("bauart", "kein Kessel")


@pytest.mark.parametrize(
    ("menue", "erwartet"),
    [
        (load_menu(), "epe"),
        (mit(load_menu(), DIAGNOSE), "epe"),
        (datei("menu_epe.xml"), "epebw"),
        (datei("menu_alt.xml"), "pellets"),
        (menu_hackgut(), "hack"),
        (mit(menu_hackgut(), DIAGNOSE), "hack"),
        (STUECKHOLZ, "sh"),
        (mit(STUECKHOLZ, DIAGNOSE), "esh"),
    ],
    ids=["ePE", "ePE mit Diagnose", "ePE groß", "Regelung von 2017", "HACK", "HACK mit Diagnose", "SH", "eSH"],
)
async def test_die_bauart_folgt_aus_nummer_und_diagnose(hass, menue, erwartet):
    assert await bauart(hass, menue) == erwartet


async def test_eine_anlage_ohne_kessel_bekommt_keinen_gezeichnet(hass):
    assert await bauart(hass, datei("menu_zweitanlage.xml"), ("kessel", "puffer")) == "kein Kessel"


@pytest.mark.parametrize(("bloecke", "erwartet"), [((PELLETTEIL,), "sh"), ((PELLETTEIL, DIAGNOSE), "esh")])
async def test_mit_pelletteil_bleibt_es_ein_stueckholzkessel(hass, bloecke, erwartet):
    """Der Gesamtverbrauch steht im Block Twin, nicht im Kessel."""
    menue = mit(STUECKHOLZ, *bloecke)
    assert await bauart(hass, menue, ("kessel", "twin"), fub_names={"kessel": "Kessel", "twin": "Twin"}) == erwartet


async def test_bei_unbekannter_nummer_entscheidet_der_gesamtverbrauch(hass):
    """Ein Pelletkessel zählt ihn, ein Stückholzkessel misst seinen Verbrauch nicht."""
    assert await bauart(hass, andere_nummer(load_menu(), "10891", "19991")) == "pellets"
    assert await bauart(hass, andere_nummer(STUECKHOLZ, "10391", "19991")) == "sh"
    assert await bauart(hass, mit(andere_nummer(STUECKHOLZ, "10391", "19991"), DIAGNOSE)) == "esh"


async def test_ein_umbenannter_block_diagnose_zaehlt_auch(hass):
    """Seine Nummer bleibt beim Umbenennen."""
    umbenannt = DIAGNOSE.replace('name="Diagnose"', 'name="Service"')
    assert re.search(r"/10911\"", umbenannt)
    assert await bauart(hass, mit(STUECKHOLZ, umbenannt)) == "esh"


def menu_glutbett(name: str = "Glutbett") -> str:
    """Der Hackgutkessel mit einem Menüpunkt Glutbett auf der zweiten Ebene."""
    stelle = f'<object uri="{BLOCK}/0/0/10995" name="Entaschung">'
    assert stelle in HACKGUT
    return menu_hackgut(HACKGUT.replace(stelle, f'<object uri="{GLUTBETT}" name="{name}" />{stelle}'))


@pytest.mark.parametrize("name", ["Glutbett", "Glutbetthöhe", "glutbett"])
async def test_ein_hackgutkessel_mit_glutbett_in_prozent_ist_ein_ehack(hass, name):
    hass.session.werte[GLUTBETT] = {"value": "45", "str_value": "45", "unit": "%"}
    assert await bauart(hass, menu_glutbett(name)) == "ehack"


async def test_ein_glutbett_ohne_prozent_ist_nur_ein_schalteingang(hass):
    """So einen führt der Pelletteil eines SH TWIN. Am Hackgutkessel macht er noch keinen eHACK."""
    hass.session.texte[GLUTBETT] = "Ein"
    assert await bauart(hass, menu_glutbett()) == "hack"


async def test_ohne_antwort_zum_glutbett_entscheidet_der_menuebaum(hass):
    hass.session.fail_uris.add(GLUTBETT)
    assert await bauart(hass, menu_glutbett()) == "ehack"


async def test_glutbett_am_pelletkessel_aendert_nichts(hass):
    """Gefragt wird danach nur am Hackgutkessel, sonst kostet es keine Abfrage."""
    menue = load_menu().replace('name="Restsauerstoff"', 'name="Glutbett"', 1)
    assert await bauart(hass, menue) == "epe"


async def test_mit_brennwert_waermetauscher_ist_ein_epe_ein_epe_bw(hass):
    """Er hat eine weiße Front. Es zählt, dass die Heizung den Block führt, nicht ob er eingerichtet ist."""
    brennwert = datei("fub_brennwert.xml")
    assert await bauart(hass, mit(load_menu(), brennwert)) == "epebw"
    assert await bauart(hass, mit(load_menu(), brennwert), ("kessel", "brennwert")) == "epebw"
    assert await bauart(hass, load_menu(), ("kessel", "brennwert")) == "epe"
    assert await bauart(hass, mit(datei("menu_alt.xml"), brennwert)) == "pellets", "ein PC behält sein Bild"


REINIGUNG = '<object uri="/48/10391/0/11043/0" name="Wärmetauscher Reinigung" />'


def mit_ausgaengen(*reinigung: str) -> str:
    """Der SH einer neueren Regelung: Er zeigt seine Ausgänge, mit oder ohne die automatische Reinigung."""
    stelle = '<object uri="/48/10391/0/0/12182" name="Sonstiges">'
    ausgaenge = (
        '<object uri="/48/10391/0/0/10991" name="Ausgänge">'
        f'<object uri="/48/10391/0/11123/0" name="Kesselpumpe" />{"".join(reinigung)}</object>'
    )
    assert stelle in STUECKHOLZ
    return STUECKHOLZ.replace(stelle, ausgaenge + stelle)


@pytest.mark.parametrize("zeichen", WT_REINIGUNG)
async def test_nur_ein_sh_ohne_automatische_reinigung_hat_den_hebel(hass, zeichen):
    """Sonst bewegt die Heizung die Wirbulatoren selbst. Beim eSH ist das immer so.

    Zeigt die Anlage die Ausgänge des Kessels nicht, ist es offen. Dann
    bleibt der Hebel weg.
    """
    automatisch = mit_ausgaengen(f'<object uri="/48/10391/{zeichen}" name="Reinigung" />')
    assert (await kessel_der_karte(hass, mit_ausgaengen()))["hebel"] is True
    assert "hebel" not in await kessel_der_karte(hass, automatisch)
    assert "hebel" not in await kessel_der_karte(hass, mit(mit_ausgaengen(), DIAGNOSE))
    assert "hebel" not in await kessel_der_karte(hass, STUECKHOLZ)
    assert "hebel" not in await kessel_der_karte(hass, load_menu())


@pytest.mark.parametrize(
    ("menue", "knopf"),
    [
        (mit_ausgaengen(), False),
        (mit_ausgaengen(REINIGUNG), True),
        (mit(mit_ausgaengen(), DIAGNOSE), True),
        (STUECKHOLZ, True),
    ],
    ids=["ohne Reinigung", "mit Reinigung", "eSH", "zeigt keine Ausgänge"],
)
async def test_ohne_automatische_reinigung_gibt_es_nichts_zu_entaschen(hass, menue, knopf):
    """Am Display fehlt die Taste dann. Zeigt die Anlage ihre Ausgänge nicht, bleibt der Knopf wie bisher."""
    hass.session.menu = menue
    eintrag = einrichtung(("kessel",))
    _eintraege(hass, eintrag, "kessel_entaschen", "kessel_temperatur")
    coordinator, _ = await einrichten(hass, eintrag)

    assert (coordinator.entaschen_def is not None) is knopf
    assert ("sensor.eta_kessel_entaschen" in hass.entity_registry.eintraege) is knopf
    assert "sensor.eta_kessel_temperatur" in hass.entity_registry.eintraege, "nur der Knopf verschwindet"


@pytest.mark.parametrize("teile", [("kessel", "twin"), ("kessel",)], ids=["eingerichtet", "nicht eingerichtet"])
async def test_am_sh_twin_reinigt_der_pelletteil_den_waermetauscher(hass, teile):
    """Die Reinigung steht dann in seinem Block. Der Hebel fehlt, der Knopf zum Entaschen bleibt."""
    hass.session.menu = mit(mit_ausgaengen(), PELLETTEIL)
    eintrag = einrichtung(teile, fub_names={"kessel": "Kessel", "twin": "Twin"})
    coordinator, _ = await einrichten(hass, eintrag)
    kessel = next(teil for teil in anlage(hass, eintrag)["teile"] if teil["id"] == "kessel")
    assert kessel.get("pelletbrenner", False) is ("twin" in teile)
    assert "hebel" not in kessel
    assert coordinator.entaschen_def is not None
