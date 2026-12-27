"""Liest für "Anlage melden" alles, was die Heizung über ihr Menü hergibt.

Die Integration kennt nur einen kleinen Teil der Menüpunkte. Damit sich
auch die übrigen einbauen lassen, enthält eine Meldung jeden Wert mit
Einheit, bei Zuständen auch die übrigen möglichen, und zu allem, was die
Integration stellen kann, die Grenzen. Wie tools/eta_bericht.py liest das Modul nur, es
schreibt nichts.

Gelesen wird das ganze Menü mit allen Einstellungen und Zeiten, auch der
Block Diagnose, den die Integration sonst nirgends zeigt
(weitere_werte.VERBORGEN). Das Fenster der Karte sagt es und zeigt jeden
Wert, bevor jemand zustimmt. Nur Zugangsdaten blieben weg, falls eine
Heizung welche im Menü führte.

Eine Anlage hat etwa tausend Menüpunkte. Gelesen wird deshalb nur auf
Knopfdruck, wenige auf einmal, damit die laufende Abfrage weitergeht, und
mit einer Meldung über den Fortschritt.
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

FRIST = 600
"""So viele Sekunden darf das Lesen der Werte höchstens dauern. Nach einer Messung an einer echten Anlage sind es rund 30."""

BESCHREIBEN = 90
"""So viele Sekunden kommen höchstens für die Beschreibungen dazu."""

STUMM = 4
"""Nach so vielen Beschreibungen in Folge ohne Antwort hört das Lesen auf."""

ZUGANGSDATEN = re.compile(r"passwor[dt]|kennwort|\bpin\b|zugangscode", re.IGNORECASE)
"""Menüpunkte mit einem solchen Namen bleiben weg. In den bekannten Menüs kommt keiner vor."""


def menuepunkte(menue: Any) -> list[str]:
    """Die Adressen aller Menüpunkte in der Reihenfolge des Menüs, jede einmal."""
    knoten = menue
    for name in ("eta", "menu", "fub"):
        knoten = knoten.get(name) if isinstance(knoten, dict) else None
    adressen: dict[str, None] = {}

    def ablaufen(eltern: dict) -> None:
        for kind in _as_list(eltern.get("object")):
            if not isinstance(kind, dict):
                continue
            name, uri = (kind.get("@name") or "").strip(), kind.get("@uri")
            if ZUGANGSDATEN.search(name):
                continue
            if uri:
                adressen[uri] = None
            ablaufen(kind)

    for fub in _as_list(knoten):
        if isinstance(fub, dict):
            ablaufen(fub)
    return list(adressen)


def _beschreibung(varinfo: dict[str, Any], worte: list[dict[str, str]]) -> dict[str, Any]:
    """Das Wesentliche aus /user/varinfo.

    Viele Menüpunkte kennen dieselben Zustände. Jede Liste steht deshalb
    nur einmal in worte, der Menüpunkt nennt ihre Stelle.
    """
    ergebnis: dict[str, Any] = {"schreibbar": bool(varinfo.get("writable"))}
    if varinfo.get("raw_values"):
        if varinfo["raw_values"] not in worte:
            worte.append(varinfo["raw_values"])
        ergebnis["worte"] = worte.index(varinfo["raw_values"])
    for name, quelle in (("min", "min_roh"), ("max", "max_roh")):
        if varinfo.get(quelle) is not None:
            ergebnis[name] = varinfo[quelle]
    return ergebnis


def _gruppe(uri: str, offset: str) -> tuple[str, ...]:
    """Menüpunkte derselben Gruppe kennen dieselben möglichen Zustände.

    offset ist die Nummer der Textliste, die die Anlage zu jedem Zustand
    nennt. An einer echten Anlage gehörte zu jeder Nummer genau eine
    Liste, bei 53 beschriebenen Menüpunkten. Nur die Anforderung eines
    Ausgangs weicht ab: Eine Pumpe kennt Aus und Ein, ein Mischer Halt,
    Öffnen und Schließen, beide mit derselben Nummer. Dort zählt deshalb
    auch, welcher Ausgang es ist.
    """
    teile = uri.strip("/").split("/")
    eingang_oder_ausgang = len(teile) == 5 and teile[2] == "0" and teile[3] != "0"
    if eingang_oder_ausgang and teile[4] != "2002":
        return (offset, *teile[3:])
    return (offset, "zustand" if eingang_oder_ausgang else "einstellung")


def zustandsgruppen(werte: dict[str, dict[str, Any]]) -> list[list[str]]:
    """Die Menüpunkte mit einem Zustand statt einer Zahl, nach Gruppen, siehe _gruppe."""
    gruppen: dict[tuple[str, ...], list[str]] = {}
    for uri, wert in werte.items():
        if wert.get("offset") and wert["text"]:
            gruppen.setdefault(_gruppe(uri, wert["offset"]), []).append(uri)
    return list(gruppen.values())


async def async_alles_lesen(
    client: ETAApiClient,
    menue: Any,
    mit_beschreibung: bool,
    fortschritt: Callable[[int, int, bool], None],
) -> dict[str, Any]:
    """Liest alle Menüpunkte und gibt "werte", "worte" und "vollstaendig" zurück.

    werte: je Adresse der Wert, wie ihn die Anlage schickt, siehe
    ETAApiClient.async_get_rohwert, und was über ihn bekannt ist.
    Überschriften ohne Wert fehlen. mit_beschreibung ist False bei Anlagen,
    die /user/varinfo nicht kennen. vollstaendig ist False, wenn das Lesen
    der Werte vorher endete, weil die Heizung nicht mehr antwortete oder
    FRIST um war. Was bis dahin gelesen ist, bleibt.

    Eine Beschreibung kostet die Heizung dreißigmal so viel Zeit wie ein
    Wert, an einer echten Anlage 0,76 statt 0,025 Sekunden. Gelesen wird
    deshalb nur eine je Zustandsgruppe, höchstens BESCHREIBEN Sekunden
    lang. Was die Integration beim Start schon gelesen hat, kommt dazu:
    Das sind alle Menüpunkte, die sie stellen kann. Nur dort steht, ob sie
    sich beschreiben lassen, und ihre Grenzen.

    fortschritt bekommt gelesen, gesamt und ob es um die Beschreibungen geht.
    """
    offen = menuepunkte(menue)
    gesamt, gelesen, ausfaelle = len(offen), 0, 0
    ende = time.monotonic() + FRIST
    werte: dict[str, dict[str, Any]] = {}
    reihe = iter(offen)

    async def lesen() -> None:
        nonlocal gelesen, ausfaelle
        for uri in reihe:
            if ausfaelle >= AUSFAELLE or time.monotonic() > ende:
                return
            try:
                werte[uri] = await client.async_get_rohwert(uri)
                ausfaelle = 0
            except ETAAntwortError:
                ausfaelle = 0
            except ETAApiError:
                ausfaelle += 1
                continue
            gelesen += 1
            fortschritt(gelesen, gesamt, False)

    await asyncio.gather(*(lesen() for _ in range(GLEICHZEITIG)))
    vollstaendig = gelesen == gesamt
    werte = {uri: werte[uri] for uri in offen if uri in werte}
    worte: list[dict[str, str]] = []
    if mit_beschreibung and ausfaelle < AUSFAELLE:
        await _beschreiben(client, werte, worte, fortschritt)
    return {"werte": werte, "worte": worte, "vollstaendig": vollstaendig}


async def _beschreiben(
    client: ETAApiClient,
    werte: dict[str, dict[str, Any]],
    worte: list[dict[str, str]],
    fortschritt: Callable[[int, int, bool], None],
) -> None:
    """Ergänzt mögliche Zustände, Grenzen und "schreibbar", siehe async_alles_lesen.

    Die möglichen Zustände gelten für die ganze Gruppe, soweit der
    jetzige Zustand des Menüpunkts darunter ist. Grenzen und
    "schreibbar" stehen nur an dem Menüpunkt, dessen Beschreibung wirklich
    gelesen ist.
    """
    bekannt = client.beschreibungen
    gruppen = zustandsgruppen(werte)
    reihe = iter(gruppen)
    ende = time.monotonic() + BESCHREIBEN
    fertig = stumm = 0

    async def lesen() -> None:
        nonlocal fertig, stumm
        for gruppe in reihe:
            if stumm >= STUMM or time.monotonic() > ende:
                return
            vertreter = next((uri for uri in gruppe if uri in bekannt), gruppe[0])
            varinfo = await client.async_get_beschreibung(vertreter)
            stumm = 0 if varinfo else stumm + 1
            fertig += 1
            fortschritt(fertig, len(gruppen), True)
            if varinfo:
                angaben = _beschreibung(varinfo, worte)
                for uri in gruppe:
                    if werte[uri]["text"] in varinfo.get("raw_values", {}):
                        werte[uri]["worte"] = angaben["worte"]

    await asyncio.gather(*(lesen() for _ in range(GLEICHZEITIG)))
    for uri, varinfo in bekannt.items():
        if uri in werte:
            werte[uri] |= _beschreibung(varinfo, worte)
