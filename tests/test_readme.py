"""Prüft das README gegen die echte Integration.

Das README ist Teil des Produkts: Nennt es Entitäten, Grenzwerte oder
Komponenten, die es so nicht gibt, sucht der Nutzer vergeblich. Deshalb
wird es hier gegen die tatsächlich erzeugten Entitäten, die Übersetzungen
und die Werte im Code geprüft.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from eta_heating_ws.const import (
    COMPONENTS,
    EXTERNE_ANFORDERUNGEN,
    FERNLEITUNGEN,
    HEIZKREISE,
    PUFFER_SPEICHER,
    WARMWASSER_SPEICHER,
)

WURZEL = Path(__file__).resolve().parents[1]
README = WURZEL / "README.md"


def yaml_bloecke():
    text = README.read_text(encoding="utf-8")
    return [yaml.safe_load(b) for b in re.findall(r"```yaml\n(.*?)```", text, re.DOTALL)]


def test_alle_yaml_bloecke_im_readme_sind_gueltig():
    assert yaml_bloecke()


ABSICHTLICHE_BEISPIELE = {
    "sensor.eta_heizung_boiler_temperature",
}
"""Erwähnungen, die absichtlich keiner echten Entität entsprechen.

Hier steht nur das englische Beispiel aus dem Sprachhinweis. Namen, die
auf einen Unterstrich enden, sind im Fließtext als Präfix gemeint
(z.B. "sensor.eta_heizung_puffer_fuhler_") und werden ohnehin übergangen.
"""


def readme_text() -> str:
    return README.read_text(encoding="utf-8")


def test_jede_genannte_entitaet_kann_entstehen():
    """Jede Entitäts-Erwähnung im README muss einer echten Entität entsprechen.

    Betrifft Tabellen und Fließtext - ein Tippfehler in einer Anleitung
    kostet den Nutzer genauso viel Zeit wie einer im Code.
    """
    import re

    from eta_heating_ws.entitaets_ids import feste_ids

    ids = feste_ids()
    moeglich = {entity_id for eintraege in ids.values() for entity_id in eintraege.values()}
    genannt = set(
        re.findall(
            r"\b(?:binary_sensor|sensor|switch|select)\.eta_heizung_[a-z0-9_]+",
            readme_text(),
        )
    )

    genannt = {name for name in genannt if not name.endswith("_")}
    unbekannt = sorted(
        genannt - (moeglich - nur_intern(ids)) - ABSICHTLICHE_BEISPIELE
    )
    assert not unbekannt, f"README nennt Entitäten, die nicht entstehen: {unbekannt}"


def weitere_speicher() -> set[str]:
    """Pufferspeicher, Warmwasser, Heizkreise und Fernleitungen ab Nummer 3, externe Anforderungen ab Nummer 2.

    Das README beschreibt die Nummer 2 ausführlich und nennt, bis zu
    welcher Nummer es so weitergeht ("Pufferspeicher 2 bis 8") - sechs
    weitere gleichlautende Blöcke je Tabelle läse niemand. Dass diese
    Angabe stimmt, prüft test_readme_nennt_die_hoechste_nummer.
    """
    komponenten = [
        *list(PUFFER_SPEICHER)[2:], *list(WARMWASSER_SPEICHER)[2:], *HEIZKREISE[2:], *list(FERNLEITUNGEN)[2:],
        *list(EXTERNE_ANFORDERUNGEN)[1:],
    ]
    return {*komponenten, *(rolle for k in komponenten for rolle in COMPONENTS[k]["roles"])}


def weitere_netzteile() -> set[str]:
    """Die Sensoren der Netzteile ab dem dritten am Partikelabscheider.

    Das README führt das erste und das zweite Netzteil auf und nennt, wie
    es weitergeht - fünf weitere gleichlautende Blöcke läse niemand.
    """
    from eta_heating_ws.const import PARTIKEL_NETZTEILE, PARTIKEL_WERTE

    return {
        f"partikelabscheider{anhang}_{art}"
        for anhang in list(PARTIKEL_NETZTEILE)[2:]
        for art, *_ in PARTIKEL_WERTE
    }


def test_readme_nennt_die_weiteren_netzteile():
    text = readme_text()
    assert "`_netzteil_3_` bis `_netzteil_6_` und `_netzteil_rechts_`" in text
    assert len(weitere_netzteile()) == 15


def test_readme_nennt_die_hoechste_nummer():
    text = readme_text()
    assert f"Pufferspeicher 2 bis {len(PUFFER_SPEICHER)}" in text
    assert f"Warmwasser 2 bis {len(WARMWASSER_SPEICHER)}" in text
    assert f"Heizkreis 2 bis {len(HEIZKREISE)}" in text
    assert f"Fernleitung 2 bis {len(FERNLEITUNGEN)}" in text
    assert f"(die weiteren bis Nummer {len(EXTERNE_ANFORDERUNGEN)} heißen genauso" in text


def test_jede_komponente_ist_beschrieben():
    text = readme_text()
    for key, info in COMPONENTS.items():
        if key in weitere_speicher():
            continue
        assert info["name"] in text or key in text, key


def test_genannte_grenzwerte_stimmen_mit_dem_code_ueberein():
    """Zahlen im Fließtext veralten still - hier fallen sie auf."""
    import json
    from pathlib import Path

    from eta_heating_ws.const import (
        DEFAULT_PELLET_KWH_PER_KG,
        DEFAULT_SCAN_INTERVAL,
        MAX_SCAN_INTERVAL,
        MIN_SCAN_INTERVAL,
        PUFFER_FUEHLER_MAX,
    )

    text = readme_text()
    hacs = json.loads(
        (Path(__file__).resolve().parents[1] / "hacs.json").read_text(encoding="utf-8")
    )

    erwartet = {
        f"{DEFAULT_SCAN_INTERVAL} Sekunden": "Standard-Abfrageintervall",
        f"{MIN_SCAN_INTERVAL} bis {MAX_SCAN_INTERVAL}": "Intervallgrenzen",
        str(DEFAULT_PELLET_KWH_PER_KG).replace(".", ","): "Standard-Heizwert",
        f"3 bis {PUFFER_FUEHLER_MAX}": "Pufferfühler-Spanne",
        hacs["homeassistant"].rsplit(".", 1)[0]: "Mindestversion von Home Assistant",
    }
    for wert, label in erwartet.items():
        assert wert in text, f"{label}: '{wert}' fehlt im README"


def test_fub_standardnamen_stehen_in_der_tabelle():
    from eta_heating_ws.const import FUB_ROLE_DEFAULT_NAMES

    text = readme_text()
    for rolle, namen in FUB_ROLE_DEFAULT_NAMES.items():
        if rolle in weitere_speicher():
            continue
        assert any(f"`{name}`" in text for name in namen), rolle


def nur_intern(ids: dict) -> set[str]:
    """Entitäten, die zwar einen Namen haben, aber nie entstehen.

    Die Ein/Aus-Tasten der Heizkreise werden gesucht und geprüft, weil die
    Betriebsart-Auswahl sie zum Schalten auf "Aus" braucht. Eine eigene
    Entität ergeben sie nicht - deshalb darf das README sie auch nicht
    nennen.
    """
    from eta_heating_ws.const import SWITCHES

    return {
        ids["switch"][info["translation_key"]]
        for info in SWITCHES.values()
        if info.get("nur_fuer_auswahl")
    }


def entitaetstabelle() -> list[str]:
    """Die Zeilen, die die Entitätsübersicht im README enthalten muss."""
    import json

    from eta_heating_ws.const import RAEUME, SELECTS, SENSORS, SWITCHES
    from eta_heating_ws.entitaets_ids import feste_ids

    from .conftest import UEBERSETZUNGEN

    namen = json.loads(
        (UEBERSETZUNGEN / "de.json").read_text(encoding="utf-8")
    )["entity"]
    ids = feste_ids()

    def zeile(bereich, key, einheit):
        name = namen[bereich][key]["name"]
        return f"| `{ids[bereich][key]}` | {name} | {einheit} |"

    zeilen = [
        zeile(
            "sensor",
            info["translation_key"],
            info.get("suggested_unit")
            or info.get("default_unit")
            or ("von der Anlage" if info.get("einheit_der_anlage") else None)
            or ("Text" if info.get("is_string") else "–"),
        )
        for key, info in SENSORS.items()
        if info["component"] not in weitere_speicher() | set(list(RAEUME)[1:]) and key not in weitere_netzteile()
    ]
    zeilen += [
        zeile("switch", i["translation_key"], "Schalter")
        for i in SWITCHES.values()
        if not i.get("nur_fuer_auswahl") and i["component"] not in weitere_speicher()
    ]
    zeilen += [
        zeile("select", i["translation_key"], "Auswahl")
        for i in SELECTS.values()
        if i["component"] not in weitere_speicher()
    ]
    return zeilen


def test_entitaetsuebersicht_ist_vollstaendig():
    """Jede Entität muss in der Übersicht des README stehen.

    Sonst beschreibt die Anleitung eine Integration, die es so nicht
    mehr gibt.
    """
    text = readme_text()
    fehlend = [zeile for zeile in entitaetstabelle() if zeile not in text]
    assert not fehlend, f"Nicht in der README-Übersicht: {fehlend}"


def test_name_ist_ueberall_derselbe():
    """manifest.json, hacs.json und README müssen denselben Namen nennen.

    Der Name steht an drei Stellen und wird an einer vierten - im README -
    dem Nutzer als Suchbegriff und als Menüpfad genannt. Läuft das
    auseinander, sucht er in HACS nach etwas, das dort anders heißt.
    """
    import json
    from pathlib import Path

    wurzel = Path(__file__).resolve().parents[1]
    manifest = json.loads(
        (wurzel / "custom_components" / "eta_heating_ws" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    hacs = json.loads((wurzel / "hacs.json").read_text(encoding="utf-8"))

    name = manifest["name"]
    assert hacs["name"] == name, "hacs.json nennt einen anderen Namen"

    text = readme_text()
    assert text.splitlines()[0].startswith(f"# {name}"), "README-Titel weicht ab"
    assert f"nach **{name}** suchen" in text, "README nennt einen anderen Suchbegriff"


def test_domain_und_geraetename_sind_unveraendert():
    """Beide stecken in bestehenden Installationen und dürfen nicht wandern.

    Die Domain steht in jedem Config Entry und in jeder unique_id, der
    Gerätename bestimmt die Entity-IDs (sensor.eta_heizung_...). Eine
    Umbenennung hier nimmt allen Nutzern ihre Historie, ihre Dashboards
    und ihre Automatisierungen. Der eine Wechsel von eta_webservices zu
    eta_heating_ws in 0.26 (Namensgleichheit mit einer anderen
    ETA-Integration) geht nur mit der Übernahme in uebernahme.py.
    """
    import json
    from pathlib import Path

    from eta_heating_ws.const import DOMAIN

    wurzel = Path(__file__).resolve().parents[1]
    manifest = json.loads(
        (wurzel / "custom_components" / "eta_heating_ws" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )

    assert DOMAIN == "eta_heating_ws"
    assert manifest["domain"] == "eta_heating_ws"

    koordinator = (
        wurzel / "custom_components" / "eta_heating_ws" / "coordinator.py"
    ).read_text(encoding="utf-8")
    assert 'name="ETA Heizung",' in koordinator

