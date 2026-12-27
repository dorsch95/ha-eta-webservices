"""Liest für "Anlage melden" alles, was die Heizung über ihr Menü hergibt.

Die Integration kennt nur einen kleinen Teil der Menüpunkte. Damit sich
auch die übrigen einbauen lassen, enthält eine Meldung jeden Wert mit
Einheit, dazu die möglichen Zustände, die Grenzen und ob er sich
beschreiben lässt. Wie tools/eta_bericht.py liest das Modul nur, es
schreibt nichts.

Gelesen wird das ganze Menü mit allen Einstellungen und Zeiten, auch der
Block Diagnose, den die Integration sonst nirgends zeigt
(weitere_werte.VERBORGEN). Das Fenster der Karte sagt es und zeigt jeden
Wert, bevor jemand zustimmt. Nur Zugangsdaten blieben weg, falls eine
Heizung welche im Menü führte.

Eine Anlage hat etwa tausend Menüpunkte, und fast jeder braucht zwei
Anfragen. Gelesen wird deshalb nur auf Knopfdruck, wenige auf einmal,
damit die laufende Abfrage weitergeht, und mit einer Meldung über den
Fortschritt.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Callable

from .api import ETAAntwortError, ETAApiClient, ETAApiError, _as_list

GLEICHZEITIG = 3
"""So viele Menüpunkte werden zugleich gelesen - weniger als die Heizung verträgt, siehe const.MAX_PARALLEL_REQUESTS."""

AUSFAELLE = 12
"""Nach so vielen Ausfällen in Folge gilt die Heizung als nicht erreichbar, das Lesen endet."""

FRIST = 900
"""So viele Sekunden darf das Lesen höchstens dauern."""

ZUGANGSDATEN = re.compile(r"passwor[dt]|kennwort|\bpin\b|zugangscode", re.IGNORECASE)
"""Menüpunkte mit einem solchen Namen bleiben weg. In den bekannten Menüs kommt keiner vor."""

WIE_MONTAG = {"Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"}
"""An diesen Tagen eines Zeitprogramms gilt die Beschreibung vom Montag, gelesen wird nur der Wert."""


def menuepunkte(menue: Any) -> dict[str, bool]:
    """Die Adressen aller Menüpunkte in der Reihenfolge des Menüs, und ob ihre Beschreibung dazugehört."""
    knoten = menue
    for name in ("eta", "menu", "fub"):
        knoten = knoten.get(name) if isinstance(knoten, dict) else None
    adressen: dict[str, bool] = {}

    def ablaufen(eltern: dict, beschreiben: bool) -> None:
        for kind in _as_list(eltern.get("object")):
            if not isinstance(kind, dict):
                continue
            name, uri = (kind.get("@name") or "").strip(), kind.get("@uri")
            if ZUGANGSDATEN.search(name):
                continue
            mit = beschreiben and name not in WIE_MONTAG
            if uri:
                adressen.setdefault(uri, mit)
            ablaufen(kind, mit)

    for fub in _as_list(knoten):
        if isinstance(fub, dict):
            ablaufen(fub, True)
    return adressen


def _beschreibung(varinfo: dict[str, Any], worte: list[dict[str, str]]) -> dict[str, Any]:
    """Das Wesentliche aus /user/varinfo.

    Viele Menüpunkte kennen dieselben Zustände. Jede Liste steht deshalb
    nur einmal in worte, der Menüpunkt nennt ihre Stelle.
    """
    ergebnis: dict[str, Any] = {}
    if varinfo.get("writable"):
        ergebnis["schreibbar"] = True
    if varinfo.get("raw_values"):
        if varinfo["raw_values"] not in worte:
            worte.append(varinfo["raw_values"])
        ergebnis["worte"] = worte.index(varinfo["raw_values"])
    for name, quelle in (("min", "min_roh"), ("max", "max_roh")):
        if varinfo.get(quelle) is not None:
            ergebnis[name] = varinfo[quelle]
    return ergebnis


async def async_alles_lesen(
    client: ETAApiClient,
    menue: Any,
    mit_beschreibung: bool,
    fortschritt: Callable[[int, int], None],
) -> dict[str, Any]:
    """Liest alle Menüpunkte und gibt "werte", "worte" und "vollstaendig" zurück.

    werte: je Adresse der Wert, wie ihn die Anlage schickt, siehe
    ETAApiClient.async_get_rohwert, und seine Beschreibung. Überschriften
    ohne Wert fehlen. mit_beschreibung ist False bei Anlagen, die
    /user/varinfo nicht kennen. vollstaendig ist False, wenn das Lesen
    vorher endete, weil die Heizung nicht mehr antwortete oder FRIST um
    war. Was bis dahin gelesen ist, bleibt.
    """
    offen = menuepunkte(menue)
    gesamt, gelesen, ausfaelle = len(offen), 0, 0
    ende = time.monotonic() + FRIST
    werte: dict[str, dict[str, Any]] = {}
    worte: list[dict[str, str]] = []
    reihe = iter(offen.items())

    async def lesen() -> None:
        nonlocal gelesen, ausfaelle
        for uri, beschreiben in reihe:
            if ausfaelle >= AUSFAELLE or time.monotonic() > ende:
                return
            try:
                wert: dict[str, Any] = await client.async_get_rohwert(uri)
                ausfaelle = 0
                if mit_beschreibung and beschreiben:
                    wert |= _beschreibung(await client.async_get_varinfo(uri) or {}, worte)
                werte[uri] = wert
            except ETAAntwortError:
                ausfaelle = 0
            except ETAApiError:
                ausfaelle += 1
                continue
            gelesen += 1
            fortschritt(gelesen, gesamt)

    await asyncio.gather(*(lesen() for _ in range(GLEICHZEITIG)))
    return {
        "werte": {uri: werte[uri] for uri in offen if uri in werte},
        "worte": worte,
        "vollstaendig": gelesen == gesamt,
    }
