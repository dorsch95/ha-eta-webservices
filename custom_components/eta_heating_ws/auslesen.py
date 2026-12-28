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

Bleibt eine Antwort aus, versucht das Modul es nach einer Pause noch
einmal. Reicht das nicht, macht ein neuer Versuch dort weiter, wo der
letzte aufgehört hat, siehe Lesestand.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .api import ETAAntwortError, ETAApiClient, ETAApiError, _as_list

GLEICHZEITIG = 3
"""So viele Menüpunkte werden zugleich gelesen - weniger als die Heizung verträgt, siehe const.MAX_PARALLEL_REQUESTS."""

AUSFAELLE = 6
"""Nach so vielen Ausfällen in Folge gilt die Heizung als nicht erreichbar, der Durchgang endet."""

PAUSEN = (0, 3, 10, 20)
"""So viele Durchgänge gibt es höchstens und so viele Sekunden wartet das Lesen davor. Die späteren lesen nur, was noch fehlt."""

FRIST = 600
"""So viele Sekunden darf das Lesen der Werte höchstens dauern. Nach einer Messung an einer echten Anlage sind es rund 30."""

BESCHREIBEN = 90
"""So viele Sekunden kommen höchstens für die Beschreibungen dazu."""

STUMM = 4
"""Nach so vielen Beschreibungen in Folge ohne Antwort hört das Lesen auf."""

ZUGANGSDATEN = re.compile(r"passwor[dt]|kennwort|\bpin\b|zugangscode", re.IGNORECASE)
"""Menüpunkte mit einem solchen Namen bleiben weg. In den bekannten Menüs kommt keiner vor."""


@dataclass
class Lesestand:
    """Was schon gelesen ist. Ein neuer Versuch liest nur den Rest, auch nach einem Abbruch.

    gelesen enthält auch Überschriften, zu denen die Heizung keinen Wert
    hat. versuche zählt je Menüpunkt, wie oft eine Antwort ausblieb.
    """

    werte: dict[str, dict[str, Any]] = field(default_factory=dict)
    gelesen: set[str] = field(default_factory=set)
    versuche: dict[str, int] = field(default_factory=dict)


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
    fortschritt: Callable[[int, int, str], None],
    stand: Lesestand | None = None,
) -> dict[str, Any]:
    """Liest alle Menüpunkte und gibt "werte", "worte" und "vollstaendig" zurück.

    werte: je Adresse der Wert, wie ihn die Anlage schickt, siehe
    ETAApiClient.async_get_rohwert, und was über ihn bekannt ist.
    Überschriften ohne Wert fehlen. mit_beschreibung ist False bei Anlagen,
    die /user/varinfo nicht kennen. vollstaendig ist False, wenn zu einem
    Menüpunkt trotz mehrerer Versuche keine Antwort kam. Dann nennt grund,
    warum: "heizung", wenn die Heizung gar nicht mehr antwortete, "punkte",
    wenn nur einzelne Menüpunkte ausblieben, "frist", wenn FRIST um war.
    Was bis dahin gelesen ist, bleibt. Mit demselben stand aufgerufen,
    liest ein neuer Versuch nur den Rest.

    Eine Beschreibung kostet die Heizung dreißigmal so viel Zeit wie ein
    Wert, an einer echten Anlage 0,76 statt 0,025 Sekunden. Gelesen wird
    deshalb nur eine je Zustandsgruppe, höchstens BESCHREIBEN Sekunden
    lang. Was die Integration beim Start schon gelesen hat, kommt dazu:
    Das sind alle Menüpunkte, die sie stellen kann. Nur dort steht, ob sie
    sich beschreiben lassen, und ihre Grenzen.

    fortschritt bekommt gelesen, gesamt und worum es geht: "" bei den
    Werten, "wartet" vor einem weiteren Durchgang, "angaben" bei den
    Beschreibungen.
    """
    alle = menuepunkte(menue)
    stand = stand if stand is not None else Lesestand()
    ende = time.monotonic() + FRIST

    for pause in PAUSEN:
        offen = [uri for uri in alle if uri not in stand.gelesen]
        if not offen or time.monotonic() > ende:
            break
        if pause:
            fortschritt(len(stand.gelesen), len(alle), "wartet")
            await asyncio.sleep(pause)
        offen.sort(key=lambda uri: stand.versuche.get(uri, 0))
        await _durchgang(client, offen, stand, ende, len(alle), fortschritt)

    vollstaendig = all(uri in stand.gelesen for uri in alle)
    abgelaufen = time.monotonic() > ende
    erreichbar = vollstaendig or await _antwortet(client, stand)
    werte = {uri: dict(stand.werte[uri]) for uri in alle if uri in stand.werte}
    worte: list[dict[str, str]] = []
    if mit_beschreibung and erreichbar:
        await _beschreiben(client, werte, worte, fortschritt)
    ergebnis = {"werte": werte, "worte": worte, "vollstaendig": vollstaendig}
    if not vollstaendig:
        ergebnis["grund"] = "frist" if abgelaufen else "punkte" if erreichbar else "heizung"
    return ergebnis


async def _antwortet(client: ETAApiClient, stand: Lesestand) -> bool:
    """Fragt noch einmal nach einem Wert, der schon gelesen ist: Kommt er, fehlen nur einzelne Menüpunkte."""
    uri = next(iter(stand.werte), None)
    if uri is None:
        return False
    try:
        await client.async_get_rohwert(uri)
    except ETAAntwortError:
        return True
    except ETAApiError:
        return False
    return True


async def _durchgang(
    client: ETAApiClient,
    offen: list[str],
    stand: Lesestand,
    ende: float,
    gesamt: int,
    fortschritt: Callable[[int, int, str], None],
) -> None:
    """Liest die offenen Menüpunkte einmal. Endet vorher, wenn die Heizung nicht mehr antwortet oder die Zeit um ist."""
    ausfaelle = 0
    reihe = iter(offen)

    async def lesen() -> None:
        nonlocal ausfaelle
        for uri in reihe:
            if ausfaelle >= AUSFAELLE or time.monotonic() > ende:
                return
            try:
                stand.werte[uri] = await client.async_get_rohwert(uri)
            except ETAAntwortError:
                pass
            except ETAApiError:
                ausfaelle += 1
                stand.versuche[uri] = stand.versuche.get(uri, 0) + 1
                continue
            ausfaelle = 0
            stand.gelesen.add(uri)
            fortschritt(len(stand.gelesen), gesamt, "")

    await asyncio.gather(*(lesen() for _ in range(GLEICHZEITIG)))


async def _beschreiben(
    client: ETAApiClient,
    werte: dict[str, dict[str, Any]],
    worte: list[dict[str, str]],
    fortschritt: Callable[[int, int, str], None],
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
            fortschritt(fertig, len(gruppen), "angaben")
            if varinfo:
                angaben = _beschreibung(varinfo, worte)
                for uri in gruppe:
                    if werte[uri]["text"] in varinfo.get("raw_values", {}):
                        werte[uri]["worte"] = angaben["worte"]

    await asyncio.gather(*(lesen() for _ in range(GLEICHZEITIG)))
    for uri, varinfo in bekannt.items():
        if uri in werte:
            werte[uri] |= _beschreibung(varinfo, worte)
