"""Ältere Regelung ohne Ein- und Ausgangsebene - mit dem Menübaum einer echten Anlage.

Pelletskessel mit Software 3.42.0 von 2017 und Webservices 1.1, dazu
Puffer, zwei Warmwasserspeicher, drei Heizkreise, Solar und Lager. Kein
Funktionsblock führt einen Zweig "Eingänge" oder "Ausgänge" mit Fühlern:
Die Messwerte stehen nur als Anzeigewerte auf der Funktionsebene, etwa
Kessel > Kessel > Kessel. Die Blöcke "Sys " und "Puffer " tragen ein
Leerzeichen am Ende. Warmwasserspeicher und Heizkreise heißen an der
Anlage nach ihren Bewohnern; hier stehen dafür neutrale Namen.
"""

from __future__ import annotations

import re

import pytest

from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.const import COMPONENTS
from eta_heating_ws.uri_discovery import (
    ANZEIGEWERTE,
    DISCOVERY_PATHS,
    KENNUNGEN,
    OHNE_AUSGAENGE,
    OHNE_EINGAENGE,
    PUMPEN,
    SWITCH_ROLES,
    WEITERE_ANZEIGEWERTE,
    async_discover_uris,
)

from .conftest import FIXTURES, namen_wie_im_dialog, ohne_objekt
from .test_sensors import setup_integration

MENU = (FIXTURES / "menu_alt.xml").read_text(encoding="utf-8")

NAMEN = {
    "fwm": "Boiler 1",
    "fwm2": "Boiler 2",
    "hk": "HK Wohnung 1",
    "hk2": "HK Wohnung 2",
}
"""Was der Betreiber von Hand einträgt - der Rest heißt wie ab Werk."""

KESSEL = "/40/10021"
LAGER = "/40/10201"
PUFFER = "/121/10251"
BOILER_1 = "/121/10112"
BOILER_2 = "/121/10111"
HK_1 = "/121/10102"
HK_2 = "/121/10101"

ERWARTET = {
    "kessel_temperatur": f"{KESSEL}/0/0/12161",
    "ruecklauf_temperatur": f"{KESSEL}/0/0/12999",
    "restsauerstoff": f"{KESSEL}/0/0/12164",
    "abgas_temperatur": f"{KESSEL}/0/0/12162",
    "kessel_druck": f"{KESSEL}/0/0/12180",
    "kessel_zustand": f"{KESSEL}/0/0/12000",
    "aussentemperatur": "/121/10241/0/0/12197",
    "heizkreis_vorlauf": f"{HK_1}/0/0/12241",
    "heizkreis_raum": f"{HK_1}/0/0/12634",
    "heizkreis2_vorlauf": f"{HK_2}/0/0/12241",
    "heizkreis2_raum": f"{HK_2}/0/0/12634",
    "puffer_fuehler_1": f"{PUFFER}/0/0/12242",
    "puffer_fuehler_2": f"{PUFFER}/0/0/12244",
    "puffer_zustand": f"{PUFFER}/0/0/12207",
    "fwm_warmwasser": f"{BOILER_1}/0/0/12271",
    "fwm_zustand": f"{BOILER_1}/0/0/12129",
    "fwm2_warmwasser": f"{BOILER_2}/0/0/12271",
    "fwm2_zustand": f"{BOILER_2}/0/0/12129",
    "lager_vorrat": f"{LAGER}/0/0/12015",
    "lager_warngrenze": f"{LAGER}/0/0/12042",
    "lager_zustand": f"{LAGER}/0/0/12058",
    "solar_kollektor": "/121/10221/0/0/12275",
    "solar_zustand": "/121/10221/0/0/12183",
    "solar_pumpe": "/121/10221/0/0/12278",
    "fwm_ladepumpe": f"{BOILER_1}/0/0/12274",
    "fwm2_ladepumpe": f"{BOILER_2}/0/0/12274",
}
"""Wo die Messwerte an dieser Anlage stehen - so hat ihr Betreiber sie abgefragt."""


async def suchen(hass, namen=None, ueber_kennung=None, fub_namen=None):
    hass.session.menu = MENU
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris, fuehler = await async_discover_uris(
        client, NAMEN if namen is None else namen, ueber_kennung, fub_namen
    )
    return uris, fuehler


@pytest.mark.parametrize("key, uri", sorted(ERWARTET.items()))
async def test_messwerte_der_funktionsebene_werden_gefunden(hass, key, uri):
    uris, _ = await suchen(hass)
    assert uris[key] == uri


async def test_was_die_anlage_nicht_fuehrt_bleibt_weg(hass):
    """Ladezustand, Fassungsvermögen und Solarertrag stehen nicht in diesem Menübaum."""
    uris, _ = await suchen(hass)
    for key in ("puffer_ladezustand", "lager_maximum", "solar_leistung", "solar_ertrag_heute"):
        assert key not in uris


async def test_treffer_ueber_anzeigewerte_stehen_in_der_diagnose(hass):
    ueber_kennung: set = set()
    await suchen(hass, ueber_kennung=ueber_kennung)
    assert {"kessel_temperatur", "aussentemperatur", "fwm_warmwasser", "puffer_zustand"} <= (
        ueber_kennung
    )


@pytest.mark.parametrize(
    "eingetragen",
    [{}, {"sys": "Sys", "pufferflex": "Puffer"}, {"sys": "Sys ", "pufferflex": "Puffer "}],
    ids=["vorbelegt", "ohne Leerzeichen", "mit Leerzeichen"],
)
async def test_block_mit_leerzeichen_am_ende_wird_gefunden(hass, eingetragen):
    """Am Display ist das Leerzeichen nicht zu sehen - es darf keine Rolle spielen."""
    fub_namen: dict = {}
    uris, fuehler = await suchen(hass, {**NAMEN, **eingetragen}, fub_namen=fub_namen)

    assert uris["aussentemperatur"] == "/121/10241/0/0/12197"
    assert fuehler == [1, 2]
    assert fub_namen["sys"] == "Sys " and fub_namen["pufferflex"] == "Puffer "


def test_formular_schlaegt_die_bloecke_der_anlage_vor():
    assert namen_wie_im_dialog(MENU, ["kessel", "puffer", "lager"]) == {
        "kessel": "Kessel",
        "sys": "Sys",
        "pufferflex": "Puffer",
        "lager": "Lager",
    }


async def test_nur_die_beiden_pufferfuehler_zaehlen(hass):
    """ "Puffer oben Solar" und "Puffer unten Solar" gehören zur Solarregelung."""
    uris, fuehler = await suchen(hass)

    assert fuehler == [1, 2]
    assert f"{PUFFER}/0/0/12322" not in uris.values()
    assert f"{PUFFER}/0/0/12245" not in uris.values()


async def test_anzeigewert_bleibt_im_eigenen_funktionsblock(hass):
    """Der dritte Heizkreis hat keinen Raumfühler und bekommt keinen fremden.

    Auch der Block "F.Wärme" führt ein Objekt "Kessel" mit der Kennung der
    Kesseltemperatur - sie kommt trotzdem aus dem Kessel.
    """
    uris, _ = await suchen(hass, {**NAMEN, "hk3": "Fbh"})

    assert uris["heizkreis3_vorlauf"] == "/121/10103/0/0/12241"
    assert "heizkreis3_raum" not in uris
    assert uris["kessel_temperatur"].startswith(KESSEL)


def test_anzeigewerte_gehoeren_zu_gesuchten_messwerten():
    assert set(ANZEIGEWERTE) <= set(DISCOVERY_PATHS)
    assert not set(ANZEIGEWERTE) & set(SWITCH_ROLES)
    for key, kennung in ANZEIGEWERTE.items():
        assert kennung.count("/") == 2 and all(t.isdigit() for t in kennung.split("/"))
        assert KENNUNGEN.get(key) != kennung, key
    assert set(WEITERE_ANZEIGEWERTE) <= set(DISCOVERY_PATHS)
    for key, kennungen in WEITERE_ANZEIGEWERTE.items():
        for kennung in kennungen:
            assert kennung.count("/") == 2 and all(t.isdigit() for t in kennung.split("/"))
            assert kennung not in (KENNUNGEN.get(key), ANZEIGEWERTE.get(key)), key


@pytest.mark.parametrize(
    "datei", ["menu.xml", "menu_mehrfach.xml", "menu_ohne_kombi.xml", "menu_warmwasser.xml"]
)
async def test_neuere_anlagen_brauchen_keine_anzeigewerte(hass, datei):
    """Mit Ein- und Ausgangsebene findet der Namenspfad alles - wie bisher."""
    text = (FIXTURES / datei).read_text(encoding="utf-8")
    hass.session.menu = text
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    namen = namen_wie_im_dialog(text, list(COMPONENTS))
    ueber_kennung: set = set()
    await async_discover_uris(client, namen, ueber_kennung)

    assert ueber_kennung == set()


async def test_fehlt_der_fuehler_einer_neueren_anlage_greift_der_anzeigewert(hass, menu_xml):
    """Die Kesseltemperatur steht auch dort zusätzlich unter Kessel > Kessel > Kessel."""
    hass.session.menu = ohne_objekt(menu_xml, "/264/10891/0/11109/0")
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    ueber_kennung: set = set()
    uris, _ = await async_discover_uris(client, {}, ueber_kennung)

    assert uris["kessel_temperatur"] == "/264/10891/0/0/12161"
    assert "kessel_temperatur" in ueber_kennung


async def aufbauen(hass, entry):
    hass.session.menu = MENU
    hass.session.varinfo_unterstuetzt = False
    entry.data["components"] = [
        "kessel", "puffer", "fwm", "fwm2", "hk1", "hk2", "lager", "solar"
    ]
    entry.data["fub_names"] = dict(NAMEN)
    hass.session.nur_lesen = True
    return await setup_integration(hass, entry)


async def test_sensoren_der_aelteren_anlage_bekommen_werte(hass, entry):
    """Webservices 1.1 kennen kein /user/varinfo - gelesen wird trotzdem."""
    coordinator, by_name = await aufbauen(hass, entry)

    for key in ERWARTET:
        assert key in coordinator.sensor_defs, key
    for name in (
        "Kesseltemperatur",
        "Rücklauftemperatur",
        "Außentemperatur",
        "Heizkreis Vorlauftemperatur",
        "Heizkreis 2 Vorlauftemperatur",
    ):
        assert by_name[name].native_value == pytest.approx(55.5), name
    assert "Heizkreis Raumtemperatur" in by_name and "Heizkreis 2 Raumtemperatur" in by_name


async def test_ladezustand_des_puffers_wird_gerechnet(hass, entry):
    """Die Anlage führt keinen Ladezustand, aber "Puffer oben" und "Puffer unten"."""
    coordinator, by_name = await aufbauen(hass, entry)

    assert coordinator.puffer_mit_berechnetem_ladezustand == ["puffer"]
    assert by_name["Puffer Ladezustand"].native_value == pytest.approx(51.0)
    assert by_name["Puffer Ladezustand"].extra_state_attributes["berechnet"] is True


async def test_abgastemperatur_der_aelteren_anlage(hass, entry):
    _, by_name = await aufbauen(hass, entry)
    assert by_name["Abgastemperatur"].native_value == pytest.approx(55.5)


async def test_keine_meldung_ueber_fehlende_warmwasserspeicher(hass, entry, reparaturen):
    """Vorher blieben beide Warmwasserspeicher ohne Treffer und standen unter Reparaturen."""
    await aufbauen(hass, entry)

    gemeldet = [issue_id for issue_id, _ in reparaturen["angelegt"]]
    assert not [issue_id for issue_id in gemeldet if issue_id.endswith("_nicht_gefunden")]


REGELUNG_3_35 = """<?xml version="1.0" encoding="utf-8"?>
<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">
  <menu uri="/user/menu">
    <fub uri="/24/10021" name="Kessel">
      <object uri="/24/10021/0/0/12000" name="Kessel">
        <object uri="/24/10021/0/0/12161" name="Kessel"/>
      </object>
    </fub>
    <fub uri="/120/10101" name="HK">
      <object uri="/120/10101/0/0/12090" name="Heizkreis">
        <object uri="/120/10101/0/0/12092" name="Betrieb"/>
        <object uri="/120/10101/12113/0/0" name="Heizzeiten">
          <object uri="/120/10101/12113/0/1109" name="Schaltzustand"/>
        </object>
        <object uri="/120/10101/0/0/12241" name="Vorlauf"/>
      </object>
    </fub>
    <fub uri="/79/10531" name="FWM">
      <object uri="/79/10531/0/0/12195" name="Warmwasser">
        <object uri="/79/10531/12785/0/0" name="Sek. Durchfluss [l/min]"/>
        <object uri="/79/10531/0/0/12291" name="Warmwasser"/>
      </object>
    </fub>
  </menu>
</eta>
"""
"""Pelletkessel mit Software 3.35: Heizkreis ohne Pumpe im Menü, Frischwassermodul ohne Ein- und Ausgänge.

Gekürzt auf die Menüpunkte, um die es geht.
"""


async def erkennen(hass, menu, namen=None):
    hass.session.menu = menu
    ueber_kennung: set = set()
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris, _ = await async_discover_uris(client, namen or {}, ueber_kennung)
    return uris, ueber_kennung


async def test_frischwassermodul_ohne_ein_und_ausgaenge(hass):
    """Temperatur, Zustand und Durchfluss stehen dort nur unter "Warmwasser"."""
    uris, ueber_kennung = await erkennen(hass, REGELUNG_3_35)

    erwartet = {
        "fwm_warmwasser": "/79/10531/0/0/12291",
        "fwm_zustand": "/79/10531/0/0/12195",
        "fwm_durchfluss": "/79/10531/12785/0/0",
    }
    assert {key: uris.get(key) for key in erwartet} == erwartet
    assert set(erwartet) <= ueber_kennung


async def test_frischwassermodul_einer_neueren_anlage_behaelt_seinen_fuehler(hass):
    """Dort stehen beide Wege nebeneinander, der Fühler unter "Eingänge" geht vor."""
    menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    uris, ueber_kennung = await erkennen(hass, menu)

    assert uris["fwm_warmwasser"] == "/79/10531/0/11148/0"
    assert not {"fwm_warmwasser", "fwm_zustand", "fwm_durchfluss"} & ueber_kennung

    uris, ueber_kennung = await erkennen(hass, ohne_objekt(menu, "/79/10531/0/11148/0"))
    assert uris["fwm_warmwasser"] == "/79/10531/0/0/12291"
    assert "fwm_warmwasser" in ueber_kennung


async def test_der_zustand_vertritt_die_fehlende_heizkreispumpe(hass):
    """Hat der Heizkreis keine Pumpe im Menü, sagt sein Zustand, ob er läuft. Mit ihr zählt weiter die Pumpe."""
    uris, ueber_kennung = await erkennen(hass, REGELUNG_3_35)
    assert uris["heizkreis_anforderung"] == "/120/10101/0/0/12090"
    assert "heizkreis_anforderung" in ueber_kennung

    uris, _ = await erkennen(hass, MENU, NAMEN)
    assert uris["heizkreis_anforderung"] == f"{HK_1}/0/11124/2001"

    uris, _ = await erkennen(hass, ohne_objekt(MENU, f"{HK_1}/0/11124/0"), NAMEN)
    assert uris["heizkreis_anforderung"] == f"{HK_1}/0/0/12090"
    assert uris["heizkreis2_anforderung"] == f"{HK_2}/0/11124/2001"


OHNE_ZWEIGE = """<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1"><menu uri="/user/menu">
<fub uri="/40/10111" name="WW">
  <object uri="/40/10111/0/0/12129" name="Warmwasserspeicher">
    <object uri="/40/10111/0/0/12271" name="Warmwasserspeicher"/>
    <object uri="/40/10111/0/0/12272" name="Warmwasserspeicher unten"/>
    <object uri="/40/10111/0/0/12274" name="Warmwasser Ladepumpe"/>
  </object>
  <object uri="/40/10111/0/0/12273" name="Zirkulation"/>
</fub>
<fub uri="/40/10251" name="Puffer">
  <object uri="/40/10251/0/0/12207" name="Puffer">
    <object uri="/40/10251/0/0/12242" name="Puffer oben">
      <object uri="/40/10251/0/11157/0" name="Pufferladeventil/-pumpe"><object uri="/40/10251/0/11157/2001" name="Anforderung"/></object>
    </object>
    <object uri="/40/10251/0/0/12244" name="Puffer unten"/>
  </object>
  <object uri="/40/10251/0/0/12129" name="Warmwasserspeicher"><object uri="/40/10251/0/0/12271" name="Warmwasserspeicher"/></object>
</fub>
<fub uri="/40/10601" name="PufferFlex">
  <object uri="/40/10601/0/0/12208" name="Puffer">
    <object uri="/40/10601/0/0/12942" name="Erzeuger Kessel/Puffer">
      <object uri="/40/10601/0/0/13191" name="Puffer oben"/><object uri="/40/10601/0/0/13192" name="Puffer unten"/>
    </object>
  </object>
</fub>
<fub uri="/40/10331" name="Fernl">
  <object uri="/40/10331/0/0/12424" name="Fernleitung">
    <object uri="/40/10331/0/11106/0" name="Fernpumpe"><object uri="/40/10331/0/11106/2001" name="Anforderung"/></object>
  </object>
</fub>
<fub uri="/40/10311" name="Lüftung">
  <object uri="/40/10311/0/0/12416" name="Externe Anforderung">
    <object uri="/40/10311/0/0/12151" name="Wärmeanforderung"/><object uri="/40/10311/0/11071/0" name="Externe Pumpe"/>
  </object>
  <object uri="/40/10311/0/0/12077" name="Angeforderte Leistung"/><object uri="/40/10311/0/0/12006" name="Angeforderte Temperatur"/>
</fub>
</menu></eta>"""
"""Speicher, Fernleitung und externe Anforderung einer Regelung, die weder Ein- noch Ausgänge führt. Gekürzt."""

OHNE_ZWEIGE_NAMEN = {
    "fwm": "WW", "pufferflex": "Puffer", "pufferflex2": "PufferFlex", "fernleitung": "Fernl", "externe_anforderung": "Lüftung",
}


async def test_was_ohne_ein_und_ausgaenge_bei_der_funktion_steht_wird_gefunden(hass):
    uris, ueber_kennung = await erkennen(hass, OHNE_ZWEIGE, OHNE_ZWEIGE_NAMEN)
    erwartet = {
        "fwm_warmwasser_unten": "/40/10111/0/0/12272",
        "fwm_ladepumpe": "/40/10111/0/0/12274",
        "fwm_zirkulationspumpe": "/40/10111/0/0/12273",
        "puffer_ladepumpe": "/40/10251/0/11157/2001",
        "puffer_warmwasser": "/40/10251/0/0/12271",
        "puffer_warmwasser_zustand": "/40/10251/0/0/12129",
        "puffer2_fuehler_1": "/40/10601/0/0/13191",
        "puffer2_fuehler_2": "/40/10601/0/0/13192",
        "fernleitung_pumpe": "/40/10331/0/11106/2001",
        "externe_anforderung_angefordert": "/40/10311/0/0/12151",
        "externe_anforderung_temperatur": "/40/10311/0/0/12006",
        "externe_anforderung_leistung": "/40/10311/0/0/12077",
    }
    assert {key: uris.get(key) for key in erwartet} == erwartet
    assert {"fwm_ladepumpe", "fwm_warmwasser_unten", "fernleitung_pumpe"} <= ueber_kennung


async def test_eine_neuere_anlage_nimmt_die_ersatzwerte_nicht(hass):
    """Sie führt dieselben Menüpunkte auch ohne Pumpe und ohne Fühler. Ihre Ein- und Ausgänge sagen, was es gibt."""
    zweige = '<object uri="{0}/0/0/10990" name="Inputs"/><object uri="{0}/0/0/10991" name="Outputs"/>'
    menu = OHNE_ZWEIGE
    for block in ("/40/10111", "/40/10251", "/40/10601", "/40/10331", "/40/10311"):
        menu = re.sub(rf'(<fub uri="{block}"[^>]*>)', lambda m: m.group(1) + zweige.format(block), menu)
    uris, _ = await erkennen(hass, menu, OHNE_ZWEIGE_NAMEN)
    for key in ("fwm_warmwasser_unten", "fwm_ladepumpe", "fwm_zirkulationspumpe", "puffer_ladepumpe", "puffer_warmwasser",
                "puffer2_fuehler_1", "fernleitung_pumpe", "externe_anforderung_angefordert", "externe_anforderung_temperatur"):
        assert key not in uris, key


def kombi_menue(mit_frischwassermodul: bool) -> str:
    """Die Regelung mit Software 3.35, dazu ein Puffer mit dem Menüpunkt Warmwasserspeicher."""
    puffer = OHNE_ZWEIGE[OHNE_ZWEIGE.index('<fub uri="/40/10251"') : OHNE_ZWEIGE.index('<fub uri="/40/10601"')]
    menu = REGELUNG_3_35.replace("</menu>", f"{puffer}</menu>")
    if mit_frischwassermodul:
        return menu
    return re.sub(r'<fub uri="/79/10531".*?</fub>', "", menu, flags=re.S)


@pytest.mark.parametrize("mit_frischwassermodul", [True, False])
async def test_mit_frischwassermodul_hat_der_puffer_kein_eigenes_warmwasser(hass, entry, mit_frischwassermodul):
    """Der Menüpunkt steht trotzdem da, und ob er eingerichtet ist, verrät eine alte Regelung nicht."""
    hass.session.menu = kombi_menue(mit_frischwassermodul)
    hass.session.varinfo_unterstuetzt = False
    entry.data["components"] = ["kessel", "puffer", "hk1", *(["fwm"] if mit_frischwassermodul else [])]
    entry.data["fub_names"] = {"puffer": "Puffer"}
    coordinator, by_name = await setup_integration(hass, entry)
    assert ("puffer_warmwasser" in coordinator.discovered_uris) is not mit_frischwassermodul
    assert ("puffer_warmwasser_zustand" in coordinator.discovered_uris) is not mit_frischwassermodul
    assert ("Puffer Warmwasser" in by_name) is not mit_frischwassermodul
    assert coordinator.discovered_uris["puffer_ladepumpe"] == "/40/10251/0/11157/2001", "die übrigen Werte bleiben"


@pytest.mark.parametrize("zustand, da", [("Aus", True), ("Ein", True), ("xxx", False)])
async def test_eine_nicht_aktivierte_zirkulation_bleibt_weg(hass, entry, zustand, da):
    """Eine Regelung mit Warmwasserspeicher zeigt dort "xxx", solange niemand die Zirkulation aktiviert hat."""
    hass.session.menu = REGELUNG_3_35.replace(
        '<fub uri="/79/10531" name="FWM">', '<fub uri="/79/10531" name="FWM"><object uri="/79/10531/0/0/12273" name="Zirkulation"/>'
    )
    hass.session.varinfo_unterstuetzt = False
    hass.session.texte["/79/10531/0/0/12273"] = zustand
    entry.data["components"] = ["kessel", "fwm", "hk1"]
    entry.data["fub_names"] = {}
    coordinator, by_name = await setup_integration(hass, entry)
    assert ("fwm_zirkulationspumpe" in coordinator.discovered_uris) is da
    assert by_name["FWM Zirkulationspumpe"].native_value == (zustand if da else "-")


def test_ersatz_gibt_es_nur_fuer_gesuchte_messwerte():
    for ersatz in (OHNE_AUSGAENGE, OHNE_EINGAENGE):
        assert set(ersatz) <= set(DISCOVERY_PATHS) | set(PUMPEN)


async def test_ein_umbenanntes_frischwassermodul_bleibt_eines(hass, entry):
    """Ohne Ausgänge sagt die Nummer des Blocks, was es ist. Sonst zeichnete die Karte einen Speicher."""
    hass.session.menu = REGELUNG_3_35.replace('name="FWM"', 'name="Warmwasser Oma"')
    hass.session.varinfo_unterstuetzt = False
    entry.data["components"] = ["kessel", "fwm", "hk1"]
    entry.data["fub_names"] = {"fwm": "Warmwasser Oma"}
    coordinator, _ = await setup_integration(hass, entry)
    assert coordinator.discovered_uris["fwm_zustand"] == "/79/10531/0/0/12195"
    assert coordinator.frischwassermodul("fwm") is True


async def test_ein_warmwasserspeicher_ohne_ausgaenge_bleibt_einer(hass, entry):
    coordinator, _ = await aufbauen(hass, entry)
    assert coordinator.frischwassermodul("fwm") is False
    assert coordinator.frischwassermodul("fwm2") is False


ERSTE_GENERATION = """<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1"><menu uri="/user/menu">
<fub uri="/79/10991" name="{name}">
  <object uri="/79/10991/0/0/10991" name="Ausgänge">
    <object uri="/79/10991/0/11280/0" name="Primärpumpe Frischwasser">
      <object uri="/79/10991/0/11280/2001" name="Anforderung"/>
    </object>
  </object>
</fub>
</menu></eta>"""
"""Ein Frischwassermodul mit nur einer Pumpe. Ausgedacht: Ein echter Menübaum davon liegt noch nicht vor."""


@pytest.mark.parametrize("name", ["FWM", "Warmwasser Oma"])
async def test_die_primaerpumpe_macht_ein_frischwassermodul(hass, entry, name):
    hass.session.menu = ERSTE_GENERATION.format(name=name)
    entry.data["components"] = ["fwm"]
    entry.data["fub_names"] = {"fwm": name}
    coordinator, _ = await setup_integration(hass, entry)
    assert coordinator.discovered_uris["fwm_pufferpumpe"] == "/79/10991/0/11280/2001"
    assert coordinator.frischwassermodul("fwm") is True


async def test_die_pufferpumpe_geht_der_primaerpumpe_vor(hass):
    menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8").replace('name="Beimischpumpe">', 'name="Primärpumpe Frischwasser">')
    uris, _ = await erkennen(hass, menu)
    assert uris["fwm_pufferpumpe"] == "/79/10531/0/11280/2001"


async def test_die_drehzahl_der_pufferpumpe_auch_in_einer_anderen_sprache(hass):
    menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    uris, ueber_kennung = await erkennen(hass, menu.replace('/0/0/12575" name="Pufferpumpe"', '/0/0/12575" name="Buffer pump"'))
    assert uris["fwm_pufferpumpe_drehzahl"] == "/79/10531/0/0/12575"
    assert "fwm_pufferpumpe_drehzahl" in ueber_kennung
