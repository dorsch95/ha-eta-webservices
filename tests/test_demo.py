"""Die Demo-Seite in docs/ zeigt die Karte, wie sie die Integration ausliefert.

GitHub Pages veröffentlicht nur den Ordner docs/. Die Karte liegt dort
deshalb als Kopie neben der Seite - und muss dieselbe sein wie in der
Integration, sonst zeigt die Demo einen alten Stand.
"""

from __future__ import annotations

from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def test_die_demo_zeigt_die_aktuelle_karte():
    karte = WURZEL / "custom_components" / "eta_heating_ws" / "oberflaeche" / "eta-uebersicht-karte.js"
    kopie = WURZEL / "docs" / "eta-uebersicht-karte.js"
    assert kopie.read_bytes() == karte.read_bytes(), (
        "docs/eta-uebersicht-karte.js ist veraltet - die Karte dorthin kopieren"
    )


def test_die_demo_laedt_nur_eigene_dateien():
    """Keine Adresse von außen: Die Seite läuft ohne fremde Server und ohne Daten von Nutzern."""
    seite = (WURZEL / "docs" / "index.html").read_text(encoding="utf-8")
    assert '<script src="eta-uebersicht-karte.js"></script>' in seite
    assert "http://" not in seite and "https://" not in seite
