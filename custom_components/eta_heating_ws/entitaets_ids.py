"""Entitäts-IDs, die in jeder Spracheinstellung gleich lauten.

Home Assistant bildet die ID einer neuen Entität aus ihrem übersetzten
Namen. Bei englischer Spracheinstellung hieße die Kesseltemperatur
sensor.eta_heizung_boiler_temperature statt
sensor.eta_heizung_kesseltemperatur - und das README, die Blueprints und
jede geteilte Automatisierung zeigten ins Leere. Deshalb schlägt die
Integration für jede Entität eine feste ID vor. Der angezeigte Name
bleibt übersetzt.

Die IDs stehen in entitaets_ids.json, je Plattform und
Übersetzungsschlüssel. Sie sind so gebildet, wie eine deutschsprachige
Installation sie bis 0.32 aus den Namen bekam: "ETA Heizung" und der
Name samt Teil der Anlage, etwa "Heizkreis 2 Vorlauftemperatur". Seit
jedes Teil ein eigenes Untergerät ist, trägt der Name das Teil nicht
mehr - die ID behält es. Eine neue Entität bekommt dort eine neue Zeile.

Bereits eingerichtete Entitäten behalten ihre ID; der Vorschlag gilt nur
beim ersten Anlegen.
"""

from __future__ import annotations

import json
from pathlib import Path

IDS = Path(__file__).with_name("entitaets_ids.json")

type Ids = dict[str, dict[str, str]]
"""Feste Entitäts-ID je Plattform und Übersetzungsschlüssel."""


def feste_ids() -> Ids:
    """Liest die festen Entitäts-IDs. Dateizugriff - im Executor aufrufen."""
    return json.loads(IDS.read_text(encoding="utf-8"))


def feste_entity_id(ids: Ids, plattform: str, translation_key: str | None) -> str | None:
    """Die feste ID dieser Entität, oder None, wenn sie keine hat."""
    return ids.get(plattform, {}).get(translation_key or "")


def ids_vorschlagen(ids: Ids, plattform: str, entitaeten) -> None:
    """Setzt bei jeder Entität die sprachunabhängige ID als Vorschlag."""
    for entitaet in entitaeten:
        vorschlag = feste_entity_id(ids, plattform, entitaet.translation_key)
        if vorschlag:
            entitaet.entity_id = vorschlag
