"""Ob eine Pumpe läuft, wenn die Heizung sie nicht selbst meldet.

Sonst sagt es die "Anforderung" der Pumpe unter "Ausgänge": "Ein" oder
"Aus". Manche Heizkreise haben im Menü keine eigene Pumpe, und eine alte
Regelung führt den Zweig "Ausgänge" gar nicht. Dort steht ersatzweise ein
Zustand oder eine Drehzahl, siehe uri_discovery.ANZEIGEWERTE und
uri_discovery.OHNE_AUSGAENGE. Daraus wird hier dasselbe "Ein" oder "Aus",
damit Karte, Thermostat und Automationen an jeder Anlage gleich
funktionieren.
"""

from __future__ import annotations

from .api import ETAValue

HEIZKREIS_ZUSTAND = "/0/0/12090"
"""Womit die Adresse vom Zustand eines Heizkreises endet."""

HEIZKREIS_LAEUFT = frozenset({2201, 2202, 2203, *range(2217, 2225), 2226})
"""Die Zustände, in denen ein Heizkreis Wärme abgibt, als Nummer hinter dem Wort.

Die ganze Liste reicht von 2200 bis 2229 und steht so an einer echten
Anlage. Hier fehlen alle, die mit "Aus" beginnen, dazu "Bereit", "Ventile
öffnen" und "VL-hoch, Mischer schließen". Die Nummer gilt in jeder Sprache
und auch an einer alten Regelung, die manche Worte anders nennt, etwa "Ein
Tag" statt "Ein [Heizen]". An den gemeldeten Heizkreisen, die beides
melden, passt der Zustand genau zur Pumpe.

"Betrieb" (12092) eignet sich nicht: Dort steht nur, welches Programm
gilt, nicht ob gerade Wärme fließt.
"""

DREHZAHLEN = ("/0/0/12274", "/0/0/12278")
"""Pumpen, die statt "Ein" und "Aus" ihre Drehzahl nennen: Ladepumpe des Warmwasserspeichers und Kollektorpumpe."""


def ein_oder_aus(uri: str, wert: ETAValue) -> ETAValue:
    """Der Wert so, wie die Pumpe selbst ihn melden würde. Was kein Ersatz ist, bleibt, wie es ist."""
    if uri.endswith(HEIZKREIS_ZUSTAND):
        if wert.value is None:
            return wert
        laeuft = wert.value in HEIZKREIS_LAEUFT
    elif uri.endswith(DREHZAHLEN) and not wert.is_text and wert.value is not None:
        laeuft = wert.value > 0
    else:
        return wert
    return ETAValue(None, "Ein" if laeuft else "Aus", "", True, quelle=wert)
