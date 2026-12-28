"""Jedes Teil der Anlage ist ein Untergerät von "ETA Heizung".

Seit Home Assistant 2026.9 kann ein Gerät Untergeräte haben. Kessel,
Pufferspeicher, Warmwasser, Heizkreise, Pelletlager und die übrigen Teile
sind eigene Geräte unter "ETA Heizung", jedes mit eigenem Namen und auf
Wunsch eigenem Raum - der Heizkreis 1 etwa im Wohnzimmer. Was die ganze
Anlage betrifft, bleibt am Hauptgerät: Verbindung, Störung, Außentemperatur,
Prognose, Animationen und Pelletpreis.

Welches Teil eine Entität hat, folgt aus ihrem Übersetzungsschlüssel, siehe
teil_der_entitaet. Ihre Namen tragen das Teil deshalb nicht mehr davor:
Home Assistant setzt den Gerätenamen selbst davor, aus "Vorlauftemperatur"
am Gerät "Heizkreis 2" wird "Heizkreis 2 Vorlauftemperatur". Die
Entitäts-IDs bleiben, wie sie waren, siehe entitaets_ids.py.

Löscht oder deaktiviert jemand das Hauptgerät, nimmt Home Assistant die
Untergeräte mit.
"""

from __future__ import annotations

import re

GEMEINSAM = {"twin": "kessel", "brennwert": "kessel"}
"""Teile ohne eigenes Gerät und wo sie stehen.

Der Pelletteil des TWIN und der Brennwert-Wärmetauscher gehören zum Kessel,
in der Karte wie am Gerät.
"""

AM_HAUPTGERAET = {
    "aussentemperatur",
    "aktive_fehler",
    "stoerung",
    "verbindung",
    "animationen",
    "pellet_preis",
    "pellet_prognose_morgen",
    "pellet_prognose_status",
    "pellet_prognose_treffsicherheit",
    "hackgut_prognose_morgen",
    "hackgut_prognose_status",
    "hackgut_prognose_treffsicherheit",
}
"""Übersetzungsschlüssel, die die ganze Anlage betreffen und am Hauptgerät bleiben."""

ZUORDNUNG = (
    (re.compile(r"^heizkreis(\d?)_"), "hk"),
    (re.compile(r"^puffer(\d?)_"), "puffer"),
    (re.compile(r"^fwm(\d?)_"), "fwm"),
    (re.compile(r"^partikelabscheider"), "partikelabscheider"),
    (re.compile(r"^lager_"), "lager"),
    (re.compile(r"^solar_"), "solar"),
    (re.compile(r"^pvm_"), "pvm"),
    (re.compile(r"^brenner_"), "brenner"),
    (re.compile(r"^fremdwaerme_"), "fremdwaerme"),
    (re.compile(r"^fernleitung(\d?)_"), "fernleitung"),
    (re.compile(r"^externe_anforderung(\d?)_"), "externe_anforderung"),
    (re.compile(r"^raum(\d+)_"), "raum"),
    (re.compile(r"^fremderzeuger_"), "fremderzeuger"),
    (
        re.compile(
            r"^(kessel_|aschebox_|entaschung_|abgas_|restsauerstoff|ruecklauf_|umfeld_"
            r"|brennwert_|pellet_|hackgut_|twin_)"
        ),
        "kessel",
    ),
)
"""Woran ein Übersetzungsschlüssel sein Teil erkennen lässt, in dieser Reihenfolge.

Heizkreis, Pufferspeicher, Warmwasser, Fernleitung und externe Anforderung
tragen ihre Nummer im Schlüssel, der erste keine: heizkreis_vorlauf gehört zu hk1, heizkreis2_vorlauf zu
hk2, puffer_ladezustand zu puffer, puffer2_ladezustand zu puffer2. Die
Pelletwerte - Verbrauch, Kosten, Tagesbehälter - gehören zum Kessel, der
die Pellets verbrennt; die Prognose steht in AM_HAUPTGERAET.
"""


def teil_der_entitaet(schluessel: str | None) -> str | None:
    """Das Teil, an dessen Gerät die Entität steht, oder None für das Hauptgerät."""
    if not schluessel or schluessel in AM_HAUPTGERAET:
        return None
    for muster, teil in ZUORDNUNG:
        treffer = muster.match(schluessel)
        if treffer is None:
            continue
        if teil in ("hk", "puffer", "fwm", "fernleitung", "externe_anforderung", "raum"):
            nummer = treffer.group(1)
            if teil == "hk":
                return f"hk{nummer or 1}"
            return f"{teil}{nummer}"
        return teil
    return None


def geraet_des_teils(teil: str) -> str:
    """Das Teil, dessen Gerät es nimmt - der TWIN und der Brennwert-Wärmetauscher das des Kessels."""
    return GEMEINSAM.get(teil, teil)


def geraetename(teil: str, frischwassermodul: bool | None) -> tuple[str, dict[str, str]]:
    """Übersetzungsschlüssel und Platzhalter für den Namen des Geräts eines Teils.

    Der Fremderzeuger heißt, wie der Nutzer ihn genannt hat, und läuft
    nicht hierüber. Beim Warmwasser entscheidet die Bauart, siehe
    ETADataUpdateCoordinator.frischwassermodul. Steht sie noch nicht fest
    (None), etwa beim Einrichten, heißt es allgemein "Warmwasser".
    """
    treffer = re.fullmatch(r"(puffer|fwm|hk|fernleitung|externe_anforderung)(\d*)", teil)
    if treffer is None:
        return teil, {}
    art, nummer = treffer.groups()
    if art == "hk":
        return "heizkreis", {"nummer": nummer}
    if art == "fwm":
        art = {True: "frischwassermodul", False: "warmwasserspeicher"}.get(
            frischwassermodul, "warmwasser"
        )
    if nummer:
        return f"{art}_nummer", {"nummer": nummer}
    return art, {}


def geraete_zuordnen(coordinator, entitaeten) -> None:
    """Hängt jede Entität an das Gerät ihres Teils, siehe teil_der_entitaet.

    Ohne Übersetzungsschlüssel - etwa ein weiterer Wert aus dem Menübaum -
    bleibt sie am Hauptgerät.
    """
    for entitaet in entitaeten:
        entitaet._attr_device_info = coordinator.geraet(teil_der_entitaet(entitaet.translation_key))
