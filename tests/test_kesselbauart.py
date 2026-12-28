"""Welchen Kessel die Karte zeichnet: PU, PC, ePE, ePE-BW, HACK, eHACK, SH oder eSH.

Die Bauart steht nirgends im Menü. Die Nummer des Funktionsblocks verrät,
was für ein Kessel es ist. PU und PC haben dieselbe, sie unterscheidet die
Leistung; bis 2016 waren beide grau, das sagt die Designvariante. Ein ePE
mit Brennwert-Wärmetauscher ist ein ePE-BW. Von den Stückholzkesseln
führen eSH und eSH TWIN einen Block Diagnose, SH und SH TWIN nicht.
Gezeigt wird dieser Block nirgends, siehe weitere_werte.VERBORGEN. Von den
Hackgutkesseln misst nur der eHACK sein Glutbett in Prozent.
"""

from __future__ import annotations

import json
import re

import pytest
import xmltodict

from eta_heating_ws import coordinator as coordinator_modul
from eta_heating_ws.bloecke import bloecke_im_menue
from eta_heating_ws.const import GEAENDERT, KESSEL_BILDER
from eta_heating_ws.uebersicht import anlage
from eta_heating_ws.uri_discovery import WT_REINIGUNG

from .conftest import FIXTURES, load_menu
from .test_fehlende_werte import STUECKHOLZ, _eintraege, einrichtung
from .test_hackgut import BLOCK, HACKGUT, einrichten, menu_hackgut
from .test_twin import PELLETTEIL

GLUTBETT = f"{BLOCK}/0/0/12939"
"""Die Höhe des Glutbetts in Prozent, wie an zwei gemeldeten Hackgutanlagen."""

PELLETS = "/40/10021"
"""Der Block Kessel von PU und PC, hier aus einer Regelung von 2017."""

LEISTUNG = f"{PELLETS}/12488/0/1053"
DESIGN = f"{PELLETS}/0/0/13603"
TAGESBEHAELTER = f"{PELLETS}/0/0/12011"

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
        (datei("menu_alt.xml"), "pu"),
        (menu_hackgut(), "hack"),
        (mit(menu_hackgut(), DIAGNOSE), "hack"),
        (STUECKHOLZ, "sh"),
        (mit(STUECKHOLZ, DIAGNOSE), "esh"),
    ],
    ids=["ePE", "ePE mit Diagnose", "ePE groß", "Regelung von 2017", "HACK", "HACK mit Diagnose", "SH", "eSH"],
)
async def test_die_bauart_folgt_aus_nummer_und_diagnose(hass, menue, erwartet):
    assert await bauart(hass, menue) == erwartet


@pytest.mark.parametrize(
    ("nummer", "erwartet"),
    [("10261", "pc"), ("10511", "pc"), ("10301", "hack"), ("10341", "hack")],
    ids=["PE-K", "großer PC", "Hackgut vor dem eHACK", "Hackgut mit Vorschubrost"],
)
async def test_kessel_ohne_bekannten_menuebaum_folgen_ihrer_nummer(hass, nummer, erwartet):
    """Von ihnen liegt noch kein Menübaum vor. Welches Teil sie sind, sagt ihre Nummer auch dann, wenn sie umbenannt sind."""
    menue = andere_nummer(load_menu(), "10891", nummer)
    [kessel] = [b for b in bloecke_im_menue(xmltodict.parse(menue)) if b.uri.endswith(nummer)]
    assert kessel.art == "kessel"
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
    assert await bauart(hass, andere_nummer(load_menu(), "10891", "19991")) == "pu"
    assert await bauart(hass, andere_nummer(STUECKHOLZ, "10391", "19991")) == "sh"
    assert await bauart(hass, mit(andere_nummer(STUECKHOLZ, "10391", "19991"), DIAGNOSE)) == "esh"


async def test_ein_umbenannter_block_diagnose_zaehlt_auch(hass):
    """Seine Nummer bleibt beim Umbenennen."""
    umbenannt = DIAGNOSE.replace('name="Diagnose"', 'name="Service"')
    assert re.search(r"/10911\"", umbenannt)
    assert await bauart(hass, mit(STUECKHOLZ, umbenannt)) == "esh"


def menu_glutbett(uri: str) -> str:
    """Der Hackgutkessel mit einem Menüpunkt "Glutbett" auf der zweiten Ebene."""
    stelle = f'<object uri="{BLOCK}/0/0/10995" name="Entaschung">'
    assert stelle in HACKGUT
    return menu_hackgut(HACKGUT.replace(stelle, f'<object uri="{uri}" name="Glutbett" />{stelle}'))


async def test_ein_hackgutkessel_mit_glutbett_in_prozent_ist_ein_ehack(hass):
    assert await bauart(hass, menu_glutbett(GLUTBETT)) == "ehack"


async def test_der_schalteingang_glutbett_macht_noch_keinen_ehack(hass):
    """So einen führen auch Pelletkessel und der Pelletteil eines SH TWIN."""
    assert await bauart(hass, menu_glutbett(f"{BLOCK}/0/11036/0")) == "hack"


def menu_pellets(leistung: bool = True, design: bool = True) -> str:
    """PU oder PC einer neueren Regelung: mit Spreizung am Rücklauf und Designvariante."""
    menue = datei("menu_alt.xml")
    ruecklauf = f'<object name="Rücklaufmischer" uri="{PELLETS}/0/0/12999" />'
    sonstiges = f'<object name="Sonstiges" uri="{PELLETS}/0/0/12182">'
    assert menue.count(ruecklauf) == 1 and menue.count(sonstiges) == 1
    if leistung:
        spreizung = f'<object name="Spreizung" uri="{PELLETS}/12488/0/0"><object name="Lin x2" uri="{LEISTUNG}" /></object>'
        menue = menue.replace(ruecklauf, ruecklauf.replace(" />", f">{spreizung}</object>"))
    if design:
        menue = menue.replace(sonstiges, f'{sonstiges}<object name="Designvariante" uri="{DESIGN}" />')
    return menue


@pytest.mark.parametrize(("kw", "erwartet"), [(7, "pu"), (11, "pu"), (15, "pu"), (20, "pc"), (25, "pc"), (32, "pc"), (50, "pc")])
@pytest.mark.parametrize(
    ("design", "zusatz"),
    [("seit Anfang", "grau"), ("ab 2016", ""), ("ab 2020", ""), ("ab 2022", ""), ("since the beginning", "grau"), ("from 2016", "")],
)
async def test_pu_und_pc_unterscheidet_die_leistung_und_die_farbe_die_designvariante(hass, kw, erwartet, design, zusatz):
    """Den PU gibt es bis 15 kW, den PC ab 20 kW. Nennt die Designvariante ein Jahr, ist es das neuere Aussehen."""
    hass.session.werte[LEISTUNG] = {"value": str(kw * 10), "str_value": f"{kw},0", "unit": "kW", "scale": "10"}
    hass.session.texte[DESIGN] = design
    assert await bauart(hass, menu_pellets()) == erwartet + zusatz


@pytest.mark.parametrize("text", ["xxx", "---", "", "-"])
async def test_ohne_brauchbare_angaben_bleibt_es_beim_heutigen_pu(hass, text):
    """Dann wählt der Besitzer das Bild am Gerät."""
    hass.session.werte[LEISTUNG] = {"value": "320", "str_value": text, "unit": "", "scale": "10"}
    hass.session.texte[DESIGN] = text
    assert await bauart(hass, menu_pellets()) == "pu"


async def test_antwortet_die_heizung_nicht_bleibt_es_beim_pu(hass):
    hass.session.fail_uris.update({LEISTUNG, DESIGN})
    assert await bauart(hass, menu_pellets()) == "pu"


ANGEFORDERT = f'<object name="Angeforderte Leistung" uri="{PELLETS}/0/0/12077" />'


async def test_eine_nicht_mehr_aktualisierbare_regelung_gehoert_zu_einem_grauen_kessel(hass):
    """Ihr fehlen am Kessel die Ausgänge und die angeforderte Leistung. Die Anlage von 2017 führt diese, sie bleibt gelb."""
    menue = datei("menu_alt.xml")
    assert menue.count(ANGEFORDERT) == 1
    assert await bauart(hass, menue) == "pu"
    assert await bauart(hass, menue.replace(ANGEFORDERT, "")) == "pugrau"


@pytest.mark.parametrize(("text", "erwartet"), [("ab 2016", "pu"), ("seit Anfang", "pugrau"), ("---", "pugrau")])
async def test_die_designvariante_geht_dem_alter_der_regelung_vor(hass, text, erwartet):
    hass.session.texte[DESIGN] = text
    assert await bauart(hass, menu_pellets(leistung=False).replace(ANGEFORDERT, "")) == erwartet


async def test_mit_ausgaengen_ist_die_regelung_nicht_alt(hass):
    menue = datei("menu_alt.xml").replace(ANGEFORDERT, f'<object name="Outputs" uri="{PELLETS}/0/0/10991" />')
    assert await bauart(hass, menue) == "pu"


async def test_fehlt_einer_der_menuepunkte_zaehlt_der_andere(hass):
    hass.session.werte[LEISTUNG] = {"value": "250", "str_value": "25,0", "unit": "kW", "scale": "10"}
    hass.session.texte[DESIGN] = "seit Anfang"
    assert await bauart(hass, menu_pellets(design=False)) == "pc"
    assert await bauart(hass, menu_pellets(leistung=False)) == "pugrau"


def behaelter(hass, kilogramm: float) -> None:
    hass.session.werte[TAGESBEHAELTER] = {
        "value": str(round(kilogramm * 10)), "str_value": str(kilogramm), "unit": "kg", "scale": "10"
    }


async def test_ohne_leistung_verraet_der_volle_tagesbehaelter_den_pc(hass, monkeypatch):
    """Der des PU fasst 30 kg, der des PC 60 kg. Einmal erkannt, bleibt es ein PC, auch wenn der Behälter leer wird."""
    hass.session.menu = menu_pellets(leistung=False)
    hass.session.texte[DESIGN] = "ab 2016"
    gemeldet = []
    monkeypatch.setattr(coordinator_modul, "async_dispatcher_send", lambda _hass, signal: gemeldet.append(signal))
    behaelter(hass, 12)
    eintrag = einrichtung(("kessel",))
    coordinator, _ = await einrichten(hass, eintrag)
    assert coordinator.kesselbauart == "pu", "ein fast leerer Behälter beweist noch nichts"
    assert gemeldet == [] and "pc_erkannt" not in eintrag.options

    behaelter(hass, 30)
    await coordinator.async_refresh()
    assert coordinator.kesselbauart == "pu", "so voll wird auch der des PU"

    behaelter(hass, 53.8)
    await coordinator.async_refresh()
    assert coordinator.kesselbauart == "pc"
    assert eintrag.options["pc_erkannt"] is True
    assert gemeldet == [GEAENDERT], "die offene Karte zeichnet ihn sofort"

    behaelter(hass, 12)
    await coordinator.async_refresh()
    assert coordinator.kesselbauart == "pc"
    nach_dem_neustart, _ = await einrichten(hass, eintrag)
    assert nach_dem_neustart.kesselbauart == "pc"
    assert gemeldet == [GEAENDERT]


async def test_nennt_die_heizung_ihre_leistung_zaehlt_nur_sie(hass):
    """Und an einem ePE oder Stückholzkessel sagt der Tagesbehälter ohnehin nichts."""
    hass.session.werte[LEISTUNG] = {"value": "150", "str_value": "15,0", "unit": "kW", "scale": "10"}
    behaelter(hass, 58)
    assert await bauart(hass, menu_pellets()) == "pu"
    hass.session.werte["/264/10891/0/0/12011"] = hass.session.werte[TAGESBEHAELTER]
    assert await bauart(hass, load_menu()) == "epe"


async def test_nur_pu_und_pc_werden_danach_gefragt(hass, monkeypatch):
    """An den anderen Kesseln steht das Bild schon fest, die Frage kostete nur Zeit."""
    menue = STUECKHOLZ.replace(
        '<object uri="/48/10391/0/0/12182" name="Sonstiges">',
        '<object uri="/48/10391/0/0/12182" name="Sonstiges"><object uri="/48/10391/0/0/13603" name="Designvariante" />',
    )
    assert "13603" in menue
    gefragt, lesen = [], hass.session.get
    monkeypatch.setattr(hass.session, "get", lambda url, timeout=None: gefragt.append(url) or lesen(url, timeout))
    assert await bauart(hass, menue) == "sh"
    assert gefragt and not [url for url in gefragt if url.endswith("/13603")]
    assert await bauart(hass, menu_pellets()) == "pu"
    assert [url for url in gefragt if url.endswith("/13603")]


def test_jede_erkannte_bauart_steht_am_geraet_zur_wahl():
    assert KESSEL_BILDER == ["automatisch", "pu", "pugrau", "pc", "pcgrau", "epe", "epebw", "sh", "esh", "hack", "ehack"]


async def test_mit_brennwert_waermetauscher_ist_ein_epe_ein_epe_bw(hass):
    """Er hat eine weiße Front. Es zählt, dass die Heizung den Block führt, nicht ob er eingerichtet ist."""
    brennwert = datei("fub_brennwert.xml")
    assert await bauart(hass, mit(load_menu(), brennwert)) == "epebw"
    assert await bauart(hass, mit(load_menu(), brennwert), ("kessel", "brennwert")) == "epebw"
    assert await bauart(hass, load_menu(), ("kessel", "brennwert")) == "epe"
    assert await bauart(hass, mit(datei("menu_alt.xml"), brennwert)) == "pu", "einen Brennwert-Wärmetauscher gibt es auch am PC"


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
