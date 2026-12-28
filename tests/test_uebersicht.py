"""Die Karte "ETA Übersicht": wer woran hängt und was die Karte von der Anlage erfährt.

Der Menübaum nennt zu "Erzeuger" und "Verbraucher" eines Puffers nur
Temperaturen und Einstellungen, nicht den angeschlossenen Funktionsblock.
Deshalb gilt eine Vorgabe, und bei mehreren Puffern oder einer Fernleitung
fragt der Dialog nach.
"""

from __future__ import annotations

import asyncio
import json
import re
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import Unauthorized

import eta_heating_ws
from eta_heating_ws.const import (
    CONF_BEIM_TIPPEN,
    CONF_EIGENE_ANTIPPEN,
    CONF_EIGENE_KURVE,
    CONF_EIGENE_WERTE,
)
from eta_heating_ws.uebersicht import (
    _stoerbloecke,
    _ws_aenderungen,
    _ws_eigene_werte,
    _ws_uebersicht,
    beim_tippen,
    eigene_antippen,
    eigene_werte,
    karte_adresse,
)
from eta_heating_ws.verbindungen import (
    braucht_auswahl,
    feld,
    felder,
    im_kreis,
    moegliche_quellen,
    verbindungen,
    vorgabe,
    ziele,
)

from . import test_mehrere_speicher as testanlage
from .conftest import FakeConfigEntry, ohne_version
from .test_config_flow import optionen, options_schritt
from .test_zeitprogramm_karte import Verbindung

EINFACH = ["kessel", "puffer", "fwm", "hk1", "hk2", "lager", "solar"]
MIT_FERNLEITUNG = ["kessel", "puffer", "puffer2", "fwm", "hk1", "hk2", "solar", "brenner", "fernleitung"]


def test_vorgabe_einer_einfachen_anlage():
    assert vorgabe(EINFACH) == {
        "puffer": "kessel",
        "fwm": "puffer",
        "hk1": "puffer",
        "hk2": "puffer",
        "solar": "puffer",
    }
    assert not braucht_auswahl(EINFACH), "mit einem Puffer gibt es nichts zu fragen"


def test_vorgabe_mit_mehreren_puffern_und_fernleitung():
    wege = vorgabe(MIT_FERNLEITUNG)

    assert wege["puffer"] == "kessel"
    assert wege["puffer2"] == "puffer", "weitere Puffer hängen hintereinander"
    assert wege["fernleitung"] == "puffer"
    assert wege["hk1"] == wege["fwm"] == "puffer2", "Verbraucher am letzten Puffer"
    assert wege["solar"] == wege["brenner"] == "puffer", "Erzeuger laden in den ersten"
    assert braucht_auswahl(MIT_FERNLEITUNG)


def test_ohne_puffer_haengt_alles_am_kessel():
    wege = vorgabe(["kessel", "hk1", "fwm", "solar"])

    assert wege == {"hk1": "kessel", "fwm": "kessel", "solar": None}


def test_puffer_und_fernleitung_bekommen_und_geben_waerme():
    """Zur Wahl stehen Kessel, jeder Puffer und die Fernleitung - nur nicht das Teil selbst."""
    assert moegliche_quellen(MIT_FERNLEITUNG, "puffer2") == ["kessel", "puffer", "fernleitung"]
    assert moegliche_quellen(MIT_FERNLEITUNG, "fernleitung") == ["kessel", "puffer", "puffer2"]
    assert moegliche_quellen(MIT_FERNLEITUNG, "hk1") == ["kessel", "puffer", "puffer2", "fernleitung"]
    assert moegliche_quellen(MIT_FERNLEITUNG, "solar") == ["puffer", "puffer2"], "lädt in einen Puffer"


def test_gespeicherte_auswahl_gilt():
    """Kessel -> Puffer 1 -> Fernleitung -> Puffer 2, Heizkreis 1 am ersten Puffer."""
    wege = verbindungen(MIT_FERNLEITUNG, {"puffer2": "fernleitung", "hk1": "puffer"})

    assert wege["puffer2"] == "fernleitung"
    assert wege["fernleitung"] == "puffer"
    assert wege["hk1"] == "puffer"
    assert wege["hk2"] == "puffer2", "der Rest bleibt bei der Vorgabe"


def test_auswahl_fuer_entfernte_teile_wird_uebergangen():
    wege = verbindungen(EINFACH, {"hk1": "puffer2", "hk3": "puffer", "puffer": "fernleitung"})

    assert wege == vorgabe(EINFACH)


def test_kreis_wird_erkannt_und_haengt_am_kessel():
    assert im_kreis(MIT_FERNLEITUNG, {"puffer": "puffer2"}), "Puffer 2 hängt laut Vorgabe an Puffer 1"
    assert not im_kreis(MIT_FERNLEITUNG, {"puffer2": "fernleitung"})

    wege = verbindungen(MIT_FERNLEITUNG, {"puffer": "puffer2"})

    assert "kessel" in (wege["puffer"], wege["puffer2"])
    assert not im_kreis(MIT_FERNLEITUNG, {k: v for k, v in wege.items() if v})


def test_felder_nur_wo_es_etwas_zu_waehlen_gibt():
    assert felder(MIT_FERNLEITUNG) == [
        "puffer", "puffer2", "fwm", "hk1", "hk2", "solar", "brenner", "fernleitung"
    ]
    assert "solar" not in felder(["kessel", "puffer", "fernleitung", "solar"]), "nur ein Puffer als Ziel"


def test_mehrere_fernleitungen_gehen_vom_ersten_puffer_ab():
    zwei = [*MIT_FERNLEITUNG, "fernleitung2"]
    wege = vorgabe(zwei)
    assert (wege["fernleitung"], wege["fernleitung2"]) == ("puffer", "puffer")
    assert moegliche_quellen(zwei, "hk1") == ["kessel", "puffer", "puffer2", "fernleitung", "fernleitung2"]
    assert moegliche_quellen(zwei, "fernleitung2") == ["kessel", "puffer", "puffer2", "fernleitung"]
    wege = verbindungen(zwei, {"hk2": "fernleitung2", "fernleitung2": "fernleitung"})
    assert (wege["hk2"], wege["fernleitung2"], wege["fernleitung"]) == ("fernleitung2", "fernleitung", "puffer")
    assert im_kreis(zwei, {"fernleitung": "fernleitung2", "fernleitung2": "fernleitung"})
    assert vorgabe(["kessel", "fernleitung", "fernleitung2"])["fernleitung2"] == "kessel"


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_jeder_verbraucher_laesst_sich_jedem_puffer_zuordnen(sprache):
    """Heizkreis 1 kann am ersten Puffer hängen, Heizkreis 2 am zweiten - auch der achte und jede externe Anforderung."""
    from eta_heating_ws.const import (
        EXTERNE_ANFORDERUNGEN,
        FERNLEITUNGEN,
        HEIZKREISE,
        PUFFER_SPEICHER,
        WARMWASSER_SPEICHER,
    )

    from .conftest import UEBERSETZUNGEN

    puffer = list(PUFFER_SPEICHER)
    verbraucher = [*HEIZKREISE, *WARMWASSER_SPEICHER, *EXTERNE_ANFORDERUNGEN, *FERNLEITUNGEN]
    teile = ["kessel", *puffer, *verbraucher]
    assert len(puffer) == 8 and len(verbraucher) == 32
    fragt = felder(teile)
    for teil in verbraucher:
        assert teil in fragt, teil
        assert set(puffer) <= set(moegliche_quellen(teile, teil)), teil

    wahl = {teil: puffer[platz % len(puffer)] for platz, teil in enumerate(verbraucher)}
    wege = verbindungen(teile, wahl)
    assert {teil: wege[teil] for teil in verbraucher} == wahl

    texte = json.loads((UEBERSETZUNGEN / f"{sprache}.json").read_text(encoding="utf-8"))
    for ablauf in ("config", "options"):
        namen = texte[ablauf]["step"]["verbindungen"]["data"]
        assert all(namen.get(feld(teil)) for teil in verbraucher), "jedes Feld hat einen Namen"
    assert set(puffer) <= set(texte["selector"]["waermequelle"]["options"])


def test_fernleitung_ohne_puffer_wird_gefragt():
    assert braucht_auswahl(["kessel", "fernleitung", "hk1"]), "der Heizkreis kann vor oder hinter ihr hängen"
    assert felder(["kessel", "fernleitung", "hk1"]) == ["hk1"]
    assert not braucht_auswahl(["kessel", "fernleitung"]), "ohne Verbraucher gibt es nichts zu wählen"


def test_solar_kann_den_warmwasserspeicher_laden():
    """Ein Warmwasserspeicher steht bei Solar zur Wahl - nur dort, und kein Frischwassermodul.

    speicher sind die Warmwasser, die laut laufender Integration Speicher
    sind. Ohne sie bleibt alles wie bisher.
    """
    assert moegliche_quellen(EINFACH, "solar") == ["puffer"]
    assert moegliche_quellen(EINFACH, "solar", ["fwm"]) == ["puffer", "fwm"]
    assert moegliche_quellen(MIT_FERNLEITUNG, "brenner", ["fwm"]) == ["puffer", "puffer2"]
    assert felder(EINFACH, ["fwm"]) == ["solar"], "mit einem Puffer wird nur nach Solar gefragt"
    assert braucht_auswahl(EINFACH, ["fwm"])
    assert not braucht_auswahl(EINFACH), "das Warmwasser ist ein Frischwassermodul"
    assert not braucht_auswahl(["kessel", "puffer", "fwm", "hk1"], ["fwm"]), "ohne Solar"
    assert "solar" in felder(MIT_FERNLEITUNG, ["fwm"])


def test_solar_mit_umschaltventil_laedt_mehrere_speicher():
    """Gespeichert als Liste; zuerst die Puffer, dann die Warmwasserspeicher."""
    zwei = {"solar": ["fwm", "puffer"]}

    assert ziele(EINFACH, zwei, ["fwm"]) == {"solar": ["puffer", "fwm"]}
    assert verbindungen(EINFACH, zwei, ["fwm"])["solar"] == "puffer", "der erste"
    assert ziele(EINFACH, {"solar": "fwm"}, ["fwm"]) == {"solar": ["fwm"]}
    assert verbindungen(EINFACH, {"solar": "fwm"}, ["fwm"])["solar"] == "fwm"
    assert ziele(MIT_FERNLEITUNG, {"solar": "puffer2"}) == {"solar": ["puffer2"]}, "wie bisher"


def test_solar_faellt_ohne_ihren_speicher_auf_die_vorgabe_zurueck():
    """Gilt das Warmwasser nicht (mehr) als Speicher, lädt Solar wieder in den Puffer."""
    assert ziele(EINFACH, {"solar": ["fwm"]}) == {"solar": ["puffer"]}
    assert verbindungen(EINFACH, {"solar": ["fwm"]})["solar"] == "puffer"
    assert ziele(EINFACH, {"solar": []}, ["fwm"]) == {"solar": ["puffer"]}


def test_solar_ohne_puffer_laedt_den_warmwasserspeicher():
    assert vorgabe(["kessel", "fwm", "solar"], ["fwm"])["solar"] == "fwm"
    assert vorgabe(["kessel", "fwm", "solar"])["solar"] is None, "Frischwassermodul: kein Ziel"
    assert ziele(["kessel", "fwm", "solar"]) == {"solar": []}


async def test_dialog_fragt_bei_zwei_puffern(monkeypatch):
    flow, schritt = await options_schritt(
        monkeypatch, {}, optionen(components=["puffer", "puffer2", "hk1", "fernleitung"])
    )

    assert schritt["step_id"] == "verbindungen"
    vorbelegt = {str(k): k.default() for k in schritt["data_schema"].schema}
    assert vorbelegt == {
        feld("puffer"): "kessel",
        feld("puffer2"): "puffer",
        feld("hk1"): "puffer2",
        feld("fernleitung"): "puffer",
    }

    fertig = await flow.async_step_verbindungen({**vorbelegt, feld("puffer2"): "fernleitung"})

    assert fertig["type"] == "create_entry"
    assert fertig["data"]["verbindungen"]["puffer2"] == "fernleitung"


async def test_dialog_nimmt_keinen_kreis_an(monkeypatch):
    flow, schritt = await options_schritt(
        monkeypatch, {}, optionen(components=["puffer", "puffer2"])
    )

    nochmal = await flow.async_step_verbindungen(
        {feld("puffer"): "puffer2", feld("puffer2"): "puffer"}
    )

    assert nochmal["type"] == "form"
    assert nochmal["errors"] == {"base": "verbindung_im_kreis"}
    assert {str(k): k.default() for k in nochmal["data_schema"].schema} != {
        str(k): k.default() for k in schritt["data_schema"].schema
    }, "die Auswahl des Nutzers bleibt stehen"


async def test_dialog_zeigt_die_bisherige_auswahl(monkeypatch):
    bisher = {"verbindungen": {"puffer2": "kessel"}}
    _, schritt = await options_schritt(
        monkeypatch, bisher, optionen(components=["puffer", "puffer2"])
    )

    assert {str(k): k.default() for k in schritt["data_schema"].schema}[feld("puffer2")] == "kessel"


async def test_ohne_aenderung_an_den_komponenten_bleibt_die_auswahl(monkeypatch):
    """Der Schritt kommt dann nicht - geändert wird die Auswahl über den Menüpunkt Anlagenbild."""
    bisher = {"components": ["kessel", "puffer", "puffer2"], "verbindungen": {"puffer2": "kessel"}}
    _, fertig = await options_schritt(
        monkeypatch, bisher, optionen(components=["puffer", "puffer2"])
    )

    assert fertig["type"] == "create_entry"
    assert fertig["data"]["verbindungen"] == {"puffer2": "kessel"}


async def test_der_menuepunkt_anlagenbild_zeigt_und_aendert_die_auswahl(monkeypatch):
    bisher = {"components": ["kessel", "puffer", "puffer2"], "verbindungen": {"puffer2": "kessel"}}
    flow, schritt = await options_schritt(monkeypatch, bisher, abschnitt="verbindungen")

    assert schritt["step_id"] == "verbindungen"
    vorbelegt = {str(k): k.default() for k in schritt["data_schema"].schema}
    assert vorbelegt == {feld("puffer"): "kessel", feld("puffer2"): "kessel"}

    fertig = await flow.async_step_verbindungen({**vorbelegt, feld("puffer2"): "puffer"})

    assert fertig["type"] == "create_entry"
    assert fertig["data"]["verbindungen"] == {"puffer": "kessel", "puffer2": "puffer"}


async def test_ohne_schritt_bleibt_die_letzte_auswahl(monkeypatch):
    """Konfigurieren ersetzt die Optionen im Ganzen - die Auswahl darf dabei nicht verloren gehen."""
    bisher = {"verbindungen": {"hk1": "kessel"}}
    _, fertig = await options_schritt(monkeypatch, bisher, optionen(components=["puffer", "hk1"]))

    assert fertig["type"] == "create_entry"
    assert fertig["data"]["verbindungen"] == {"hk1": "kessel"}


async def test_menuepunkt_anlagenbild_fragt_nach_solar_am_warmwasserspeicher(monkeypatch):
    """Ein Puffer, ein Warmwasserspeicher, Solar: gefragt wird nur, wohin Solar lädt."""
    from eta_heating_ws import config_flow as modul

    monkeypatch.setattr(modul.ETAOptionsFlow, "_warmwasserspeicher", lambda self: ["fwm"])
    bisher = {"components": ["kessel", "puffer", "fwm", "hk1", "solar"]}
    flow, schritt = await options_schritt(monkeypatch, bisher, abschnitt="verbindungen")

    assert schritt["step_id"] == "verbindungen"
    assert {str(k): k.default() for k in schritt["data_schema"].schema} == {
        feld("solar"): ["puffer"]
    }

    fertig = await flow.async_step_verbindungen({feld("solar"): ["fwm"]})

    assert fertig["type"] == "create_entry"
    assert fertig["data"]["verbindungen"] == {"solar": "fwm"}, "einer als Name, wie bisher"


async def test_umschaltventil_speichert_beide_und_leer_heisst_vorgabe(monkeypatch):
    from eta_heating_ws import config_flow as modul

    monkeypatch.setattr(modul.ETAOptionsFlow, "_warmwasserspeicher", lambda self: ["fwm"])
    bisher = {"components": ["kessel", "puffer", "fwm", "solar"], "verbindungen": {"solar": ["fwm"]}}
    flow, schritt = await options_schritt(monkeypatch, bisher, abschnitt="verbindungen")

    assert {str(k): k.default() for k in schritt["data_schema"].schema} == {
        feld("solar"): ["fwm"]
    }
    beide = await flow.async_step_verbindungen({feld("solar"): ["fwm", "puffer"]})
    assert beide["data"]["verbindungen"] == {"solar": ["puffer", "fwm"]}

    flow, _ = await options_schritt(monkeypatch, bisher, abschnitt="verbindungen")
    leer = await flow.async_step_verbindungen({feld("solar"): []})
    assert leer["data"]["verbindungen"] == {}, "nichts angekreuzt: es gilt die Vorgabe"


async def test_ohne_laufende_integration_bleibt_die_wahl_fuer_solar(monkeypatch):
    """Dann ist offen, welche Warmwasser Speicher sind - Solar steht nicht zur Wahl, ihre Wahl bleibt."""
    bisher = {
        "components": ["kessel", "puffer", "puffer2", "fwm", "solar"],
        "verbindungen": {"solar": ["puffer", "fwm"], "puffer2": "kessel"},
    }
    flow, schritt = await options_schritt(monkeypatch, bisher, abschnitt="verbindungen")

    vorbelegt = {str(k): k.default() for k in schritt["data_schema"].schema}
    assert vorbelegt[feld("solar")] == ["puffer"], "nur die Puffer stehen zur Wahl"

    fertig = await flow.async_step_verbindungen({**vorbelegt, feld("solar"): ["puffer2"]})

    assert fertig["data"]["verbindungen"]["solar"] == ["puffer2", "fwm"], "fwm bleibt verdeckt drin"


async def test_das_menue_zeigt_das_anlagenbild_fuer_solar_am_warmwasserspeicher(monkeypatch):
    from eta_heating_ws import config_flow as modul

    komponenten = ["kessel", "puffer", "fwm", "solar"]
    monkeypatch.setattr(
        modul.ETAOptionsFlow, "_current", property(lambda self: {"components": komponenten})
    )
    monkeypatch.setattr(
        modul.ETAOptionsFlow, "async_show_menu", lambda self, **angaben: {"type": "menu", **angaben}
    )

    ohne = await modul.ETAOptionsFlow().async_step_init()
    monkeypatch.setattr(modul.ETAOptionsFlow, "_warmwasserspeicher", lambda self: ["fwm"])
    mit = await modul.ETAOptionsFlow().async_step_init()

    assert "verbindungen" not in ohne["menu_options"], "Frischwassermodul oder Integration aus"
    assert "verbindungen" in mit["menu_options"]


async def uebersicht(hass):
    verbindung = Verbindung()
    _ws_uebersicht(hass, verbindung, {"id": 3, "type": "eta_heating_ws/uebersicht"})
    [(msg_id, ergebnis)] = verbindung.ergebnisse
    assert msg_id == 3
    json.dumps(ergebnis)
    return ergebnis["anlagen"]


async def test_karte_erfaehrt_von_einer_anlage_die_auf_die_heizung_wartet(hass):
    """Fehlt die Heizung beim Start, sagt die Karte "Keine Verbindung" statt "keine Anlage"."""
    from types import SimpleNamespace

    from homeassistant.config_entries import ConfigEntryState

    hass.config_entries.wartend = [
        SimpleNamespace(entry_id="wartet", title="ETA Heizung", state=ConfigEntryState.SETUP_RETRY),
        SimpleNamespace(entry_id="aus", title="Alt", state=ConfigEntryState.NOT_LOADED),
    ]
    verbindung = Verbindung()
    _ws_uebersicht(hass, verbindung, {"id": 4, "type": "eta_heating_ws/uebersicht"})
    [(_, ergebnis)] = verbindung.ergebnisse

    assert ergebnis == {"anlagen": [], "wartend": [{"eintrag": "wartet", "titel": "ETA Heizung"}]}


async def test_karte_erfaehrt_teile_und_verbindungen(hass, entry):
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)

    [anlage] = await uebersicht(hass)

    assert anlage["eintrag"] == "testeintrag"
    assert "schreiben" not in anlage, "eine Freigabe zum Schalten gibt es nicht mehr"
    teile = {teil["id"]: teil for teil in anlage["teile"]}
    assert list(teile) == ["kessel", "puffer", "fwm", "hk1", "hk2"]
    assert teile["kessel"]["art"] == "kessel" and teile["kessel"]["von"] is None
    assert teile["puffer"] == {
        "id": "puffer",
        "art": "puffer",
        "nummer": 1,
        "block": "PufferFlex",
        "bloecke": ["PufferFlex"],
        "von": "kessel",
        "programme": [],
    }
    assert teile["hk2"]["art"] == "heizkreis" and teile["hk2"]["nummer"] == 2
    assert teile["hk2"]["von"] == "puffer"
    assert teile["fwm"]["bauart"] == "fwm", "das Frischwassermodul bekommt ein eigenes Bild"


async def test_karte_folgt_der_auswahl_im_dialog(hass, entry):
    """An der Testanlage mit vier Puffern: Puffer 3 hängt laut Auswahl am ersten statt am zweiten."""
    entry.options = {"verbindungen": {"puffer3": "puffer", "fwm": "puffer3"}}
    await testanlage.aufbauen(hass, entry)

    [anlage] = await uebersicht(hass)

    von = {teil["id"]: teil["von"] for teil in anlage["teile"]}
    assert von["puffer2"] == "puffer", "Vorgabe: hintereinander"
    assert von["puffer3"] == "puffer", "die Auswahl"
    assert von["puffer4"] == "puffer3"
    assert von["fwm"] == "puffer3", "die Auswahl"
    assert von["fwm2"] == "puffer4", "Vorgabe: am letzten Puffer"


async def test_karte_erfaehrt_wohin_solar_laedt(hass, monkeypatch):
    """Solar bekommt die Liste ihrer Speicher; ein Frischwassermodul ist keiner."""
    eintrag = FakeConfigEntry(
        {"host": "192.0.2.10", "port": 8080, "components": ["kessel", "puffer", "fwm", "solar"]},
        {"verbindungen": {"solar": ["puffer", "fwm"]}},
    )
    assert await eta_heating_ws.async_setup_entry(hass, eintrag)
    hass.config_entries.geladen.append(eintrag)
    koordinator = eintrag.runtime_data
    koordinator.components = ["kessel", "puffer", "fwm", "solar"]
    monkeypatch.setattr(koordinator, "funktionsblock", lambda komponente: komponente)
    monkeypatch.setattr(type(koordinator), "frischwassermodul", lambda self, k: False)

    [anlage] = await uebersicht(hass)
    teile = {teil["id"]: teil for teil in anlage["teile"]}

    assert teile["solar"]["von"] == "puffer"
    assert teile["solar"]["ziele"] == ["puffer", "fwm"]
    assert "ziele" not in teile["puffer"]

    monkeypatch.setattr(type(koordinator), "frischwassermodul", lambda self, k: True)
    [anlage] = await uebersicht(hass)
    solar = next(teil for teil in anlage["teile"] if teil["id"] == "solar")
    assert solar["ziele"] == ["puffer"], "am Frischwassermodul lädt Solar nur den Puffer"


async def test_teil_ohne_funktionsblock_fehlt_in_der_karte(hass):
    """Gewählt, aber an der Anlage nicht zu finden: Dann zeigt die Karte es nicht, auch keine Leitung dorthin."""
    eintrag = FakeConfigEntry(
        {
            "host": "192.0.2.10",
            "port": 8080,
            "components": ["kessel", "puffer", "puffer2", "hk1", "fernleitung"],
        },
        {"verbindungen": {"hk1": "puffer2"}},
    )
    assert await eta_heating_ws.async_setup_entry(hass, eintrag)
    hass.config_entries.geladen.append(eintrag)

    [anlage] = await uebersicht(hass)

    assert {teil["id"]: teil["von"] for teil in anlage["teile"]} == {
        "kessel": None,
        "puffer": "kessel",
        "hk1": None,
    }, "Puffer 2 und Fernleitung gibt es an dieser Anlage nicht"


async def test_karte_findet_entitaeten_ueber_ihren_schluessel(hass, entry):
    """Auch umbenannte: Die Karte fragt nach dem Schlüssel, nicht nach der ID.

    Deaktivierte fehlen, ebenso Entitäten, die nur noch im Register stehen.
    """
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    register = hass.entity_registry
    register.anlegen("sensor.keller_kessel", "eta_static_testeintrag_kessel_temperatur", "testeintrag")
    register.anlegen("switch.eta_heizung_kessel", "eta_switch_testeintrag_kessel_schalter", "testeintrag")
    register.anlegen("sensor.fremd", "eta_static_andere_kessel_temperatur", "andere")
    register.anlegen("sensor.aus", "eta_static_testeintrag_kessel_druck", "testeintrag")
    register.eintraege["sensor.aus"].disabled_by = "user"
    register.anlegen("sensor.verwaist", "eta_static_testeintrag_puffer_warmwasser", "testeintrag")
    hass.states.verwaist.add("sensor.verwaist")

    [anlage] = await uebersicht(hass)

    assert anlage["entitaeten"] == {
        "kessel_temperatur": "sensor.keller_kessel",
        "kessel_schalter": "switch.eta_heizung_kessel",
    }


async def test_karte_kennt_die_zeitprogramme_jedes_teils(hass, entry):
    """Für sie zeigt die Karte einen Knopf, der die Zeiten zum Einstellen öffnet."""
    from . import test_puffer_ohne_kombi as nutzeranlage

    await nutzeranlage.aufbauen(hass, entry)

    [anlage] = await uebersicht(hass)
    programme = {teil["id"]: teil["programme"] for teil in anlage["teile"]}

    assert programme["puffer"] == ["puffer_12130"], "die Ladezeiten des Puffers"
    assert programme["fwm"] == ["fwm_12318"], "die Bereitschaftszeiten des Frischwassermoduls"
    assert anlage["zeitprogramme_bereit"] is True


async def test_heizzeiten_stehen_beim_heizkreis(hass, entry, menu_xml):
    from . import test_zeitprogramm_karte as zeitprogramm

    await zeitprogramm.aufbauen(hass, entry, menu_xml)

    [anlage] = await uebersicht(hass)
    programme = {teil["id"]: teil["programme"] for teil in anlage["teile"]}

    assert programme["hk1"] == ["hk1"]
    assert programme["hk2"] == [], "Heizkreis 2 hat an dieser Anlage kein beschreibbares Zeitprogramm"
    assert programme["kessel"] == []


def test_karte_liegt_bei_der_integration():
    from eta_heating_ws.zeitprogramm import OBERFLAECHE

    assert ohne_version(karte_adresse()) == "/eta_heating_ws/oberflaeche/eta-uebersicht-karte.js"
    assert (OBERFLAECHE / "eta-uebersicht-karte.js").is_file()


def test_fenster_der_karte_lassen_die_statusleiste_frei():
    """Lange Fenster schoben am iPhone Titel und X unter Uhrzeit und Akku, dort kommt kein Tippen an."""
    from eta_heating_ws.zeitprogramm import OBERFLAECHE

    karte = (OBERFLAECHE / "eta-uebersicht-karte.js").read_text(encoding="utf-8")
    regel = re.search(r"\.eta-dialog \{[^}]*\}", karte).group()
    for rand in ("top", "bottom"):
        assert f"var(--safe-area-inset-{rand}, env(safe-area-inset-{rand}, 0px))" in regel
    assert "inset: var(--oben) 0 var(--unten)" in regel
    assert "100vh" not in karte, "am Handy ist das mehr als der sichtbare Bereich"


def test_jede_meldung_ohne_stoerung_hat_in_der_karte_eine_erklaerung():
    from eta_heating_ws.api import KEINE_STOERUNG
    from eta_heating_ws.zeitprogramm import OBERFLAECHE

    karte = (OBERFLAECHE / "eta-uebersicht-karte.js").read_text(encoding="utf-8")
    liste = re.search(r"const HINWEISE = \{(.*?)\};", karte).group(1)
    erklaert = dict(re.findall(r'"([^"]+)": "(\w+)"', liste))
    assert set(erklaert) == set(KEINE_STOERUNG)
    for schluessel in erklaert.values():
        assert karte.count(f"{schluessel}: ") == 2, "auf Deutsch und auf Englisch"


VOLLLAST = "sensor.eta_heizung_kessel_volllaststunden"
UNTEN = "sensor.eta_heizung_warmwassertemperatur_unten"


def test_eigene_werte_werden_bereinigt():
    """Höchstens drei je Teil, keine doppelt, nur Entitäten, nur Teile einer Anlage."""
    assert eigene_werte(None) == {}
    assert eigene_werte(["kessel"]) == {}
    assert eigene_werte(
        {
            "kessel": [VOLLLAST, VOLLLAST, "kein name", 7, "sensor.a", "sensor.b", "sensor.c"],
            "fwm": [],
            "garage": [UNTEN],
            "puffer": UNTEN,
        }
    ) == {"kessel": [VOLLLAST, "sensor.a", "sensor.b"], "fwm": []}


def als_admin(admin: bool = True) -> Verbindung:
    verbindung = Verbindung()
    verbindung.user = SimpleNamespace(is_admin=admin)
    return verbindung


async def test_das_zahnrad_der_karte_speichert_die_eigenen_werte_in_der_einrichtung(hass, entry):
    """Sie gelten dann für jede Karte dieser Anlage - neu geladen wird dafür nichts."""
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    entry.options = {"scan_interval": 45}
    [vorher] = await uebersicht(hass)
    assert vorher["eigene"] == {}

    verbindung = als_admin()
    _ws_eigene_werte(
        hass,
        verbindung,
        {
            "id": 5,
            "type": "eta_heating_ws/eigene_werte",
            "eintrag": "testeintrag",
            "werte": {"kessel": [VOLLLAST], "fwm": [UNTEN, UNTEN], "hk1": []},
        },
    )

    erwartet = {"kessel": [VOLLLAST], "fwm": [UNTEN], "hk1": []}
    assert verbindung.ergebnisse == [
        (5, {"eigene": erwartet, "antippen": {}, "kurve": {}, "tippen": {}})
    ]
    assert entry.options == {
        "scan_interval": 45,
        CONF_EIGENE_WERTE: erwartet,
        CONF_EIGENE_ANTIPPEN: {},
        CONF_EIGENE_KURVE: {},
        CONF_BEIM_TIPPEN: {},
    }, "alles andere bleibt"
    assert not getattr(hass.config_entries, "neu_laden_bestellt", 0)
    [nachher] = await uebersicht(hass)
    assert nachher["eigene"] == erwartet
    assert nachher["eigene_antippen"] == {}


def test_erst_beim_antippen_gilt_nur_fuer_gewaehlte_werte():
    """Zurückhalten lässt sich nur, was bei dem Teil auch als eigener Wert gewählt ist."""
    werte = {"kessel": [VOLLLAST, "sensor.a"], "fwm": [UNTEN], "hk1": []}
    assert eigene_antippen(None, werte) == {}
    assert eigene_antippen(["kessel"], werte) == {}
    assert eigene_antippen(
        {
            "kessel": ["sensor.a", "sensor.fremd", VOLLLAST, 7],
            "fwm": UNTEN,
            "hk1": [VOLLLAST],
            "garage": [UNTEN],
        },
        werte,
    ) == {"kessel": [VOLLLAST, "sensor.a"]}, "in der Reihenfolge der Auswahl, leere Teile fehlen"


async def test_das_zahnrad_speichert_je_wert_ob_er_erst_beim_antippen_erscheint(hass, entry):
    """Die Karte bekommt die Wahl mit der Anlage zurück, neu geladen wird dafür nichts."""
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    entry.options = {"scan_interval": 45}

    verbindung = als_admin()
    _ws_eigene_werte(
        hass,
        verbindung,
        {
            "id": 5,
            "type": "eta_heating_ws/eigene_werte",
            "eintrag": "testeintrag",
            "werte": {"kessel": [VOLLLAST, UNTEN], "fwm": [UNTEN]},
            "antippen": {"kessel": [UNTEN, "sensor.nicht_gewaehlt"], "puffer": [VOLLLAST]},
        },
    )

    werte = {"kessel": [VOLLLAST, UNTEN], "fwm": [UNTEN]}
    assert verbindung.ergebnisse == [
        (5, {"eigene": werte, "antippen": {"kessel": [UNTEN]}, "kurve": {}, "tippen": {}})
    ]
    assert entry.options[CONF_EIGENE_ANTIPPEN] == {"kessel": [UNTEN]}
    assert not getattr(hass.config_entries, "neu_laden_bestellt", 0)
    [nachher] = await uebersicht(hass)
    assert nachher["eigene_antippen"] == {"kessel": [UNTEN]}


async def test_eine_aeltere_karte_loescht_die_wahl_beim_antippen_nicht(hass, entry):
    """Eine Karte, die der Browser noch in alter Fassung hält, schickt kein "antippen".

    Die bisherige Wahl bleibt dann für alle Werte, die weiter gewählt
    sind. Was nicht mehr gewählt ist, fällt auch dort weg.
    """
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    entry.options = {
        CONF_EIGENE_WERTE: {"kessel": [VOLLLAST, UNTEN]},
        CONF_EIGENE_ANTIPPEN: {"kessel": [VOLLLAST, UNTEN]},
    }

    verbindung = als_admin()
    _ws_eigene_werte(
        hass,
        verbindung,
        {
            "id": 6,
            "type": "eta_heating_ws/eigene_werte",
            "eintrag": "testeintrag",
            "werte": {"kessel": [UNTEN, "sensor.neu"]},
        },
    )

    assert entry.options[CONF_EIGENE_WERTE] == {"kessel": [UNTEN, "sensor.neu"]}
    assert entry.options[CONF_EIGENE_ANTIPPEN] == {"kessel": [UNTEN]}


async def test_das_zahnrad_speichert_welche_werte_als_kurve_erscheinen(hass, entry):
    """Ein Wert hat genau eine Wahl: steht er als Kurve, nicht zugleich unter "beim Antippen"."""
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    entry.options = {}

    verbindung = als_admin()
    _ws_eigene_werte(
        hass,
        verbindung,
        {
            "id": 7,
            "type": "eta_heating_ws/eigene_werte",
            "eintrag": "testeintrag",
            "werte": {"kessel": [VOLLLAST, UNTEN], "fwm": [UNTEN]},
            "antippen": {"kessel": [VOLLLAST, UNTEN]},
            "kurve": {"kessel": [UNTEN, "sensor.nicht_gewaehlt"], "fwm": [UNTEN]},
        },
    )

    assert verbindung.ergebnisse == [
        (
            7,
            {
                "eigene": {"kessel": [VOLLLAST, UNTEN], "fwm": [UNTEN]},
                "antippen": {"kessel": [VOLLLAST]},
                "kurve": {"kessel": [UNTEN], "fwm": [UNTEN]},
                "tippen": {},
            },
        )
    ]
    assert entry.options[CONF_EIGENE_KURVE] == {"kessel": [UNTEN], "fwm": [UNTEN]}
    [nachher] = await uebersicht(hass)
    assert nachher["eigene_kurve"] == {"kessel": [UNTEN], "fwm": [UNTEN]}
    assert nachher["eigene_antippen"] == {"kessel": [VOLLLAST]}


async def test_eine_aeltere_karte_loescht_die_kurven_nicht(hass, entry):
    """Ohne "kurve" bleibt die bisherige Wahl für alle Werte, die weiter gewählt sind."""
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    entry.options = {
        CONF_EIGENE_WERTE: {"kessel": [VOLLLAST, UNTEN]},
        CONF_EIGENE_KURVE: {"kessel": [VOLLLAST, UNTEN]},
    }

    _ws_eigene_werte(
        hass,
        als_admin(),
        {
            "id": 8,
            "type": "eta_heating_ws/eigene_werte",
            "eintrag": "testeintrag",
            "werte": {"kessel": [UNTEN]},
            "antippen": {"kessel": [UNTEN]},
        },
    )

    assert entry.options[CONF_EIGENE_KURVE] == {"kessel": [UNTEN]}
    assert entry.options[CONF_EIGENE_ANTIPPEN] == {}, "die Kurve geht vor"


KAMERA = "camera.pelletlager"


def tipp_speichern(hass, **angaben):
    verbindung = als_admin()
    _ws_eigene_werte(
        hass,
        verbindung,
        {"id": 5, "type": "eta_heating_ws/eigene_werte", "eintrag": "testeintrag", "werte": {}, **angaben},
    )
    return verbindung.ergebnisse[0][1]["tippen"]


async def test_ein_tipp_auf_das_bild_oeffnet_was_dort_gewaehlt_ist(hass, entry):
    """Zum Beispiel die Kamera im Lager. Ohne Wahl fehlt das Teil, dann öffnet das Bild den Messwert."""
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    assert (await uebersicht(hass))[0]["beim_tippen"] == {}

    assert tipp_speichern(hass, tippen={"lager": KAMERA, "kessel": "light.heizraum"}) == {
        "lager": KAMERA,
        "kessel": "light.heizraum",
    }
    assert (await uebersicht(hass))[0]["beim_tippen"] == entry.options[CONF_BEIM_TIPPEN]

    assert tipp_speichern(hass, tippen={"lager": KAMERA}) == {"lager": KAMERA}
    assert entry.options[CONF_BEIM_TIPPEN] == {"lager": KAMERA}, "die neue Wahl ersetzt die alte"


async def test_eine_aeltere_karte_loescht_die_wahl_fuer_den_tipp_nicht(hass, entry):
    """Der Browser hält nach einem Update manchmal noch die alte Karte. Sie schickt dazu nichts."""
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    entry.options = {CONF_BEIM_TIPPEN: {"lager": KAMERA}}

    assert tipp_speichern(hass) == {"lager": KAMERA}
    assert entry.options[CONF_BEIM_TIPPEN] == {"lager": KAMERA}


def test_beim_tippen_gilt_nur_fuer_teile_und_entitaeten():
    assert beim_tippen(None) == {}
    assert beim_tippen(["lager"]) == {}
    assert beim_tippen(
        {"lager": KAMERA, "hackgutlager": KAMERA, "garage": KAMERA, "kessel": "keine Entität", "hk1": 5, "fwm": None}
    ) == {"lager": KAMERA, "hackgutlager": KAMERA}


async def test_eigene_werte_aendert_nur_ein_administrator(hass, entry):
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)

    with pytest.raises(Unauthorized):
        _ws_eigene_werte(
            hass,
            als_admin(False),
            {"id": 5, "type": "eta_heating_ws/eigene_werte", "eintrag": "testeintrag", "werte": {"kessel": [VOLLLAST]}},
        )

    assert CONF_EIGENE_WERTE not in entry.options


async def test_eigene_werte_einer_unbekannten_anlage_werden_abgelehnt(hass, entry):
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    hass.config_entries.geladen.append(entry)
    verbindung = als_admin()

    _ws_eigene_werte(
        hass,
        verbindung,
        {"id": 5, "type": "eta_heating_ws/eigene_werte", "eintrag": "andere", "werte": {"kessel": [VOLLLAST]}},
    )

    assert verbindung.ergebnisse == []
    assert [(nummer, grund) for nummer, grund, _ in verbindung.fehler] == [(5, "nicht_gefunden")]
    assert CONF_EIGENE_WERTE not in entry.options


def test_der_befehl_nimmt_je_teil_nur_eine_liste_von_namen():
    schema = _ws_eigene_werte._ws_schema

    with pytest.raises(Exception):
        schema({"id": 1, "type": "eta_heating_ws/eigene_werte", "eintrag": "x", "werte": {"kessel": VOLLLAST}})
    assert schema({"id": 1, "type": "eta_heating_ws/eigene_werte", "eintrag": "x", "werte": {"kessel": [VOLLLAST]}})


async def test_offene_karten_erfahren_von_neuen_einstellungen(hass, entry):
    """Gespeichertes unter Konfigurieren steht sofort in der Karte, nicht erst nach Minuten."""
    from homeassistant.config_entries import ConfigEntryState

    verbindung = Verbindung()
    verbindung.subscriptions = {}
    verbindung.nachrichten = []
    verbindung.send_message = verbindung.nachrichten.append
    _ws_aenderungen(hass, verbindung, {"id": 7, "type": "eta_heating_ws/aenderungen"})
    assert [msg_id for msg_id, *_ in verbindung.ergebnisse] == [7]

    assert await eta_heating_ws.async_setup_entry(hass, entry)
    await entry.runtime_data.zeitprogramme_bereit()
    await asyncio.sleep(0)
    assert verbindung.nachrichten == [], "vor dem Ende des Ladens wüsste die Karte noch nichts"
    entry.zustand_setzen(ConfigEntryState.LOADED)
    assert verbindung.nachrichten == [{"id": 7, "type": "event", "event": {}}]
    entry.zustand_setzen(ConfigEntryState.UNLOAD_IN_PROGRESS)
    assert len(verbindung.nachrichten) == 1

    hass.config_entries.geladen.append(entry)
    _ws_eigene_werte(
        hass,
        als_admin(),
        {"id": 8, "type": "eta_heating_ws/eigene_werte", "eintrag": "testeintrag", "werte": {}},
    )
    assert len(verbindung.nachrichten) == 2, "auch die Karten auf den übrigen Geräten"

    verbindung.subscriptions.pop(7)()
    entry.zustand_setzen(ConfigEntryState.LOADED)
    assert len(verbindung.nachrichten) == 2, "eine geschlossene Karte bekommt nichts mehr"


async def test_heizkreis_heisst_in_der_karte_wie_sein_geraet(hass, entry):
    """Umbenannt am Display oder in Home Assistant - dessen Name geht vor, und offene Karten erfahren davon."""
    from types import SimpleNamespace

    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.helpers.device_registry import EVENT_DEVICE_REGISTRY_UPDATED

    hass.session.menu = hass.session.menu.replace('name="HK"', 'name="HK Bernd"')
    entry.data["components"] = ["kessel", "puffer", "hk1", "hk2"]
    entry.data["fub_names"] = {"hk": "HK Bernd"}
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    await entry.runtime_data.zeitprogramme_bereit()
    entry.state = ConfigEntryState.LOADED
    hass.config_entries.geladen.append(entry)

    async def namen():
        [anlage] = await uebersicht(hass)
        return {t["id"]: t.get("bezeichnung") for t in anlage["teile"] if t["art"] == "heizkreis"}

    assert await namen() == {"hk1": "HK Bernd", "hk2": None}

    for kreis, name in (("hk1", None), ("hk2", "Einliegerwohnung")):
        hass.untergeraete[("eta_heating_ws", f"{entry.entry_id}_{kreis}")] = SimpleNamespace(
            id=f"geraet_{kreis}", name_by_user=name
        )
    assert await namen() == {"hk1": "HK Bernd", "hk2": "Einliegerwohnung"}

    verbindung = Verbindung()
    verbindung.subscriptions = {}
    verbindung.nachrichten = []
    verbindung.send_message = verbindung.nachrichten.append
    _ws_aenderungen(hass, verbindung, {"id": 7, "type": "eta_heating_ws/aenderungen"})
    umbenannt = {"action": "update", "device_id": "geraet_hk2", "changes": {"name_by_user": None}}
    hass.melden(EVENT_DEVICE_REGISTRY_UPDATED, umbenannt)
    assert len(verbindung.nachrichten) == 1
    hass.melden(EVENT_DEVICE_REGISTRY_UPDATED, {**umbenannt, "changes": {"area_id": None}})
    hass.melden(EVENT_DEVICE_REGISTRY_UPDATED, {**umbenannt, "device_id": "ein_anderes"})
    hass.melden(EVENT_DEVICE_REGISTRY_UPDATED, {"action": "create", "device_id": "geraet_hk2"})
    assert len(verbindung.nachrichten) == 1


async def test_nach_den_zeitprogrammen_fragt_die_karte_noch_einmal(hass, entry):
    from homeassistant.config_entries import ConfigEntryState

    gemeldet = []
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data.nach_erstpruefung(lambda: gemeldet.append(1))
    await entry.runtime_data.zeitprogramme_bereit()
    await asyncio.sleep(0)
    assert gemeldet == [1]


def test_stoerungen_von_twin_und_waermetauscher_gehoeren_zum_kessel():
    """Beide haben kein eigenes Teil; "Sys" betrifft die ganze Anlage und steht nur oben."""
    namen = {"kessel": "Kessel", "twin": "Twin", "brennwert": "Kessel", "hk2": "Heizung OG"}
    coordinator = SimpleNamespace(
        components=["kessel", "twin", "brennwert", "hk2"], funktionsblock=namen.get
    )
    assert _stoerbloecke(coordinator, "kessel") == ["Kessel", "Twin"]
    assert _stoerbloecke(coordinator, "hk2") == ["Heizung OG"]
    assert _stoerbloecke(coordinator, "fremderzeuger") == []
