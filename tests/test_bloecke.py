"""Welcher Funktionsblock welches Teil ist - erkannt an Nummer und Name, ohne den Nutzer zu fragen.

Die Menübäume stammen von gemeldeten Anlagen und Testaufbauten. Eigene
Namen am Display sind darin so häufig wie die ab Werk.
"""

from __future__ import annotations

import pytest
import xmltodict

from eta_heating_ws.bloecke import (
    ALLE_TEILE,
    KEINS,
    NUMMERN,
    TEILE_JE_ART,
    async_nicht_verwendete,
    async_ohne_messwerte,
    bloecke_im_menue,
    einrichtung,
    mehrfach_vergeben,
    moegliche_teile,
    vorschlagen,
    wiederfinden,
    zugeordnete,
)
from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.const import COMPONENTS

from .conftest import FIXTURES


def menue(*bloecke: tuple[str, str]) -> dict:
    """Ein Menübaum aus bloßen Funktionsblöcken: Nummer oder ganze Adresse und Name."""
    return {
        "eta": {
            "menu": {
                "fub": [
                    {"@uri": nr if nr.startswith("/") else f"/120/{nr}", "@name": name} for nr, name in bloecke
                ]
            }
        }
    }


def erkannt(*bloecke: tuple[str, str]) -> dict[str, str]:
    """Je Name eines Blocks das vorgeschlagene Teil."""
    gelesen = bloecke_im_menue(menue(*bloecke))
    teile = vorschlagen(gelesen)
    return {block.name: teile.get(block.uri, KEINS) for block in gelesen}


def test_jedes_teil_mit_eigenem_block_laesst_sich_zuordnen():
    assert set(ALLE_TEILE) == {"sys", *(k for k, v in COMPONENTS.items() if v["roles"])}
    assert len(set(ALLE_TEILE)) == len(ALLE_TEILE)
    assert {art for art, _ in NUMMERN.values()} <= set(TEILE_JE_ART)


@pytest.mark.parametrize(
    ("datei", "erwartet"),
    [
        (
            "menu_alt.xml",
            {
                "Kessel": "kessel",
                "Sys": "sys",
                "Puffer": "puffer",
                "Boiler 2": "fwm",
                "Boiler 1": "fwm2",
                "HK Wohnung 2": "hk1",
                "HK Wohnung 1": "hk2",
                "Fbh": "hk3",
                "Solar": "solar",
                "F.Wärme": "fremdwaerme",
                "Lager": "lager",
            },
        ),
        (
            "menu_epe.xml",
            {
                "Kessel": "kessel",
                "Sys": "sys",
                "FWM": "fwm",
                "PufferFlex": "puffer",
                "HK": "hk1",
                "Lager": "lager",
                "Solar": "solar",
                "Part.-Absch.": "partikelabscheider",
                "Brennwert-WT": "brennwert",
            },
        ),
        (
            "menu_mehrfach.xml",
            {
                "PufferFlex": "puffer",
                "PufferFlex 2": "puffer2",
                "Puffer": "puffer3",
                "Puffer 2": "puffer4",
                "WW": "fwm",
                "WW 2": "fwm2",
            },
        ),
        ("menu_stueckholz.xml", {"Kessel": "kessel", "Sys": "sys", "Puffer": "puffer"}),
        (
            "menu_zweitanlage.xml",
            {
                "PufferFlex": "puffer",
                "PufferFlex 2": "puffer2",
                "Puffer": "puffer3",
                "WW": "fwm",
                "HK 1": "hk1",
                "HK 2": "hk2",
                "Brenner": "brenner",
                "Fernl": "fernleitung",
            },
        ),
    ],
)
def test_echte_anlagen_werden_vollstaendig_erkannt(datei, erwartet):
    """Auch die Anlage, an der "HK Wohnung 2" der erste Heizkreis ist: Die Nummer zählt, nicht der Name."""
    bloecke = bloecke_im_menue(
        xmltodict.parse((FIXTURES / datei).read_text(encoding="utf-8"))
    )
    teile = vorschlagen(bloecke)

    assert {block.name: teile.get(block.uri) for block in bloecke} == erwartet


def test_ein_umbenannter_block_wird_an_seiner_nummer_erkannt():
    assert erkannt(
        ("10101", "HK Bernd"), ("10102", "Fußboden"), ("10201", "Silo"), ("10291", "Kachelofen")
    ) == {"HK Bernd": "hk1", "Fußboden": "hk2", "Silo": "lager", "Kachelofen": "fremdwaerme"}


def test_der_sh_twin_wird_mit_eigenen_namen_vollstaendig_erkannt():
    """Die Nummern stammen von einer gemeldeten Anlage: Lager und Pelletteil haben dort andere als am Pelletkessel."""
    assert erkannt(
        ("10211", "Silo"), ("10391", "Kessel"), ("10401", "Pellets"), ("10101", "HK"),
        ("10221", "Solar"), ("10241", "Technik"), ("10601", "Puffer"),
    ) == {
        "Silo": "lager", "Kessel": "kessel", "Pellets": "twin", "HK": "hk1",
        "Solar": "solar", "Technik": "sys", "Puffer": "puffer",
    }


def test_eine_unbekannte_nummer_entscheidet_der_name():
    assert erkannt(("10990", "Twin"), ("20001", "WW 2"), ("20002", "STM")) == {
        "Twin": "twin",
        "WW 2": "fwm",
        "STM": KEINS,
    }


def test_mehrere_fernleitungen_bekommen_der_reihe_nach_ihre_plaetze():
    """Die Nummern stammen von einer gemeldeten Anlage, auch mit eigenen Namen."""
    assert erkannt(("10332", "Haus Nord"), ("10331", "Werkstatt")) == {
        "Werkstatt": "fernleitung", "Haus Nord": "fernleitung2",
    }
    assert erkannt(("10332", "Haus Nord")) == {"Haus Nord": "fernleitung"}, "eine allein ist die erste"
    acht = [(f"1033{n}", f"Leitung {n}") for n in range(1, 9)]
    assert list(erkannt(*acht).values()) == ["fernleitung", *(f"fernleitung{n}" for n in range(2, 9))]


def test_heizkreise_behalten_ihre_nummer():
    """Sonst hieße der dritte Heizkreis am Display in Home Assistant "Heizkreis 2"."""
    assert erkannt(("10101", "HK"), ("10103", "HK3")) == {"HK": "hk1", "HK3": "hk3"}
    assert erkannt(("10102", "Oben"), ("10101", "Unten")) == {"Oben": "hk2", "Unten": "hk1"}


def test_an_zwei_reglern_bekommt_der_doppelte_heizkreis_den_naechsten_freien_platz():
    """So an einer gemeldeten Anlage mit fünf Heizkreisen: Die Nummer 1 gibt es an beiden Reglern.

    Der erste behält sie. Alle anderen bleiben, wo sie mit vier Heizkreisen waren.
    """
    fuenf = [("/120/10101", "HK"), *((f"/121/1010{n}", f"Kreis {n}") for n in range(1, 5))]
    assert erkannt(*fuenf) == {
        "HK": "hk1", "Kreis 2": "hk2", "Kreis 3": "hk3", "Kreis 4": "hk4", "Kreis 1": "hk5",
    }
    acht = [(f"/{regler}/1010{n}", f"{regler} {n}") for regler in (120, 121) for n in range(1, 5)]
    assert erkannt(*acht) == {
        **{f"120 {n}": f"hk{n}" for n in range(1, 5)}, **{f"121 {n}": f"hk{n + 4}" for n in range(1, 5)},
    }
    assert list(erkannt(*acht, ("/122/10101", "noch einer")).values()).count(KEINS) == 1, "für den neunten ist kein Platz"


def test_ein_block_ohne_freien_platz_bleibt_uebrig():
    assert erkannt(("10221", "Solar"), ("10222", "Solar 2")) == {"Solar": "solar", "Solar 2": KEINS}


def test_der_block_diagnose_steht_nicht_zur_wahl():
    assert erkannt(("10911", "Service"), ("10912", "Diagnose"), ("10021", "Kessel")) == {
        "Kessel": "kessel"
    }


def test_ohne_menuebaum_gibt_es_keine_bloecke():
    for leer in (None, {}, {"eta": None}, {"eta": {"menu": None}}, menue()):
        assert bloecke_im_menue(leer) == []


def wahl(name: str, *bloecke: tuple[str, str], vergeben=()) -> list[str]:
    gelesen = bloecke_im_menue(menue(*bloecke))
    [block] = [b for b in gelesen if b.name == name]
    return moegliche_teile(block, gelesen, {*vorschlagen(gelesen).values(), *vergeben})


def test_zur_wahl_steht_so_wenig_wie_moeglich():
    zwei = (("10101", "HK Bernd"), ("10102", "HK Anna"), ("10021", "Kessel"), ("10241", "Sys"))

    assert wahl("HK Bernd", *zwei) == ["hk1", "hk2", KEINS]
    assert wahl("Kessel", *zwei) == ["kessel"], "ein Kessel gehört zu jeder Anlage"
    assert wahl("Sys", *zwei) == ["sys"]
    assert wahl("HK Bernd", *zwei, vergeben=["hk4"]) == ["hk1", "hk2", "hk3", "hk4", KEINS]
    assert wahl("HK Bernd", *zwei, vergeben=["hk6"])[-2:] == ["hk6", KEINS]


def test_ein_unbekannter_block_kann_alles_sein():
    bloecke = (("10101", "HK"), ("10021", "Kessel"), ("20002", "Modul"))

    moeglich = wahl("Modul", *bloecke)
    assert moeglich[0] == KEINS
    assert {"kessel", "puffer", "fwm", "hk1", "hk2", "solar", "sys"} <= set(moeglich)
    assert "hk3" not in moeglich and "puffer2" not in moeglich
    assert wahl("HK", *bloecke) == ["hk1", "hk2", KEINS], "der unbekannte könnte der erste sein"


def test_ein_teil_gibt_es_nur_einmal():
    assert mehrfach_vergeben({"/a": "hk1", "/b": "hk1", "/c": "hk2"}) == ["/a", "/b"]
    assert mehrfach_vergeben({"/a": KEINS, "/b": KEINS, "/c": "hk2"}) == []


def test_gespeichert_werden_komponenten_namen_und_adressen():
    bloecke = bloecke_im_menue(menue(("10021", "Ofen unten"), ("10102", "HK Bernd"), ("10201", "Silo")))
    komponenten, namen, adressen = einrichtung(
        bloecke, {"/120/10021": "kessel", "/120/10102": "hk1", "/120/10201": KEINS}, ["fremderzeuger"]
    )

    assert komponenten == ["kessel", "hk1", "fremderzeuger"]
    assert namen == {"kessel": "Ofen unten", "sys": "Sys", "hk": "HK Bernd"}
    assert adressen == {"kessel": "/120/10021", "hk": "/120/10102"}


def test_ein_teil_ohne_block_behaelt_was_gespeichert_ist():
    komponenten, namen, adressen = einrichtung(
        bloecke_im_menue(menue(("10021", "Kessel"))),
        {"/120/10021": "kessel"},
        ["solar"],
        {"solar": "Dach", "hk": "Weg"},
        {"solar": "/120/10221"},
    )
    assert komponenten == ["kessel", "solar"]
    assert namen["solar"] == "Dach" and "hk" not in namen
    assert adressen == {"kessel": "/120/10021", "solar": "/120/10221"}


def test_die_gespeicherte_adresse_geht_dem_namen_vor():
    """Der Block wurde umbenannt, und ein anderer trägt jetzt seinen alten Namen."""
    gelesen = menue(("10101", "Oben"), ("10102", "HK Bernd"))

    assert zugeordnete(gelesen, ["kessel", "hk1"], {"hk": "HK Bernd"}, None) == {"/120/10102": "hk1"}
    assert zugeordnete(gelesen, ["kessel", "hk1"], {"hk": "HK Bernd"}, {"hk": "/120/10101"}) == {
        "/120/10101": "hk1"
    }
    assert zugeordnete(gelesen, ["kessel", "hk1"], {"hk": "HK Bernd"}, {"hk": "/120/99999"}) == {
        "/120/10102": "hk1"
    }, "eine Adresse, die es nicht gibt, zählt nicht"


def test_ein_umbenannter_block_wird_wiedergefunden():
    bloecke = bloecke_im_menue(menue(("10101", "HK"), ("10102", "HK Bernd"), ("10201", "Silo")))

    assert wiederfinden(bloecke, {"/120/10101": "hk1"}, ["hk2", "lager"]) == {
        "/120/10102": "hk2",
        "/120/10201": "lager",
    }
    assert wiederfinden(bloecke, {"/120/10101": "hk1"}, ["hk3", "solar"]) == {}


def test_ist_offen_welcher_block_es_ist_entscheidet_der_nutzer():
    bloecke = bloecke_im_menue(menue(("10601", "Keller"), ("10602", "Scheune")))
    assert wiederfinden(bloecke, {}, ["puffer2"]) == {}
    assert wiederfinden(bloecke, {}, ["puffer", "puffer2"]) == {
        "/120/10601": "puffer",
        "/120/10602": "puffer2",
    }


MEHRFACH = (FIXTURES / "menu_mehrfach.xml").read_text(encoding="utf-8")


async def ohne_messwerte(hass, menu=MEHRFACH) -> set[str]:
    hass.session.menu = menu
    gelesen = xmltodict.parse(menu)
    bloecke = bloecke_im_menue(gelesen)
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    leer = await async_ohne_messwerte(client, gelesen, bloecke)
    return {block.name for block in bloecke if block.uri in leer}


def fuehler_melden(hass, text: str, *anfaenge: str) -> None:
    """Jede Adresse dieser Blöcke meldet diesen Text."""
    import re

    for uri in re.findall(r'uri="([^"]+)"', MEHRFACH):
        if uri.startswith(anfaenge):
            hass.session.texte[uri] = text


@pytest.mark.parametrize("text", ["---", "xxx"])
async def test_ein_block_ohne_messenden_fuehler_gilt_als_nicht_vorhanden(hass, text):
    """Das Menü führt "WW 2" und "Puffer" auch dann, wenn dort nichts angeschlossen ist."""
    fuehler_melden(hass, text, "/120/10112/", "/120/10251/", "/120/10252/")

    assert await ohne_messwerte(hass) == {"WW 2", "Puffer", "Puffer 2"}


async def test_ein_einziger_messender_fuehler_genuegt(hass):
    fuehler_melden(hass, "---", "/120/10112/")
    del hass.session.texte["/120/10112/0/11129/0"]

    assert await ohne_messwerte(hass) == set()


async def test_misst_die_ganze_anlage_nichts_gelten_alle_als_vorhanden(hass):
    """Dann liegt es nicht am einzelnen Block."""
    fuehler_melden(hass, "---", "/120/")

    assert await ohne_messwerte(hass) == set()


async def test_ein_nicht_lesbarer_fuehler_macht_keinen_block_zum_leeren(hass):
    fuehler_melden(hass, "---", "/120/10112/")
    hass.session.fail_uris = {"/120/10112/0/11129/0"}

    assert await ohne_messwerte(hass) == set()


HEIZKREISE = """<eta version="1.0"><menu uri="/user/menu">
<fub uri="/120/10101" name="HK"><object uri="/120/10101/0/0/10990" name="Eingänge">
  <object uri="/120/10101/0/11060/0" name="Vorlauf"/></object></fub>
<fub uri="/121/10101" name="Werkstatt"><object uri="/121/10101/0/0/10991" name="Ausgänge">
  <object uri="/121/10101/0/11113/0" name="Heizkreispumpe"/></object>
  <object uri="/121/10101/0/0/12111" name="Heizkreis"><object uri="/121/10101/0/0/12241" name="Vorlauf"/></object></fub>
<fub uri="/121/10102" name="HK2"><object uri="/121/10102/0/0/10990" name="Eingänge">
  <object uri="/121/10102/0/11060/0" name="Vorlauf"/></object>
  <object uri="/121/10102/0/0/12111" name="Heizkreis"><object uri="/121/10102/0/0/12241" name="Vorlauf"/></object></fub>
</menu></eta>"""


async def test_ein_ausgeschalteter_heizkreis_ohne_eigenen_fuehler_bleibt(hass):
    """Er hat nur eine Pumpe. Der angezeigte Vorlauf ist kein Fühler und steht auf "---", solange er aus ist."""
    hass.session.texte |= {"/121/10101/0/0/12241": "---", "/121/10102/0/11060/0": "---", "/121/10102/0/0/12241": "---"}
    assert await ohne_messwerte(hass, HEIZKREISE) == {"HK2"}, "HK2 hat einen Fühler, und der misst nichts"


async def nicht_verwendete(hass, komponenten, namen) -> list[dict]:
    hass.session.menu = MEHRFACH
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    return await async_nicht_verwendete(client, xmltodict.parse(MEHRFACH), komponenten, namen, None)


async def test_nicht_verwendete_bloecke_nennen_was_ihre_fuehler_melden(hass):
    """Der Text der Heizung bleibt stehen: Gerade "---" und "xxx" zeigen, dass es das Teil nicht gibt."""
    fuehler_melden(hass, "---", "/120/10112/")
    fuehler_melden(hass, "xxx", "/120/10251/")
    hass.session.fail_uris = {"/120/10252/"}
    bloecke = {b.name: b for b in bloecke_im_menue(xmltodict.parse(MEHRFACH))}
    teile = vorschlagen(list(bloecke.values()))
    benutzt = {name: teile[b.uri] for name, b in bloecke.items() if name not in ("WW 2", "Puffer", "Puffer 2")}
    komponenten, namen, _ = einrichtung(
        list(bloecke.values()), {bloecke[name].uri: teil for name, teil in benutzt.items()}
    )

    zeilen = await nicht_verwendete(hass, komponenten, namen)

    assert {z["block"] for z in zeilen} == {"WW 2", "Puffer", "Puffer 2"}
    assert {z["wert"] for z in zeilen if z["block"] == "WW 2"} == {"---"}
    assert {z["wert"] for z in zeilen if z["block"] == "Puffer"} == {"xxx"}
    assert {(z["wert"], z["einheit"]) for z in zeilen if z["block"] == "Puffer 2"} == {(None, "")}
    for zeile in zeilen:
        assert set(zeile) == {"block", "messwert", "adresse", "wert", "einheit"}
        assert zeile["adresse"].startswith(bloecke[zeile["block"]].uri + "/")


async def test_ein_messender_fuehler_steht_mit_zahl_und_einheit_da(hass):
    zeilen = await nicht_verwendete(hass, ["kessel"], {"kessel": "Kessel", "sys": "Sys"})

    ww2 = [z for z in zeilen if z["block"] == "WW 2"]
    assert ww2 and all(isinstance(z["wert"], float) and z["einheit"] == "°C" for z in ww2)
    assert not [z for z in zeilen if z["block"] in ("Kessel", "Sys")], "die sind eingerichtet"


async def test_ist_alles_eingerichtet_wird_nichts_zusaetzlich_gelesen(hass):
    bloecke = [b for b in bloecke_im_menue(xmltodict.parse(MEHRFACH))]
    komponenten, namen, adressen = einrichtung(bloecke, vorschlagen(bloecke))
    client = ETAApiClient(hass, None, "192.0.2.10", 8080)

    assert await async_nicht_verwendete(
        client, xmltodict.parse(MEHRFACH), komponenten, namen, adressen
    ) == []


@pytest.mark.parametrize("mit_netzteil", [True, False])
def test_ein_partikelabscheider_ohne_messwerte_steht_nicht_zur_wahl(mit_netzteil):
    """Eine alte Regelung nennt nur Zustand und Betriebsstunden. In der Karte bliebe das Teil leer."""
    netzteil = '<object uri="/40/10571/14912/0/0" name="Netzteil"><object uri="/40/10571/14912/0/13125" name="Hochspannung"/></object>'
    menue = xmltodict.parse(
        '<eta version="1.0"><menu uri="/user/menu"><fub uri="/40/10021" name="Kessel"><object uri="/40/10021/0/0/12000" name="Kessel"/></fub>'
        '<fub uri="/40/10571" name="E.Filter"><object uri="/40/10571/0/0/13120" name="Aggregat"/>'
        f"{netzteil if mit_netzteil else ''}</fub></menu></eta>"
    )
    arten = [block.art for block in bloecke_im_menue(menue)]
    assert arten == (["kessel", "partikelabscheider"] if mit_netzteil else ["kessel"])



async def solar_ohne_kollektor(hass, *messen: str) -> bool:
    """Fehlt Solar in der Einrichtung, wenn der Kollektorfühler nichts meldet und nur diese Eingänge messen?"""
    import re

    menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    for uri in re.findall(r'uri="(/120/10221/[^"]+)"', menu):
        hass.session.texte[uri] = "---"
    for uri in messen:
        del hass.session.texte[uri]
    return "Solar" in await ohne_messwerte(hass, menu)


async def test_solar_bleibt_wenn_nur_der_kollektorfuehler_defekt_ist(hass):
    assert await solar_ohne_kollektor(hass)
    assert not await solar_ohne_kollektor(hass, "/120/10221/0/11192/0")
