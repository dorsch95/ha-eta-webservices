"""Prüft die mitgelieferten Blueprints mit dem Schema von Home Assistant.

Ein Blueprint fällt sonst erst beim Nutzer auf: Home Assistant lehnt ihn
beim Importieren ab, und zwar ohne dass jemand von uns es merkt.
"""

from __future__ import annotations

import pathlib

import pytest
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.util.yaml import loader as ha_yaml

ORDNER = pathlib.Path(__file__).parent.parent / "blueprints" / "automation" / "eta_webservices"
"""Der Ordner behält den alten Namen der Integration.

Importierte Blueprints merken sich ihre Adresse (source_url). Bliebe der
Ordner nicht, liefe „Erneut importieren“ nach dem Umbenennen ins Leere.
"""
DATEIEN = sorted(ORDNER.glob("*.yaml"))


def laden(pfad: pathlib.Path) -> Blueprint:
    return Blueprint(
        ha_yaml.load_yaml(str(pfad)),
        expected_domain="automation",
        path=str(pfad),
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )


def test_es_gibt_blueprints():
    assert DATEIEN


@pytest.mark.parametrize("pfad", DATEIEN, ids=lambda p: p.name)
def test_blueprint_ist_gueltig(pfad):
    bp = laden(pfad)
    assert bp.name
    assert bp.metadata["description"]
    assert bp.inputs


@pytest.mark.parametrize("pfad", DATEIEN, ids=lambda p: p.name)
def test_quellverweis_zeigt_auf_diese_datei(pfad):
    bp = laden(pfad)
    assert bp.metadata["source_url"].endswith(pfad.name)


@pytest.mark.parametrize("pfad", DATEIEN, ids=lambda p: p.name)
def test_eingaben_lassen_sich_einsetzen(pfad):
    """Erst beim Einsetzen zeigt sich, ob jedes !input auch deklariert ist."""
    bp = laden(pfad)
    beispiele = {
        "stoerungsmelder": "binary_sensor.eta_heizung_storung",
        "erinnerung": "binary_sensor.eta_heizung_aschebox_leeren",
        "vorratsmelder": "binary_sensor.eta_heizung_pelletvorrat_niedrig",
        "betriebsart": "select.eta_heizung_heizkreis_1_betriebsart",
        "fenster": ["binary_sensor.fenster_kueche"],
        "aktion": [{"action": "persistent_notification.create", "data": {"message": "x"}}],
        "wartezeit": {"minutes": 5},
        "offen_seit": {"minutes": 1},
        "zurueck_auf": "automatik",
        "sperre": "switch.eta_heizung_kessel_sperren",
        "waermequelle": "input_boolean.kaminofen",
        "sperren_nach": {"minutes": 1},
        "freigeben_nach": {"minutes": 5},
        "verbindung": "binary_sensor.eta_heizung_verbindung",
        "weg": [{"action": "persistent_notification.create", "data": {"message": "weg"}}],
        "zurueck": [{"action": "persistent_notification.create", "data": {"message": "da"}}],
    }
    eingaben = {name: beispiele[name] for name in bp.inputs}
    ergebnis = BlueprintInputs(
        bp, {"use_blueprint": {"path": pfad.name, "input": eingaben}}
    ).async_substitute()

    assert "blueprint" not in ergebnis
    assert ergebnis.get("triggers") or ergebnis.get("trigger")
    assert ergebnis.get("actions") or ergebnis.get("action")


@pytest.mark.parametrize("pfad", DATEIEN, ids=lambda p: p.name)
def test_readme_bietet_den_import_mit_einem_klick(pfad):
    """Jeder Blueprint hat im README einen Import-Knopf auf genau diese Datei."""
    from urllib.parse import quote

    readme = (ORDNER.parents[2] / "README.md").read_text(encoding="utf-8")
    ziel = laden(pfad).metadata["source_url"]
    assert "blueprint_import/?blueprint_url=" + quote(ziel, safe="") in readme


def test_kesselsperre_schreibt_nur_bei_bedarf_und_holt_nach():
    """Der Blueprint zum Sperren des Kessels schont die Anlage und vergisst nichts.

    Geschaltet wird nur, wenn der Schalter anders steht als verlangt - sonst
    bekäme die Anlage bei jedem Neustart von Home Assistant einen
    Schaltbefehl. War die Heizung nicht erreichbar, als die Wärmequelle
    ausging, bliebe der Kessel sonst aus - deshalb löst auch die Rückkehr
    des Schalters aus.
    """
    roh = ha_yaml.load_yaml(str(ORDNER / "kessel_sperren.yaml"))

    rueckkehr = [
        t for t in roh["triggers"] if t.get("not_from") == ["on", "off"] and t.get("to") == ["on", "off"]
    ]
    assert len(rueckkehr) == 1
    assert any(t.get("trigger") == "homeassistant" and t.get("event") == "start" for t in roh["triggers"])

    faelle = roh["actions"][0]["choose"]
    bedingung = {
        fall["sequence"][0]["action"]: fall["conditions"][0]["value_template"] for fall in faelle
    }
    assert "is_state(waermequelle, 'on') and is_state(sperre, 'off')" in bedingung["switch.turn_on"]
    assert "is_state(waermequelle, 'off') and is_state(sperre, 'on')" in bedingung["switch.turn_off"]


def test_wieder_da_nur_nach_der_meldung_weg():
    """Ein kurzer Aussetzer bleibt still - auch beim Zurückkommen.

    Die Nachricht "wieder da" kommt nur, wenn die Heizung mindestens die
    Wartezeit weg war, also vorher "fehlt" gemeldet wurde. Danach wartet
    sie kurz, damit Kessel und Störung schon wieder Werte haben.
    """
    roh = ha_yaml.load_yaml(str(ORDNER / "heizung_erreichbar.yaml"))

    ausloeser = {t["id"]: t for t in roh["triggers"]}
    assert ausloeser["weg"]["to"] == ["off", "unavailable"], "fehlt sie schon beim Start, ist sie nicht verfügbar"
    assert "for" in ausloeser["weg"]
    assert (ausloeser["zurueck"]["from"], ausloeser["zurueck"]["to"]) == (["off", "unavailable"], "on")

    faelle = roh["actions"][0]["choose"]
    zurueck = next(f for f in faelle if "zurueck" in f["conditions"])
    assert "weg_sekunden | int >= warte_sekunden | int" in zurueck["conditions"]
    assert "delay" in zurueck["sequence"][0]


def test_offenes_fenster_senkt_auch_beim_heizen_bis_zur_absenkzeit():
    """Aus und Absenken bleiben unberührt, jedes Heizen wird abgesenkt."""
    text = (ORDNER / "heizkreis_absenken.yaml").read_text(encoding="utf-8")
    assert "in ['automatik', 'heizen', 'heizen_bis_absenkzeit']" in text


def _stoerung(meldung: str, block: str = "Kessel") -> dict:
    return {"funktionsblock": block, "meldung": meldung, "hinweis": f"Hinweis zu {meldung}", "zeit": ""}


@pytest.mark.parametrize(
    ("vorher", "nachher", "neu"),
    [
        (("off", []), ("on", ["A"]), "A"),
        (("on", ["A"]), ("on", ["A", "B"]), "B"),
        (("on", ["A"]), ("on", ["B"]), "B"),
        (("on", ["A", "B"]), ("on", ["A"]), None),
        (("on", ["Druck 0,85 bar"]), ("on", ["Druck 0,40 bar"]), None),
        (("on", ["Fühler 1"]), ("on", ["Fühler 2"]), "Fühler 2"),
        (("on", ["Durchfluss 3 l/min"]), ("on", ["Durchfluss 12 l/min"]), None),
        (("on", ["Zone 1 Vorlauf"]), ("on", ["Zone 2 Vorlauf"]), "Zone 2 Vorlauf"),
        (("off", [], ["A"]), ("on", ["A"]), None),
        (("off", [], ["A"]), ("on", ["B"], ["A"]), "B"),
        (("on", ["A"]), ("off", [], ["A"]), None),
        (("unavailable", None), ("on", ["A"]), None),
        (None, ("on", ["A"]), None),
    ],
)
async def test_stoerung_melden_nennt_nur_was_neu_ist(tmp_path, vorher, nachher, neu):
    """Auch die zweite Störung meldet sich, während die erste noch ansteht - eine quittierte nicht noch einmal."""
    from homeassistant.core import HomeAssistant, State
    from homeassistant.helpers import config_validation as cv
    from homeassistant.helpers.template import Template

    def stand(angaben) -> State | None:
        if angaben is None:
            return None
        zustand, fehler, *quittiert = angaben
        attribute = {} if fehler is None else {
            "fehler": [_stoerung(m) for m in fehler],
            "quittiert": [_stoerung(m) for m in (quittiert or [[]])[0]],
        }
        return State("binary_sensor.eta", zustand, attribute)

    hass = HomeAssistant(str(tmp_path))
    vorlage = laden(ORDNER / "stoerung_melden.yaml")
    eingesetzt = BlueprintInputs(
        vorlage,
        {"use_blueprint": {"path": "x", "input": {"stoerungsmelder": "binary_sensor.eta", "aktion": []}}},
    ).async_substitute()
    ausloeser = {"trigger": {"platform": "state", "from_state": stand(vorher), "to_state": stand(nachher)}}
    werte = cv.SCRIPT_VARIABLES_SCHEMA(eingesetzt["variables"]).async_render(hass, ausloeser)
    bedingung = str(eingesetzt["conditions"][0]["value_template"])
    bedingung = getattr(eingesetzt["conditions"][0]["value_template"], "template", bedingung)

    assert Template(bedingung, hass).async_render(werte) is (neu is not None)
    if neu is not None:
        assert (werte["meldung"], werte["hinweis"]) == (neu, f"Hinweis zu {neu}")
    await hass.async_stop(force=True)


def test_blueprint_und_integration_erkennen_messwerte_gleich():
    """Sonst meldete der Blueprint eine quittierte Störung bei jedem neuen Messwert noch einmal."""
    import re

    from eta_heating_ws.quittierung import _MESSWERT

    text = (ORDNER / "stoerung_melden.yaml").read_text(encoding="utf-8")
    muster = re.search(r"set messwert = '([^']+)'", text)[1]
    for alt, neu in (("[0-9A-Za-z_]", r"\w"), ("[0-9]", r"\d"), (" *", r"\s*")):
        muster = muster.replace(alt, neu)
    assert muster == _MESSWERT.pattern
