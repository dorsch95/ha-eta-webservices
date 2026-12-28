"""Prüft, dass alle Übersetzungsdateien dieselben Schlüssel haben."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "eta_heating_ws"
STRINGS = COMPONENT / "strings.json"
TRANSLATIONS = sorted((COMPONENT / "translations").glob("*.json"))


def flatten(data, prefix=""):
    keys = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys |= flatten(value, path)
        else:
            keys.add(path)
    return keys


def test_es_gibt_uebersetzungen():
    assert TRANSLATIONS, "keine Übersetzungsdateien gefunden"
    assert {p.name for p in TRANSLATIONS} >= {"de.json", "en.json"}


@pytest.mark.parametrize("path", TRANSLATIONS, ids=lambda p: p.name)
def test_uebersetzung_deckt_alle_schluessel_ab(path):
    erwartet = flatten(json.loads(STRINGS.read_text(encoding="utf-8")))
    vorhanden = flatten(json.loads(path.read_text(encoding="utf-8")))
    assert erwartet == vorhanden


@pytest.mark.parametrize("path", TRANSLATIONS, ids=lambda p: p.name)
def test_keine_leeren_texte(path):
    data = json.loads(path.read_text(encoding="utf-8"))

    def walk(node):
        for value in node.values():
            if isinstance(value, dict):
                walk(value)
            else:
                assert isinstance(value, str) and value.strip()

    walk(data)


def test_jedes_teil_zum_auswaehlen_ist_uebersetzt():
    from eta_heating_ws.bloecke import ALLE_TEILE, KEINS

    for pfad in TRANSLATIONS:
        namen = json.loads(pfad.read_text(encoding="utf-8"))["selector"]["anlagenteil"]["options"]
        assert set(namen) == {KEINS, *ALLE_TEILE}, pfad.name
        assert len(set(namen.values())) == len(namen), "sonst sind zwei Teile nicht zu unterscheiden"


def test_die_einrichtung_beschriftet_ihre_einstellungen_wie_konfigurieren():
    """Dieselben Felder stehen an zwei Stellen - mit denselben Worten.

    Die Austragung in Echtzeit gibt es nur unter Konfigurieren: Beim
    Einrichten ist noch nicht bekannt, ob es ein Hackgutkessel ist.
    """
    for pfad in TRANSLATIONS:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        bereiche = daten["config"]["step"]["anlage"]["sections"]
        for abschnitt in ("abfrage", "pellets"):
            schritt = {
                name: {k: v for k, v in text.items() if k != "hackgut_echtzeit"}
                if isinstance(text, dict)
                else text
                for name, text in daten["options"]["step"][abschnitt].items()
            }
            assert bereiche[abschnitt] == {
                "name" if feld == "title" else feld: text for feld, text in schritt.items()
            }, (pfad.name, abschnitt)


def test_jede_entitaet_ist_in_allen_sprachen_benannt():
    from eta_heating_ws.const import SENSORS

    schluessel = {info["translation_key"] for info in SENSORS.values()}
    for pfad in TRANSLATIONS:
        namen = json.loads(pfad.read_text(encoding="utf-8"))["entity"]["sensor"]
        assert schluessel <= set(namen), pfad.name


@pytest.mark.parametrize("path", [STRINGS, *TRANSLATIONS], ids=lambda p: p.name)
def test_uebersetzungsschluessel_sind_gueltig(path):
    """Home Assistant lässt nur [a-z0-9-_] als Schlüssel zu.

    hassfest weist Umlaute und Großbuchstaben zurück. Der interne
    Sensorschlüssel darf davon abweichen (er steckt in der unique_id und
    lässt sich nicht mehr ändern), der Übersetzungsschlüssel nicht.
    """
    import re

    daten = json.loads(path.read_text(encoding="utf-8"))
    for bereich, eintraege in daten.get("entity", {}).items():
        for schluessel in eintraege:
            assert re.fullmatch(r"[a-z0-9][a-z0-9\-_]*[a-z0-9]", schluessel), (
                f"{bereich}.{schluessel}"
            )


def test_sensoren_verweisen_auf_gueltige_uebersetzungsschluessel():
    import re

    from eta_heating_ws.const import SENSORS, puffer_fuehler_info

    schluessel = [info["translation_key"] for info in SENSORS.values()]
    schluessel += [puffer_fuehler_info(i, False)["translation_key"] for i in range(1, 10)]
    for eintrag in schluessel:
        assert re.fullmatch(r"[a-z0-9][a-z0-9\-_]*[a-z0-9]", eintrag), eintrag


def test_jeder_tabellenschluessel_hat_seinen_suchpfad():
    """Die Schlüssel der Tabellen und der Suche müssen deckungsgleich sein.

    Ein Sensor ohne Suchpfad bekäme nie eine URI, ein Suchpfad ohne Sensor
    liefe ins Leere. Der Test fängt außerdem eine Tücke von Python ab: Zwei
    direkt aufeinanderfolgende Zeichenketten werden stillschweigend
    verkettet. Ein Beschreibungstext, der versehentlich vor einem Schlüssel
    landet, verschmilzt deshalb mit ihm - der Eintrag verschwindet lautlos,
    ohne Syntaxfehler und ohne dass sich die Anzahl der Einträge ändert.
    """
    from eta_heating_ws.const import (
        PARTIKEL_BEIWERTE,
        PUFFER_SPEICHER,
        SELECTS,
        SENSORS,
        SWITCHES,
        ZAHLEN,
    )
    from eta_heating_ws.uri_discovery import (
        BETRIEBSART_ROLES,
        DISCOVERY_PATHS,
        MERKMALE,
        PUMPEN,
        SWITCH_ROLES,
        TWIN_PLAN,
    )

    mitgelesen = {f"partikelabscheider_{art}" for art in PARTIKEL_BEIWERTE} | set(MERKMALE)
    assert set(SENSORS) | mitgelesen == set(DISCOVERY_PATHS) | set(PUMPEN)
    assert not mitgelesen & set(SENSORS), "Beiwerte stehen als Attribute an der Leistung, nicht als Sensoren"
    volumen = {f"{k}_volumen" for k in PUFFER_SPEICHER}
    assert {zahl["quelle"] for zahl in ZAHLEN.values() if zahl.get("puffer")} == volumen
    assert set(SWITCHES) - {"twin_schalter"} == set(SWITCH_ROLES), "den des Pelletbrenners führt TWIN_PLAN"
    assert "twin_schalter" in TWIN_PLAN
    assert set(SELECTS) == set(BETRIEBSART_ROLES)
