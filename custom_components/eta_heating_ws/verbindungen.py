"""Wer an der Anlage woher seine Wärme bekommt.

Die Karte "ETA Übersicht" zeichnet Leitungen zwischen den Teilen der
Anlage. Dafür muss sie wissen, was woran hängt. Der Menübaum der
Webservices verrät es nicht: Unter jedem Puffer stehen zwar "Erzeuger" und
"Verbraucher", aber nur mit Temperaturen und Einstellungen, ohne den Namen
des angeschlossenen Funktionsblocks.

Deshalb gilt eine Vorgabe, die für die meisten Anlagen stimmt, siehe
vorgabe. Wo sie nicht stimmen kann - bei mehreren Puffern oder mit einer
Fernleitung -, fragt der Einrichtungsdialog je Teil nach der Quelle, siehe
braucht_auswahl.

Eine Solaranlage kann statt des Puffers einen Warmwasserspeicher laden,
oder über ein Umschaltventil beide. Auch das verrät der Menübaum nicht:
Die Einträge zu Solar in Puffer, Warmwasserspeicher und im Block Solar
stehen an jeder Anlage gleich, auch an Anlagen ohne Solaranlage. Gibt es
neben Solar einen Warmwasserspeicher, wird deshalb gefragt, wohin sie
lädt, siehe ZIELE_MIT_WARMWASSER. Ein Frischwassermodul hat keinen
Speicher, den sie laden könnte; welche Warmwasser Speicher sind, weiß
nur die laufende Integration - die Funktionen hier bekommen sie als
speicher.

Puffer und Fernleitung sind beides: Sie bekommen Wärme und geben sie
weiter. Kessel, Solar, PV-Heizmodul, Brenner, Fremdwärme und Fremderzeuger
erzeugen nur, Heizkreise und Warmwasser verbrauchen nur.

Eine Verbindung ist genau eine Linie in der Karte. Vor- und Rücklauf
unterscheidet sie nicht.

Das Modul kommt ohne Home Assistant aus.
"""

from __future__ import annotations

from .const import EXTERNE_ANFORDERUNGEN, FERNLEITUNGEN, HEIZKREISE, PUFFER_SPEICHER, WARMWASSER_SPEICHER

KESSEL = "kessel"

ERZEUGER = ("solar", "pvm", "brenner", "fremdwaerme", "fremderzeuger")
"""Erzeuger neben dem Kessel. Bei ihnen steht nicht die Quelle, sondern der Puffer, in den sie laden."""

ZIELE_MIT_WARMWASSER = ("solar",)
"""Erzeuger, die auch einen Warmwasserspeicher laden können - und mehrere Speicher zugleich.

Mehrere heißt: Ein Umschaltventil in der Solarleitung wechselt zwischen
ihnen. Gespeichert wird dann eine Liste, sonst wie bei den anderen Teilen
ein einzelner Name.
"""

FELD = "verbindung_"
"""Damit beginnen die Felder des Dialogs, dahinter die Komponente."""


def feld(teil: str) -> str:
    """Der Name des Formularfelds für dieses Teil."""
    return f"{FELD}{teil}"


def _puffer(komponenten) -> list[str]:
    return [k for k in komponenten if k in PUFFER_SPEICHER]


def _verbraucht(teil: str) -> bool:
    return teil in HEIZKREISE or teil in WARMWASSER_SPEICHER or teil in EXTERNE_ANFORDERUNGEN


def _speicher(komponenten, speicher) -> list[str]:
    """Die Warmwasserspeicher der Anlage, in ihrer Reihenfolge."""
    return [k for k in komponenten if k in WARMWASSER_SPEICHER and k in set(speicher)]


def moegliche_quellen(komponenten, teil: str, speicher=()) -> list[str]:
    """Was für dieses Teil zur Wahl steht.

    Für Puffer, Fernleitung, Heizkreise, Warmwasser und externe
    Anforderungen: woher die Wärme kommt - Kessel, jeder Puffer, jede
    Fernleitung, nur nicht das Teil selbst. Für Solar, PV-Heizmodul und Brenner: in welchen Puffer sie
    laden, bei Solar auch in welchen Warmwasserspeicher (speicher: die
    Warmwasser, die Speicher sind).
    """
    if teil in ZIELE_MIT_WARMWASSER:
        return _puffer(komponenten) + _speicher(komponenten, speicher)
    if teil in ERZEUGER:
        return _puffer(komponenten)
    return [
        k
        for k in komponenten
        if k != teil and (k == KESSEL or k in PUFFER_SPEICHER or k in FERNLEITUNGEN)
    ]


def vorgabe(komponenten, speicher=()) -> dict[str, str | None]:
    """Die Verbindungen, wie sie ohne Angabe gelten.

    Der Kessel lädt den ersten Puffer, weitere Puffer hängen
    hintereinander. Fernleitungen gehen vom ersten Puffer ab, Heizkreise,
    Warmwasser und externe Anforderungen hängen am letzten. Solar, PV-Heizmodul und Brenner
    laden in den ersten Puffer. Ohne Puffer hängt alles am Kessel; Solar
    lädt dann den ersten Warmwasserspeicher, die übrigen Erzeuger haben
    kein Ziel.
    """
    puffer = _puffer(komponenten)
    erster = puffer[0] if puffer else None
    letzter = puffer[-1] if puffer else KESSEL
    wege: dict[str, str | None] = {
        teil: puffer[nummer - 1] if nummer else KESSEL for nummer, teil in enumerate(puffer)
    }
    wege.update({teil: erster or KESSEL for teil in komponenten if teil in FERNLEITUNGEN})
    wege.update({teil: letzter for teil in komponenten if _verbraucht(teil)})
    wege.update({teil: erster for teil in komponenten if teil in ERZEUGER})
    if erster is None:
        ersatz = next(iter(_speicher(komponenten, speicher)), None)
        wege.update({teil: ersatz for teil in komponenten if teil in ZIELE_MIT_WARMWASSER})
    return wege


def _im_kreis(wege: dict[str, str | None], teil: str) -> bool:
    """Führt der Weg von diesem Teil über seine Quellen zu ihm zurück?"""
    besucht = set()
    aktuell = wege.get(teil)
    while aktuell is not None and aktuell in wege and aktuell not in ERZEUGER:
        if aktuell == teil:
            return True
        if aktuell in besucht:
            return False
        besucht.add(aktuell)
        aktuell = wege[aktuell]
    return False


def im_kreis(komponenten, gewaehlt: dict[str, str]) -> bool:
    """Ergäbe diese Auswahl einen Kreis - etwa Puffer 1 an Puffer 2 und Puffer 2 an Puffer 1?"""
    wege = {**vorgabe(komponenten), **gewaehlt}
    return any(_im_kreis(wege, teil) for teil in wege if teil not in ERZEUGER)


def ziele(komponenten, gespeichert: dict | None = None, speicher=()) -> dict[str, list[str]]:
    """Wohin die Erzeuger laden, die mehrere Ziele haben können - je eine Liste.

    Gespeichert ist ein Name oder, mit Umschaltventil, eine Liste. Es gilt,
    was davon heute zur Wahl steht, in der Reihenfolge der Anlage: Puffer
    vor Warmwasserspeichern. Bleibt nichts, gilt die Vorgabe.
    """
    vorgegeben = vorgabe(komponenten, speicher)
    ergebnis: dict[str, list[str]] = {}
    for teil in komponenten:
        if teil not in ZIELE_MIT_WARMWASSER or teil not in vorgegeben:
            continue
        wahl = (gespeichert or {}).get(teil)
        wahl = [wahl] if isinstance(wahl, str) else wahl if isinstance(wahl, list) else []
        gueltig = [ziel for ziel in moegliche_quellen(komponenten, teil, speicher) if ziel in wahl]
        ergebnis[teil] = gueltig or ([vorgegeben[teil]] if vorgegeben[teil] else [])
    return ergebnis


def verbindungen(
    komponenten, gespeichert: dict | None = None, speicher=()
) -> dict[str, str | None]:
    """Je Teil seine Quelle, bei Solar, PV-Heizmodul und Brenner ihr Ziel.

    Gespeichertes gilt, soweit es zur heutigen Auswahl der Komponenten
    passt, sonst die Vorgabe. Entsteht dabei ein Kreis - eine gespeicherte
    Wahl trifft auf die Vorgabe eines anderen Teils -, hängt das Teil am
    Kessel. So findet die Karte immer einen Anfang.

    Lädt Solar mehrere Speicher, steht hier der erste, die übrigen nennt
    ziele.
    """
    wege = vorgabe(komponenten, speicher)
    for teil, quelle in (gespeichert or {}).items():
        if teil in ZIELE_MIT_WARMWASSER:
            continue
        if teil in wege and quelle in moegliche_quellen(komponenten, teil, speicher):
            wege[teil] = quelle
    for teil, liste in ziele(komponenten, gespeichert, speicher).items():
        wege[teil] = liste[0] if liste else None
    for teil in wege:
        if teil not in ERZEUGER and _im_kreis(wege, teil):
            wege[teil] = KESSEL
    return wege


def braucht_auswahl(komponenten, speicher=()) -> bool:
    """Gibt es etwas zu wählen? Erst mit zwei Puffern, einer Fernleitung oder Solar am Warmwasser.

    Mit einem einzigen Puffer stimmt die Vorgabe so gut wie immer, und der
    Dialog bleibt um einen Schritt kürzer. Eine Fernleitung macht es immer
    mehrdeutig, auch ohne Puffer: Ein Heizkreis kann vor oder hinter ihr
    hängen. Gibt es neben Solar einen Warmwasserspeicher, wird nur nach
    Solar gefragt, siehe felder.
    """
    return bool(felder(komponenten, speicher))


def felder(komponenten, speicher=()) -> list[str]:
    """Die Teile, bei denen etwas zu wählen ist, in der Reihenfolge der Anlage.

    Mit zwei Puffern oder einer Fernleitung jedes Teil, bei dem mehr als
    eine Quelle zur Wahl steht. Sonst nur Solar, wenn es außer dem Puffer
    auch einen Warmwasserspeicher laden kann.
    """
    mehrdeutig = not FERNLEITUNGEN.keys().isdisjoint(komponenten) or len(_puffer(komponenten)) >= 2
    wege = vorgabe(komponenten, speicher)
    return [
        teil
        for teil in komponenten
        if teil in wege
        and (mehrdeutig or teil in ZIELE_MIT_WARMWASSER)
        and len(moegliche_quellen(komponenten, teil, speicher)) > 1
    ]
