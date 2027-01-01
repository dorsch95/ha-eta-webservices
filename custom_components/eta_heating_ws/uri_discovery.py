"""Ermittelt die ETA-Objekt-URIs anhand der Namen im Menübaum.

Die numerischen URIs unterscheiden sich je nach Anlage und Firmware, die
Bezeichnungen unter /user/menu bleiben stabil. Ausnahme sind die Namen der
Funktionsblöcke (FUB), die an der Steuerung geändert werden können. Jeder
Messwert hängt deshalb an einer FUB-*Rolle* ("kessel", "hk", ...), der beim
Einrichten ein tatsächlicher Name zugeordnet wird.
"""

from __future__ import annotations

import logging
import re

from .const import (
    BETRIEBSART_BIS,
    BETRIEBSART_TASTEN,
    COMPONENTS,
    ENTASCHEN_TASTE,
    EXTERNE_ANFORDERUNGEN,
    FERNLEITUNGEN,
    FUB_ROLE_DEFAULT_NAMES,
    HEIZKREIS_NAMEN,
    PARTIKEL_NETZTEILE,
    PARTIKEL_WERTE,
    PUFFER_FUEHLER_MAX,
    PUFFER_SPEICHER,
    RAEUME,
    SELECTS,
    STUECKHOLZ_ENTASCHEN,
    THERMOSTATE,
    WARMWASSER_SPEICHER,
    WOCHENTAGE,
    ZEITFENSTER_JE_TAG,
    absenkwert_schluessel,
    zeitfenster_schluessel,
)
from .weitere_werte import gesperrt, verborgen
from .zuordnung import zuordenbar

_LOGGER = logging.getLogger(__name__)

WEITERE_PUFFER = list(PUFFER_SPEICHER)[1:]
"""Der zweite bis achte Puffer - ihre Pfade gleichen denen des ersten."""

WEITERES_WARMWASSER = list(WARMWASSER_SPEICHER)[1:]
"""Das zweite bis achte Warmwasser - ihre Pfade gleichen denen des ersten."""


def _rolle(komponente):
    """Die Rolle, über die der Funktionsblock einer Komponente gefunden wird."""
    return COMPONENTS[komponente]["roles"][0]


DISCOVERY_PATHS = {
    "kessel_temperatur": ("kessel", ["Eingänge", "Kessel"]),
    "ruecklauf_temperatur": ("kessel", ["Eingänge", "Rücklauf"]),
    "kessel_druck": ("kessel", ["Eingänge", "Kesseldruck"]),
    "pellet_tagesbehälter": (
        "kessel",
        ["Kessel", "Pelletsbehälter", "Inhalt Pelletsbehälter"],
    ),
    "kessel_soll": ("kessel", ["Kessel", "Kessel", "Kessel Soll"]),
    "kessel_austragung": ("kessel", ["Austragung"]),
    "hackgut_anforderung": ("kessel", ["Austragung"]),
    "hackgut_austragung": ("kessel", ["Ausgänge", "Austragung", "Anforderung"]),
    "hackgut_stoker": ("kessel", ["Ausgänge", "Stoker", "Anforderung"]),
    "twin_zustand": ("twin", ["Kessel", "Kessel-Zustand detailliert"]),
    "twin_einschub": ("twin", ["Kessel", "Einschub"]),
    "twin_temperatur": ("twin", ["Eingänge", "Kessel"]),
    "twin_abgas_temperatur": ("twin", ["Eingänge", "Abgas"]),
    "twin_restsauerstoff": ("twin", ["Eingänge", "Restsauerstoff", "Restsauerstoff"]),
    "twin_volllaststunden": ("twin", ["Zählerstände", "Volllaststunden"]),
    "restsauerstoff": ("kessel", ["Eingänge", "Restsauerstoff", "Restsauerstoff"]),
    "abgas_temperatur": ("kessel", ["Eingänge", "Abgas"]),
    "pellet_gesamtverbrauch": ("kessel", ["Zählerstände", "Gesamtverbrauch"]),
    "kessel_volllaststunden": ("kessel", ["Zählerstände", "Volllaststunden"]),
    "kessel_waermeleistung": ("kessel", ["Zählerstände", "Wärmemessung", "Leistung"]),
    "kessel_waermemenge": ("kessel", ["Zählerstände", "Wärmemessung", "Energie"]),
    "kessel_ertrag_heute": ("kessel", ["Zählerstände", "Wärmemessung", "Ertrag heute"]),
    "kessel_strom": (
        "kessel",
        ["Zählerstände", "elektrische Leistungsmessung", "Gesamtenergie elektrisch Kessel"],
    ),
    "umfeld_strom": (
        "kessel",
        [
            "Zählerstände",
            "elektrische Leistungsmessung",
            "Gesamtenergie elektrisch Heizungsumfeld",
        ],
    ),
    "aschebox_verbrauch": (
        "kessel",
        ["Kessel", "Entaschung", "Verbrauch seit Aschebox leeren"],
    ),
    "entaschung_verbrauch": (
        "kessel",
        ["Kessel", "Entaschung", "Verbrauch seit Entaschung"],
    ),
    "aschebox_schwelle": ("kessel", ["Kessel", "Entaschung", "Aschebox leeren nach"]),
    "kessel_zustand": ("kessel", ["Kessel", "Kessel-Zustand detailliert"]),
    "aussentemperatur": ("sys", ["Außentemperatur", "Außentemperaturfühler"]),
    "puffer_ladezustand": ("pufferflex", ["Puffer", "Ladezustand"]),
    "puffer_zustand": ("pufferflex", ["Puffer", "Puffer-Zustand detailliert"]),
    **{
        f"{k}_zustand": (_rolle(k), ["Puffer", "Puffer-Zustand detailliert"])
        for k in WEITERE_PUFFER
    },
    **{f"{k}_ladezustand": (_rolle(k), ["Puffer", "Ladezustand"]) for k in WEITERE_PUFFER},
    **{
        f"{praefix}_{art}": (_rolle(heizkreis), weg)
        for heizkreis, (praefix, _name) in HEIZKREIS_NAMEN.items()
        for art, weg in {
            "vorlauf": ["Eingänge", "Vorlauf"],
            "anforderung": ["Ausgänge", "Heizkreispumpe", "Anforderung"],
            "raum": ["Eingänge", "Raumtemperatur über externe Schnittstellen", "Raum"],
            "zeitprogramm": ["Heizkreis", "Heizzeiten", "Schaltzustand"],
        }.items()
    },
    "fwm_warmwasser": ("fwm", ["Eingänge", "Warmwasser"]),
    **{f"{k}_warmwasser": (_rolle(k), ["Eingänge", "Warmwasser"]) for k in WEITERES_WARMWASSER},
    **{
        f"{k}_warmwasser_unten": (_rolle(k), ["Eingänge", "Warmwasserspeicher unten"])
        for k in WARMWASSER_SPEICHER
    },
    **{
        f"{k}_zustand": (_rolle(k), ["Warmwasser", "Warmwasser-Zustand detailliert"])
        for k in WARMWASSER_SPEICHER
    },
    **{
        f"{k}_durchfluss": (_rolle(k), ["Warmwasser", "Sekundär Durchfluss"])
        for k in WARMWASSER_SPEICHER
    },
    **{
        f"{k}_pufferpumpe_drehzahl": (_rolle(k), ["Warmwasser", "Pufferpumpe"])
        for k in WARMWASSER_SPEICHER
    },
    **{
        f"{k}_warmwasser": (_rolle(k), ["Puffer", "Warmwasserbereich", "Warmwasser"])
        for k in PUFFER_SPEICHER
    },
    **{
        f"{k}_warmwasser_zustand": (_rolle(k), ["Warmwasser-Zustand detailliert"])
        for k in PUFFER_SPEICHER
    },
    "lager_vorrat": ("lager", ["Vorrat"]),
    "lager_warngrenze": ("lager", ["Vorrat", "Vorrat Warngrenze"]),
    "lager_maximum": ("lager", ["Vorrat", "Maximaler Vorrat"]),
    "lager_zustand": ("lager", ["Austragung", "Austragung-Zustand detailliert"]),
    "solar_kollektor": ("solar", ["Eingänge", "Kollektor"]),
    "solar_leistung": ("solar", ["Leistung"]),
    "solar_waermemenge": ("solar", ["Leistung", "Wärmemenge"]),
    "solar_ertrag_heute": ("solar", ["Leistung", "Ertrag heute"]),
    "solar_ertrag_gestern": ("solar", ["Leistung", "Ertrag gestern"]),
    "solar_zustand": ("solar", ["Solaranlage", "Solar-Zustand detailliert"]),
    "solar_pumpe": ("solar", ["Ausgänge", "Kollektorpumpe", "Anforderung"]),
    "solar_kollektor_2": ("solar", ["Eingänge", "Kollektor 2"]),
    "solar_ventil_1": ("solar", ["Ausgänge", "Ventil Kollektor 1"]),
    "solar_ventil_2": ("solar", ["Ausgänge", "Ventil Kollektor 2"]),
    "pvm_heizstab": ("pvm", ["Ausgänge", "Heizstab"]),
    "pvm_temperatur_oben": ("pvm", ["Eingänge", "Temperatur oben"]),
    "pvm_temperatur_mitte": ("pvm", ["Eingänge", "Temperatur mitte"]),
    "pvm_temperatur_unten": ("pvm", ["Eingänge", "Temperatur unten"]),
    "pvm_zustand": ("pvm", ["PV-Heizmodul", "PV Modul -Zustand detailliert"]),
    "pvm_gesamtenergie": ("pvm", ["Zählerstände", "Gesamtenergie Heizstab"]),
    "pvm_ertrag_heute": ("pvm", ["Zählerstände", "Ertrag heute"]),
    "pvm_ertrag_gestern": ("pvm", ["Zählerstände", "Ertrag gestern"]),
    "partikelabscheider_zustand": (
        "partikelabscheider",
        ["Partikelabscheider", "Part.Abscheider-Zustand detailliert"],
    ),
    "partikelabscheider_leistung_soll": (
        "partikelabscheider",
        ["Ausgänge", "Abscheider Netzteil", "Leistung-Soll"],
    ),
    "partikelabscheider_leistung_max": (
        "partikelabscheider",
        ["Partikelabscheider", "Abscheider Netzteil", "Leistung Max"],
    ),
    **{
        f"partikelabscheider{anhang}_{art}": (
            "partikelabscheider",
            ["Partikelabscheider", f"Abscheider Netzteil{zusatz}", name],
        )
        for anhang, (zusatz, _nummer) in PARTIKEL_NETZTEILE.items()
        for art, _bezeichnung, name, _kennung, _symbol in PARTIKEL_WERTE
    },
    "brennwert_zustand": (
        "brennwert",
        ["Brennwertwärmetauscher", "Brennwertwärmetauscher-Zustand detailliert"],
    ),
    "brenner_anforderung": ("brenner", ["Ausgänge", "Anforderung Brenner"]),
    "brenner_temperatur": ("brenner", ["Brenner", "Brennertemperatur"]),
    "brenner_leistung_soll": ("brenner", ["Ausgänge", "Leistung Soll"]),
    "brenner_volllaststunden": ("brenner", ["Zählerstände", "Volllaststunden"]),
    "brenner_zustand": ("brenner", ["Brenner", "Brenner-Zustand detailliert"]),
    "fremdwaerme_temperatur": ("fremdwaerme", ["Eingänge", "Fremdwärme"]),
    "fremdwaerme_speicher": ("fremdwaerme", ["Eingänge", "Speichertemperatur"]),
    "fremdwaerme_zustand": ("fremdwaerme", ["Fremdwärme", "Fremdwärme-Zustand detailliert"]),
    "fremdwaerme_ladepumpe": ("fremdwaerme", ["Ausgänge", "Ladepumpe", "Anforderung"]),
    **{
        f"{k}_zustand": (k, ["Fernleitung", "Fernleitung-Zustand detailliert"])
        for k in FERNLEITUNGEN
    },
    **{
        f"{k}_{art}": (k, weg)
        for k in EXTERNE_ANFORDERUNGEN
        for art, weg in {
            "zustand": ["Externe Anforderung", "Externe Anforderung-Zustand detailliert"],
            "angefordert": ["Eingänge", "Anforderung"],
            "pumpe": ["Ausgänge", "Externe Pumpe"],
            "temperatur": [],
            "leistung": [],
        }.items()
    },
    **{f"{raum}_{art}": (raum, []) for raum in RAEUME for art in ("temperatur", "soll", "ventil", "zustand")},
}
"""Je Messwert die Rolle seines Funktionsblocks und der Namenspfad darin.

Ohne Pfad zählt nur die Kennung, siehe KENNUNGEN: "Angeforderte Temperatur"
und "Angeforderte Leistung" einer externen Anforderung stehen in ihrem
Block zweimal, und nur einer der beiden Punkte hat einen Wert.
"""

MERKMALE = ("kessel_austragung",)
"""Suchpfade, hinter denen kein Sensor steht: Sie sagen nur, ob die Anlage das Objekt führt.

kessel_austragung: Ein Hackgutkessel führt seine Austragung im
Funktionsblock des Kessels, gleich auf der ersten Ebene. Ein Pelletkessel
hat dafür den Block Lager, ein Stückholzkessel gar keine. Gelesen wird
dasselbe Objekt als hackgut_anforderung.
"""

PUMPEN = {
    "fwm_zirkulationspumpe": ("fwm", "zirkulation"),
    **{f"{k}_zirkulationspumpe": (_rolle(k), "zirkulation") for k in WEITERES_WARMWASSER},
    **{f"{k}_pumpe": (k, "fernpumpe") for k in FERNLEITUNGEN},
    "puffer_ladepumpe": ("pufferflex", "pufferlade"),
    **{f"{k}_ladepumpe": (_rolle(k), "pufferlade") for k in WEITERE_PUFFER},
    **{f"{k}_ladepumpe": (_rolle(k), "ladepumpe") for k in WARMWASSER_SPEICHER},
    **{f"{k}_pufferpumpe": (_rolle(k), ("pufferpumpe", "primärpumpe")) for k in WARMWASSER_SPEICHER},
}
"""Pumpen, die über ein Stichwort in ihrem Namen gesucht werden.

Je nach Anlage heißt eine Pumpe "Zirkulationspumpe", "Zirkulation" oder
ähnlich. Gesucht wird unter "Ausgänge"; geliefert wird die URI ihrer
"Anforderung", die den Laufzustand meldet. Von mehreren Stichwörtern gilt
das erste, das etwas findet.

Das Frischwassermodul der ersten Generation mischt über ein Thermostat und
hat nur eine Pumpe, die "Primärpumpe Frischwasser". Sie holt wie die
"Pufferpumpe" das heiße Wasser aus dem Puffer. Ein Menübaum eines solchen
Moduls liegt noch nicht vor. Eine alte Regelung führt sie nicht hier,
sondern nennt nur ihre Drehzahl, siehe WEITERE_ANZEIGEWERTE.

Das "Pufferladeventil/-pumpe" hat ein Puffer nur, wenn er im
ETA-Assistenten als dezentral geladen eingerichtet ist - sonst sind
seine Ausgänge leer.
"""

NAMENSSUCHE = {
    "solar_kollektor": "Kollektor",
    "solar_leistung": "Leistung",
    "solar_waermemenge": "Wärmemenge",
    "solar_ertrag_heute": "Ertrag heute",
    "solar_ertrag_gestern": "Ertrag gestern",
}
"""Zweiter Versuch über den bloßen Objektnamen, falls der Pfad nicht passt.

Nur für diese Schlüssel, weil ihr Zweig je nach Anlage unterschiedlich
tief im Menü liegt. Für die übrigen bleibt es beim festen Pfad - Namen
wie "Vorlauf" kommen mehrfach vor.
"""

WT_REINIGUNG = ("0/11043/0", "0/11072/0", "0/0/12202", "0/0/12438", "0/0/12050")
"""Woran sich im Block des Kessels zeigt, dass er seinen Wärmetauscher selbst reinigt.

Eines davon genügt: der Ausgang "Wärmetauscher Reinigung", sein Schalter,
sein Zähler, "Laufzeit Wirbulator" oder der Menüpunkt "Entaschung". Die
Nummern stammen von einem Pelletkessel. Einen SH gibt es mit und ohne
automatische Reinigung, ein eSH hat sie immer.
"""
NEBEN_DEM_KESSEL = {"twin": "1040", "brennwert": "1085"}
"""Funktionsblöcke, die etwas über den Kessel verraten, mit ihrer Nummer ohne die letzte Ziffer.

Der Pelletteil eines SH TWIN und der Brennwert-Wärmetauscher eines
ePE-BW, siehe bloecke.NUMMERN. Es zählt, dass die Anlage sie führt, auch
wenn sie nicht eingerichtet sind.
"""
GLUTBETT = "0/0/12939"
"""Die Höhe des Glutbetts in Prozent, an den gemeldeten Hackgutanlagen "Eingänge > Glutbett".

Daran zeigt sich der eHACK, sein Vorgänger HACK misst sie nicht. Einen
Schalteingang gleichen Namens (0/11036/0) führen auch andere Kessel.
"""
DESIGNVARIANTE = "0/0/13603"
"""Ob ein Kessel so aussieht wie "seit Anfang" oder wie "ab 2016", unter "Sonstiges"."""
ANGEFORDERTE_LEISTUNG = "0/0/12077"
"""Die angeforderte Leistung am Kessel. Daran zeigt sich, wie alt eine Regelung ohne "Ausgänge" ist.

Zwei solche PU und PC sind gemeldet, beide ohne Designvariante. Der mit
Software 3.42 von 2017 führt diesen Menüpunkt. Dem anderen fehlt er, er
hat Software 3.35, und weiter lässt sich seine Regelung nicht
aktualisieren.
"""
KESSELLEISTUNG = "12488/0/1053"
"""Die größte Leistung von PU und PC in kW: "Rücklauf > Spreizung > Lin x2".

Ihre Nennleistung zeigen sie nur am Display. An zwei gemeldeten Anlagen
stehen hier 25 und 32 kW, der Punkt davor nennt 30 Prozent davon.
"""
AUSGAENGE = "0/0/10991"
"""Der Menüpunkt "Ausgänge" eines Funktionsblocks, in jeder Sprache.

Ältere Regelungen führen ihn nicht, siehe OHNE_AUSGAENGE. Fehlt am Kessel
die automatische Reinigung, sagt das dort also noch nichts, siehe
ETADataUpdateCoordinator.reinigungshebel.
"""
EINGAENGE = "0/0/10990"
"""Der Menüpunkt "Eingänge" eines Funktionsblocks, in jeder Sprache, siehe OHNE_EINGAENGE."""

TWIN_SCHLUESSEL = {
    "pellet_tagesbehälter",
    "pellet_gesamtverbrauch",
    "aschebox_verbrauch",
    "entaschung_verbrauch",
    "aschebox_schwelle",
}
"""Pelletwerte, die beim SH TWIN im Funktionsblock "Twin" stehen.

Der Block "Kessel" ist dort der Stückholzteil und führt sie nicht.
Temperaturen, Restsauerstoff und Volllaststunden führt jeder der beiden
Brenner für sich: Der Stückholzteil hat die Messwerte des Kessels, der
Pelletteil eigene, die mit "twin_" beginnen. Den Kessel-Zustand meldet
nur "Kessel". Gilt nur, wenn die Komponente "twin" angekreuzt ist -
erkennbar daran, dass ihr Funktionsblock-Name im Formular gespeichert
wurde.
"""

TWIN_PLAN = {
    "twin_schalter": "0/0/12080",
    "twin_geblaese": "0/0/12165",
    "twin_entaschung": "0/11048/0",
    "twin_aschebox": "0/11034/0",
}
"""Was der Aschebox-Plan am Pelletteil eines SH TWIN bedient und beobachtet, siehe aschebox.TwinPlan.

Die Ein/Aus-Taste, das Abgasgebläse, der Antrieb der Entaschung und der
Schalter, der die eingesetzte Aschebox meldet. So steht es in den
Menübäumen gemeldeter Anlagen. Eine Entität entsteht nur aus der Taste,
siehe const.SWITCHES. Dazu liest der Plan den eigenen Zustand des
Pelletteils ("twin_zustand"). Den führt nicht jede Anlage, und eine an
anderer Stelle, siehe WEITERE_ANZEIGEWERTE.
"""

HACKGUT_VOLUMEN = {
    "hackgut_laufzeit": "0/0/12236",
    "hackgut_getriebe": "14882/0/2227",
    "hackgut_cm3": "14882/0/2237",
}
"""Woraus sich errechnet, wie viele Kubikmeter Hackgut die Austragschnecke gefördert hat.

Ihre Laufzeit seit der Inbetriebnahme, die Umdrehungen ihres Getriebes je
Minute und die Kubikzentimeter je Umdrehung. So steht es im Kesselblock
gemeldeter Hackgutanlagen: die Laufzeit unter "Zählerstände", die beiden
anderen unter "Austragung", "Stoker Einheit", "Austragung". Der Stoker
führt daneben eigene Werte mit denselben Namen, deshalb gilt hier nur die
Kennung. Entitäten entstehen daraus nicht, siehe
ETADataUpdateCoordinator.hackgut_volumen.
"""

AUSWEICHPFADE = {
    "abgas_temperatur": [["Eingänge", "Abgas Wendekammer"]],
    "ruecklauf_temperatur": [["Kessel", "Rücklauf"]],
    **{f"{k}_warmwasser": [["Eingänge", "Warmwasserspeicher"]] for k in WARMWASSER_SPEICHER},
    **{
        f"{k}_zustand": [["Warmwasserspeicher", "Warmwasser-Zustand detailliert"]]
        for k in WARMWASSER_SPEICHER
    },
    **{
        f"{k}_warmwasser": [["Warmwasser-Zustand detailliert", "Warmwasserspeicher"], ["Eingänge", "Warmwasserspeicher"]]
        for k in PUFFER_SPEICHER
    },
    "solar_kollektor": [["Zustand", "Kollektor", "Kollektor 1"]],
}
"""Weitere Namenspfade, falls der Hauptpfad im Funktionsblock fehlt.

Ein reiner Warmwasserspeicher (Funktionsblock "WW") nennt seinen Fühler
"Warmwasserspeicher", das Frischwassermodul "Warmwasser". Seinen Zustand
führt er unter "Warmwasserspeicher", das Frischwassermodul unter
"Warmwasser".

Das Warmwasser im Kombispeicher steht beim PufferFlex unter "Puffer >
Warmwasserbereich", beim älteren Funktionsblock "Puffer" unter
"Warmwasser-Zustand detailliert" - dieser Knoten ist dort zugleich der
Zustand.

Den Abgasfühler nennt ein Kessel "Abgas Wendekammer", so steht er im
Menübaum einer echten Anlage unter "Eingänge". Der Name "Abgas" ist dort
unbelegt: Unter ihm führt eine ältere Regelung den Wert auf der
Funktionsebene, siehe ANZEIGEWERTE.

Den Rücklauf führt ein Stückholzkessel von 2015 nicht unter "Eingänge",
sondern nur als Anzeigewert unter Kessel > Rücklauf, siehe
WEITERE_ANZEIGEWERTE. Kesseltemperatur, Abgas, Restsauerstoff und
Außentemperatur stehen dort ebenfalls auf der Funktionsebene; sie finden
schon die ANZEIGEWERTE und brauchen keinen eigenen Pfad.
"""

KENNUNGEN = {
    "kessel_temperatur": "0/11109/0",
    "ruecklauf_temperatur": "0/11160/0",
    "kessel_druck": "0/0/12180",
    "pellet_tagesbehälter": "0/0/12011",
    "kessel_soll": "0/0/13953",
    "restsauerstoff": "0/11108/2060",
    "abgas_temperatur": "0/11693/0",
    "pellet_gesamtverbrauch": "0/0/12016",
    "kessel_volllaststunden": "0/0/12153",
    "kessel_waermeleistung": "14877/0/2287",
    "kessel_waermemenge": "14877/0/2273",
    "kessel_ertrag_heute": "14877/0/12350",
    "kessel_strom": "0/0/14943",
    "umfeld_strom": "0/0/14945",
    "aschebox_verbrauch": "0/0/12013",
    "entaschung_verbrauch": "0/0/12012",
    "aschebox_schwelle": "0/0/12120",
    "hackgut_austragung": "0/2203/2001",
    "hackgut_stoker": "0/2201/2001",
    **{f"{k}_zustand": "0/0/12424" for k in FERNLEITUNGEN},
    **{
        f"{raum}_{art}": kennung
        for raum in RAEUME
        for art, kennung in {
            "temperatur": "0/0/12634",
            "soll": "0/0/12127",
            "ventil": "0/0/12925",
            "zustand": "0/0/19412",
        }.items()
    },
    **{
        f"{k}_{art}": kennung
        for k in EXTERNE_ANFORDERUNGEN
        for art, kennung in {
            "zustand": "0/0/12416",
            "angefordert": "0/11116/0",
            "pumpe": "0/11071/0",
            "temperatur": "0/0/14557",
            "leistung": "0/0/14556",
        }.items()
    },
    "twin_zustand": "0/0/12000",
    "twin_einschub": "0/0/12007",
    "twin_temperatur": "0/11109/0",
    "twin_abgas_temperatur": "0/11110/0",
    "twin_restsauerstoff": "0/11108/2060",
    "twin_volllaststunden": "0/0/12153",
    "kessel_zustand": "0/0/12000",
    "aussentemperatur": "0/11127/0",
    "puffer_ladezustand": "0/0/12528",
    "puffer_zustand": "0/0/12208",
    **{f"{k}_zustand": "0/0/12208" for k in WEITERE_PUFFER},
    **{f"{k}_ladezustand": "0/0/12528" for k in WEITERE_PUFFER},
    **{
        f"{praefix}_{art}": kennung
        for praefix, _name in HEIZKREIS_NAMEN.values()
        for art, kennung in {
            "vorlauf": "0/11060/0",
            "anforderung": "0/11124/2001",
            "zeitprogramm": "12113/0/1109",
        }.items()
    },
    **{f"{k}_warmwasser": "0/11148/0" for k in WARMWASSER_SPEICHER},
    **{f"{k}_warmwasser_unten": "0/11130/0" for k in WARMWASSER_SPEICHER},
    **{f"{k}_warmwasser": "0/11129/0" for k in PUFFER_SPEICHER},
    **{f"{k}_warmwasser_zustand": "0/0/12129" for k in PUFFER_SPEICHER},
    **{f"{k}_pufferpumpe_drehzahl": "0/0/12575" for k in WARMWASSER_SPEICHER},
    "lager_vorrat": "0/0/12015",
    "lager_warngrenze": "0/0/12042",
    "lager_maximum": "0/0/12790",
    "lager_zustand": "0/0/12423",
    "solar_kollektor": "0/11139/0",
    "solar_leistung": "0/0/12379",
    "solar_waermemenge": "0/0/12349",
    "solar_ertrag_heute": "0/0/12350",
    "solar_ertrag_gestern": "0/0/12769",
    "solar_zustand": "0/0/12183",
    "solar_pumpe": "0/11142/2001",
    "solar_kollektor_2": "0/11249/0",
    "solar_ventil_1": "0/11251/0",
    "solar_ventil_2": "0/11256/0",
    "partikelabscheider_zustand": "0/0/12733",
    "partikelabscheider_leistung_soll": "0/11318/2328",
    "partikelabscheider_leistung_max": "14912/0/15424",
    **{
        f"partikelabscheider{anhang}_{art}": f"{nummer}/0/{kennung}"
        for anhang, (_zusatz, nummer) in PARTIKEL_NETZTEILE.items()
        for art, _bezeichnung, _name, kennung, _symbol in PARTIKEL_WERTE
    },
    "brennwert_zustand": "0/0/12731",
    "pvm_heizstab": "0/0/14120",
    "pvm_temperatur_oben": "0/11718/0",
    "pvm_temperatur_mitte": "0/11719/0",
    "pvm_temperatur_unten": "0/11720/0",
    "pvm_zustand": "0/0/15219",
    "pvm_ertrag_heute": "0/0/12350",
    "pvm_ertrag_gestern": "0/0/12769",
    "brenner_anforderung": "0/0/12363",
    "brenner_temperatur": "0/0/12361",
    "brenner_leistung_soll": "0/0/12008",
    "brenner_volllaststunden": "0/0/12153",
    "brenner_zustand": "0/0/12289",
    "fremdwaerme_temperatur": "0/11112/0",
    "fremdwaerme_speicher": "0/11089/0",
    "fremdwaerme_zustand": "0/0/12386",
    "fremdwaerme_ladepumpe": "0/11088/2001",
}
"""Zweiter Weg zu einem Messwert: die hinteren drei Zahlen seiner URI.

Eine URI hat die Form /Modul/Funktionsblock/Funktion/Ein-Ausgang/Variable.
Die vorderen beiden Zahlen hängen an der einzelnen Anlage, die hinteren
drei bezeichnen das Objekt selbst - in den Menübäumen echter Anlagen
trägt dasselbe Objekt im selben Funktionsblock-Typ dieselben. Findet der
Namenspfad nichts, etwa weil ein Zweig anders liegt oder das Display auf
eine andere Sprache eingestellt ist, wird innerhalb des Funktionsblocks
nach dieser Kennung gesucht - nie außerhalb.

Aufgenommen sind Kennungen, die in einem echten Menübaum mit ihrem
Namen stehen. Heizkreis 2 bis 4 sind derselbe Funktionsblock-Typ wie
Heizkreis 1 und tragen deshalb dieselben, ebenso die weiteren Puffer
und Warmwasser.
Einzige Ausnahme ist das PV-Heizmodul: Von ihm gibt es noch keinen echten Menübaum, seine
Kennungen sind unbelegt. Greift eine davon, steht das in der Diagnose
unter "ueber_kennung_gefunden". Nur Messwerte: Tasten und Schalter
werden weiter ausschließlich über ihren Namen gefunden.

Den Zustand der Solaranlage führt eine neuere Anlage als "Solar-Zustand
detailliert" unter "Solaranlage", eine Regelung von 2017 als "Zustand"
gleich im Block Solar - beide mit der Kennung 12183. Die Kollektorpumpe
steht an der neueren Anlage unter "Ausgänge" und meldet mit ihrer
"Anforderung" Aus oder Ein. Die ältere führt keine Ausgänge, siehe
OHNE_AUSGAENGE.
"""

ANZEIGEWERTE = {
    "kessel_temperatur": "0/0/12161",
    "ruecklauf_temperatur": "0/0/12999",
    "restsauerstoff": "0/0/12164",
    "abgas_temperatur": "0/0/12162",
    "twin_temperatur": "0/0/12161",
    "twin_abgas_temperatur": "0/0/12162",
    "twin_restsauerstoff": "0/0/12164",
    "aussentemperatur": "0/0/12197",
    **{f"{d['praefix']}_vorlauf": "0/0/12241" for d in THERMOSTATE.values()},
    **{f"{d['praefix']}_raum": "0/0/12634" for d in THERMOSTATE.values()},
    **{f"{d['praefix']}_anforderung": "0/0/12090" for d in THERMOSTATE.values()},
    **{f"{k}_warmwasser": "0/0/12271" for k in WARMWASSER_SPEICHER},
    **{f"{k}_zustand": "0/0/12129" for k in WARMWASSER_SPEICHER},
    **{f"{k}_zustand": "0/0/12207" for k in PUFFER_SPEICHER},
    "lager_zustand": "0/0/12058",
    "fremdwaerme_temperatur": "0/0/12383",
    "fremdwaerme_speicher": "0/0/12491",
}
"""Dritter Weg zu einem Messwert: sein Anzeigewert auf der Funktionsebene.

Ältere Regelungen führen in ihren Funktionsblöcken keinen Zweig
"Eingänge" oder "Ausgänge". Belegt ist das am Menübaum einer Anlage mit
Software 3.42.0 von 2017 und Webservices 1.1: Die Kesseltemperatur steht
dort nur unter Kessel > Kessel > Kessel, der Vorlauf unter Heizkreis >
Vorlauf, das Warmwasser unter Warmwasserspeicher > Warmwasserspeicher.
Namenspfad und KENNUNGEN zeigen auf die Ein- und Ausgänge und finden an
so einer Anlage nichts.

Hier steht je Messwert die Kennung dieses Anzeigewerts, wie sie in jenem
Menübaum steht. Wo neuere Menübäume dasselbe Objekt führen, trägt es
dieselbe Kennung: "Kessel" 12161, "Außentemperatur" 12197, "Raum" 12634,
"Warmwasserspeicher" 12271 und der Zustand des Warmwasserspeichers 12129.
Den Zustand von Puffer, Warmwasserspeicher und Austragung meldet an der
älteren Anlage der Knoten der Funktion selbst.

Ob ein Heizkreis gerade läuft, sagt sonst die "Anforderung" seiner
Heizkreispumpe. Führt das Menü keine, sagt es sein Zustand mit der Kennung
12090. An der älteren Anlage ist das der Menüpunkt "Heizkreis" selbst, an
neueren "Heizkreis-Zustand detailliert". Wie daraus "Ein" oder "Aus" wird,
steht in pumpen.py.

Die Fremdwärme führt ihre beiden Temperaturen an jener Anlage nur unter
"Ladepumpe": "Fremdwärme" 12383 und "Speichertemperatur" 12491. Dieselben
Objekte stehen mit denselben Kennungen auch im Menübaum zweier neuerer
Anlagen, dort neben den Fühlern unter "Eingänge". Zustand und Ladepumpe
findet schon KENNUNGEN.

Gesucht wird erst, wenn Namenspfad und KENNUNGEN nichts gefunden haben,
und wie dort nur im eigenen Funktionsblock. Ein Treffer steht in der
Diagnose ebenfalls unter "ueber_kennung_gefunden".
"""

WEITERE_ANZEIGEWERTE = {
    "kessel_zustand": ("0/0/19402",),
    "twin_zustand": ("0/0/19402",),
    **{f"{k}_zustand": ("0/0/19403",) for k in PUFFER_SPEICHER},
    "ruecklauf_temperatur": ("0/0/12220",),
    **{f"{d['praefix']}_anforderung": ("0/0/13922",) for d in THERMOSTATE.values()},
    **{f"{k}_warmwasser": ("0/0/12291",) for k in WARMWASSER_SPEICHER},
    **{f"{k}_zustand": ("0/0/12195",) for k in WARMWASSER_SPEICHER},
    **{f"{k}_durchfluss": ("12785/0/0",) for k in WARMWASSER_SPEICHER},
    **{f"{k}_pufferpumpe_drehzahl": ("0/0/12295",) for k in WARMWASSER_SPEICHER},
}
"""Anzeigewerte, die ein Messwert neben dem aus ANZEIGEWERTE haben kann.

Kessel und Puffer nennen ihren Zustand unter "Kessel-Zustand detailliert"
und "Puffer-Zustand detailliert". Ein gemeldeter SH 20 führt diese
Menüpunkte nicht, sondern nur die darüber, 19402 und 19403, mit einer
kürzeren Liste von Zuständen: Bereit, Startvorgang, Heizen, Abstellen,
Glutabbrand. Der ausführliche geht deshalb vor.

Den Rücklauf führt die Regelung von 2017 als "Rücklaufmischer" 12999.
Ein Stückholzkessel von 2015 (Menübaum aus Issue 11) hat stattdessen
Kessel > Rücklauf mit der Kennung 12220, gelesen mit 69,1 °C bei 81,9 °C
Kesseltemperatur. Denselben Eintrag führt der Kessel-Block einer neueren
Anlage, dort neben dem Fühler unter "Eingänge".

Die Kennung 12220 heißt auch in Heizkreis, Puffer und Brennwert-
Wärmetauscher "Rücklauf". Gesucht wird deshalb wie bei allen Kennungen
nur im Funktionsblock des Messwerts, hier dem Kessel, und erst nach
ANZEIGEWERTE.

Ein Frischwassermodul trägt andere Kennungen als ein Warmwasserspeicher:
die Temperatur 12291, der Zustand 12195 und der Durchfluss 12785, alle
unter "Warmwasser". Eine neuere Anlage führt sie neben den Fühlern unter
"Eingänge". Eine Regelung mit Software 3.35 hat nur sie: Dort ist
"Warmwasser" selbst der Zustand, und der Durchfluss heißt "Sek.
Durchfluss [l/min]". Das Modul der ersten Generation nennt die Drehzahl
seiner einzigen Pumpe unter 12295. Das ist unbelegt, ein Menübaum davon
liegt noch nicht vor.
"""

OHNE_AUSGAENGE = {
    **{f"{k}_ladepumpe": "0/0/12274" for k in WARMWASSER_SPEICHER},
    **{f"{k}_zirkulationspumpe": "0/0/12273" for k in WARMWASSER_SPEICHER},
    **{f"{k}_ladepumpe": "0/11157/2001" for k in PUFFER_SPEICHER},
    **{f"{k}_pumpe": "0/11106/2001" for k in FERNLEITUNGEN},
    "solar_pumpe": "0/0/12278",
    "solar_ventil_1": "0/0/12754",
    "solar_ventil_2": "0/0/12777",
}
"""Woran eine Regelung ohne den Zweig "Ausgänge" zeigt, ob eine Pumpe läuft.

Alte Regelungen führen diesen Zweig nicht, so die Anlage mit Software von
2017. Ihre Pumpen stehen bei der Funktion, zu der sie gehören: "Warmwasser
Ladepumpe" 12274 unter "Warmwasserspeicher", "Kollektorpumpe" 12278 unter
"Solar", die Pufferladepumpe unter "Puffer oben" und die Fernpumpe unter
"Fernleitung", diese beiden mit derselben Kennung wie an neueren Anlagen.
Sie melden "Ein" oder "Aus", ebenso die "Zirkulation" 12273. Nur die
Kollektorpumpe nennt ihre Drehzahl, siehe pumpen.py.

Die Ventile zweier Kollektorfelder, 12754 und 12777, sind unbelegt: An
einer alten Regelung ist noch keine Anlage mit zwei Feldern gemeldet.

Gilt nur für Blöcke ohne "Ausgänge": Eine neuere Anlage führt dieselben
Menüpunkte auch dann, wenn es die Pumpe gar nicht gibt.
"""

OHNE_EINGAENGE = {
    **{f"{k}_warmwasser_unten": "0/0/12272" for k in WARMWASSER_SPEICHER},
    **{f"{k}_warmwasser": "0/0/12271" for k in PUFFER_SPEICHER},
    "solar_kollektor_2": "0/0/12756",
    **{
        f"{k}_{art}": kennung
        for k in EXTERNE_ANFORDERUNGEN
        for art, kennung in {
            "angefordert": "0/0/12151",
            "temperatur": "0/0/12006",
            "leistung": "0/0/12077",
        }.items()
    },
}
"""Was eine Regelung ohne den Zweig "Eingänge" bei der Funktion führt, zu der es gehört.

Der untere Fühler eines Warmwasserspeichers, das Warmwasser im älteren
Puffer, das zweite Kollektorfeld und was ein fremdes Gerät anfordert. Gilt nur für Blöcke ohne
"Eingänge": An einer neueren Anlage stehen dieselben Menüpunkte auch ohne
den Fühler da, und bei einer externen Anforderung haben sie dort nie
einen Wert. Eine alte Regelung lässt meist weg, was es nicht gibt: Die
Anlage mit Software von 2017 führt weder einen unteren Fühler noch eine
Zirkulation. Was trotzdem unbenutzt dasteht, nimmt der Koordinator wieder
heraus, siehe ETADataUpdateCoordinator._unbenutztes_entfernen.
"""

PUFFERFLEX_ANZEIGE = {1: "0/0/13191", 2: "0/0/13192"}
"""Oben und unten im PufferFlex, wenn die Regelung seine einzelnen Fühler nicht zeigt."""

FLEXIBLE_PFAD_MUSTER: dict[str, dict[str, tuple]] = {
    "kessel_temperatur": {
        "pfade": (
            ("Eingänge", "Kessel"),
            ("Inputs", "Boiler"),
            ("Kessel", "Kessel"),
        ),
        "namen": ("Kesseltemperatur", "Boiler temperature"),
        "ausschluss": (
            "soll",
            "setpoint",
            "min",
            "max",
            "pumpe",
            "pump",
            "zustand",
            "state",
            "status",
            "druck",
            "pressure",
            "abschalten",
            "gebläse",
            "anforderung",
            "leistung",
        ),
    },
    "ruecklauf_temperatur": {
        "pfade": (
            ("Eingänge", "Rücklauf"),
            ("Inputs", "Return"),
            ("Rücklauf", "Ist Temperatur"),
            ("Return", "Actual temperature"),
            ("Rücklaufmischer", "Ist Temperatur"),
            ("Return mixer", "Actual temperature"),
        ),
        "namen": ("Rücklauf", "Return", "Rücklauftemperatur", "Return temperature"),
        "ausschluss": (
            "soll",
            "setpoint",
            "min",
            "max",
            "pumpe",
            "pump",
            "zustand",
            "state",
            "status",
            "position",
            "solar",
        ),
    },
    "abgas_temperatur": {
        "pfade": (
            ("Eingänge", "Abgas Wendekammer"),
            ("Eingänge", "Abgas"),
            ("Inputs", "Flue gas"),
            ("Kessel", "Abgas"),
        ),
        "namen": (
            "Abgas Wendekammer",
            "Abgas",
            "Abgastemperatur",
            "Flue gas",
            "Flue gas temperature",
        ),
        "ausschluss": (
            "soll",
            "setpoint",
            "min",
            "max",
            "gebläse",
            "fan",
            "zustand",
            "state",
            "status",
            "emissionsmessung",
        ),
    },
    "restsauerstoff": {
        "pfade": (
            ("Eingänge", "Restsauerstoff", "Restsauerstoff"),
            ("Inputs", "Residual oxygen", "Residual oxygen"),
            ("Kessel", "Restsauerstoff"),
        ),
        "namen": ("Restsauerstoff", "Residual oxygen", "O2"),
        "ausschluss": (
            "soll",
            "setpoint",
            "anforderung",
            "demand",
            "zustand",
            "state",
            "status",
            "sensor typ",
            "type",
        ),
    },
    "kessel_druck": {
        "pfade": (
            ("Eingänge", "Kesseldruck"),
            ("Inputs", "Boiler pressure"),
            ("Kessel", "Kesseldruck"),
        ),
        "namen": ("Kesseldruck", "Boiler pressure"),
        "ausschluss": ("mindest", "min", "max", "notbetrieb", "emergency"),
    },
    "kessel_soll": {
        "pfade": (
            ("Kessel", "Kessel Soll"),
            ("Boiler", "Boiler setpoint"),
            ("Boiler", "Boiler target"),
        ),
        "namen": ("Kessel Soll", "Boiler setpoint", "Boiler target"),
        "ausschluss": ("angefordert", "requested", "min", "max"),
    },
    "kessel_zustand": {
        "pfade": (
            ("Kessel", "Kessel-Zustand detailliert"),
            ("Boiler", "Boiler state detailed"),
            ("Boiler", "Boiler-State detailed"),
        ),
        "namen": (
            "Kessel-Zustand detailliert",
            "Kessel Zustand",
            "Boiler state detailed",
            "Boiler-State detailed",
        ),
        "ausschluss": ("soll", "min", "max"),
    },
    "aussentemperatur": {
        "pfade": (
            ("Außentemperatur", "Außentemperaturfühler"),
            ("Eingänge", "Außentemperatur"),
            ("System", "Außentemperatur"),
            ("Inputs", "Outside temperature"),
            ("Outside temperature", "Outside temperature sensor"),
        ),
        "namen": (
            "Außentemperaturfühler",
            "Außentemperatur",
            "Outside temperature",
            "Outside temp",
        ),
        "ausschluss": (
            "schnittstellen",
            "interface",
            "verzögert",
            "delayed",
            "heizgrenze",
            "min",
            "max",
            "solar",
            "zustand",
            "state",
            "kalibrier",
            "offset",
            "fixwert",
            "typ",
        ),
    },
    **{
        f"{k}_ladezustand": {
            "pfade": (
                ("Puffer", "Ladezustand"),
                ("Buffer", "Charge state"),
                ("Buffer", "State of charge"),
            ),
            "namen": ("Ladezustand", "Charge state", "State of charge"),
            "ausschluss": ("soll", "min", "max", "solar"),
        }
        for k in PUFFER_SPEICHER
    },
    **{
        f"{k}_zustand": {
            "pfade": (
                ("Puffer", "Puffer-Zustand detailliert"),
                ("Buffer", "Buffer state detailed"),
            ),
            "namen": ("Puffer-Zustand detailliert", "Buffer state detailed"),
            "ausschluss": ("soll", "min", "max", "solar"),
        }
        for k in PUFFER_SPEICHER
    },
    **{
        f"{d['praefix']}_vorlauf": {
            "pfade": (
                ("Eingänge", "Vorlauf"),
                ("Inputs", "Flow"),
                ("Heizkreis", "Vorlauf"),
                ("Heating circuit", "Flow"),
            ),
            "namen": ("Vorlauf", "Vorlauftemperatur", "Flow", "Flow temperature"),
            "ausschluss": (
                "soll",
                "min",
                "max",
                "kurve",
                "curve",
                "-10",
                "+10",
                "absenk",
                "primär",
                "primary",
                "solar",
            ),
        }
        for d in THERMOSTATE.values()
    },
    **{
        f"{k}_warmwasser": {
            "pfade": (
                ("Eingänge", "Warmwasser"),
                ("Eingänge", "Warmwasserspeicher"),
                ("Inputs", "Hot water"),
                ("Inputs", "Domestic hot water"),
            ),
            "namen": ("Warmwasser", "Warmwasserspeicher", "Hot water", "Domestic hot water"),
            "ausschluss": (
                "unten",
                "bottom",
                "soll",
                "setpoint",
                "max",
                "min",
                "zustand",
                "state",
                "pumpe",
                "pump",
                "zirkulation",
                "circulation",
                "ladezeiten",
                "bereich",
            ),
        }
        for k in WARMWASSER_SPEICHER
    },
    "lager_vorrat": {
        "pfade": (("Vorrat",), ("Stock",)),
        "namen": ("Vorrat", "Stock"),
        "ausschluss": ("warngrenze", "warning", "maximal", "max", "min"),
    },
    "lager_zustand": {
        "pfade": (("Austragung", "Austragung-Zustand detailliert"),),
        "namen": ("Austragung-Zustand detailliert", "Discharge state detailed"),
        "ausschluss": ("laufzeit", "runtime"),
    },
    "solar_kollektor": {
        "pfade": (("Eingänge", "Kollektor"), ("Inputs", "Collector")),
        "namen": ("Kollektor", "Collector"),
        "ausschluss": ("min", "max", "pumpe", "pump", "differenz"),
    },
    "solar_leistung": {
        "pfade": (("Leistung",), ("Output",)),
        "namen": ("Leistung", "Output"),
        "ausschluss": ("wärmemenge", "ertrag", "yield"),
    },
    "solar_waermemenge": {
        "namen": ("Wärmemenge", "Heat amount", "Heat energy"),
        "ausschluss": (),
    },
    "solar_ertrag_heute": {
        "namen": ("Ertrag heute", "Yield today"),
        "ausschluss": (),
    },
    "solar_ertrag_gestern": {
        "namen": ("Ertrag gestern", "Yield yesterday"),
        "ausschluss": (),
    },
}
"""Woran ein fehlender Messwert im Menübaum zu erkennen sein könnte - nur als Vorschlag.

Je Messwert die Enden möglicher Wege ("pfade"), mögliche Namen des
Objekts ("namen") und Wörter, die einen Weg ausschließen ("ausschluss"),
etwa "soll" oder "pumpe". Anders als DISCOVERY_PATHS, KENNUNGEN und
ANZEIGEWERTE ist das eine Vermutung: Die deutschen Namen stammen aus
Menübäumen echter Anlagen, stehen dort aber an anderer Stelle; die
englischen sind an keinem Menübaum belegt.

Deshalb übernimmt die Erkennung einen solchen Treffer nie von selbst.
Er erscheint beim Zuordnen von Hand als Vorschlag, und auch das nur,
wenn seine Einheit zum Messwert passt, siehe vorschlaege_fuer_zuordnung
und config_flow.py. An dreizehn bekannten Menübäumen findet die Suche
nichts, was die übrigen Stufen nicht schon gefunden hätten.
"""

PUFFER_VOLUMEN = ("Gesamtvolumen", "0/0/13520")
"""Name und Kennung des Gesamtvolumens eines Puffers in Litern.

Der PufferFlex führt es unter Einstellungen. Eine Anlage meldet es über
die Webservices als beschreibbar, von 50 bis 500000 l, ab Werk 1000 l.
Mit ihm rechnet die Prognose, und das Zahlenfeld "Puffervolumen" stellt
es, siehe const.ZAHLEN.

Der ältere Funktionsblock "Puffer" führt kein Gesamtvolumen. Dort trägt
der Nutzer die Liter ein, bei der Einrichtung oder im Zahlenfeld.

Das "Effektive Puffervolumen" liest die Integration nicht. Beim
PufferFlex steht es im Menübaum bei der Leistungsregelung, folgt dem
Gesamtvolumen und ist nicht beschreibbar. Der ältere Puffer führt es nur
mit mehr als seinen zwei Fühlern ab Werk, dort als Einstellwert. Die
Menübäume dazu stehen in tests/fixtures/fub_puffer_2_fuehler.xml und
fub_puffer_5_fuehler.xml.
"""

ALTE_PUFFER_FUEHLER = (
    "Puffer oben",
    "Puffer oben/mitte",
    "Puffer mitte",
    "Puffer mitte/unten",
    "Puffer unten",
)
"""So heißen die Fühler beim älteren Funktionsblock "Puffer", von oben nach unten.

Er kennt kein "Fühler 1 … 9" wie PufferFlex. Gleich benannte Fühler mit
Zusatz ("Puffer oben Solar", "Puffer oben Frischwasser") gehören zur
Solar- bzw. Frischwasserregelung und zählen nicht mit.
"""

ALTE_PUFFER_FUNKTION = ["Puffer"]
"""Wo die Fühler des älteren Puffers stehen, wenn der Zweig "Eingänge" fehlt.

Siehe ANZEIGEWERTE: An einer älteren Regelung hängen "Puffer oben" und
"Puffer unten" nur als Anzeigewerte unter Puffer > Puffer.
"""

_FUEHLER_NAME_RE = re.compile(r"^F[uü]hler\s*(\d+)", re.IGNORECASE)

_SCHALTER_NAMEN = (
    "ein/aus taste",
    "ein/aus-taste",
    "e/a taste",
    "ein/aus",
    "on/off button",
    "i/o key",
)
"""Objektnamen, die eindeutig einen Ein/Aus-Schalter bezeichnen.

Bewusst eng gehalten. Ein Name wie "Betriebsart" oder "Kessel" könnte
auch an einem Messwert oder einer mehrstufigen Einstellung hängen - und
dort einen Rohwert hineinzuschreiben wäre in einer Heizungssteuerung
kein Schönheitsfehler. Was die Liste findet, prüft anschließend
/user/varinfo noch einmal nach.
"""

BETRIEBSART_ROLES = {schluessel: angaben["role"] for schluessel, angaben in SELECTS.items()}
"""Welcher Funktionsblock zu welcher Betriebsart-Auswahl gehört."""

RAUM_EXTERN = ["Eingänge", "Raumtemperatur über externe Schnittstellen"]
"""Wohin ein Raumfühler über die externe Schnittstelle seinen Wert schreibt.

Das Objekt gibt es nur, wenn der Heizkreis im ETA-Assistenten mit
"Raumfühler ext. Schnittstelle" eingerichtet ist. Darunter liegen "Raum"
(der Wert, mit dem die Anlage regelt) und "Zeitüberwachung" (nach so
vielen Sekunden ohne neuen Wert verwirft sie ihn).
"""


def thermostat_objekte(praefix):
    """Die beschreibbaren Objekte eines Thermostats und wie sie gefunden werden.

    Nur über den Namen, nie über die Kennung - wie bei Tasten und
    Schaltern. Ein Pfad ist eine Liste, ein bloßer Name wird im ganzen
    Funktionsblock gesucht.
    """
    return {
        f"{praefix}_raum_extern": RAUM_EXTERN,
        f"{praefix}_zeitueberwachung": [*RAUM_EXTERN, "Zeitüberwachung"],
        f"{praefix}_raum_soll": "Raum Soll",
    }


HEIZKURVE_TEILE = {
    "kurve_minus10": ("Vorlauf bei -10°C",),
    "kurve_plus10": ("Vorlauf bei +10°C",),
    "vorlauf_absenkung": ("Vorlauf Absenkung",),
    "heizgrenze_heizen": ("Heizgrenze für [Heizen]", "Heizgrenze Tag"),
    "heizgrenze_absenken": ("Heizgrenze für [Absenken]", "Heizgrenze Nacht"),
    "vorlauf_max": ("Vorlauf Max",),
}
"""Die stellbaren Werte der Heizkurve eines Heizkreises und ihre Namen im Menübaum.

Unter Heizkreis > Heizkurve stehen "Vorlauf bei -10°C", "Vorlauf bei
+10°C" und "Vorlauf Absenkung", um so viel liegt der Vorlauf im Absenken
tiefer. Unter Heizkreis stehen die Heizgrenzen: an einer Anlage von 2017
als "Heizgrenze Tag" und "Heizgrenze Nacht", an neueren als "Heizgrenze
für [Heizen]" und "… [Absenken]". So in drei echten Menübäumen. Unter
Heizkreis > Vorlauf steht "Vorlauf Max", die Obergrenze des Vorlaufs: Am
Display lässt sie sich nur mit Passwort stellen, hier wird sie nur gelesen
und im Bild der Heizkurve gezeigt, siehe const.HEIZKURVE_ZAHLEN. Gesucht
wird nur über den Namen, nie über die Kennung: Die Werte werden
beschrieben. Führt ein Block einen Namen doppelt, gilt der erste.
"""


def heizkurve_objekte(praefix):
    """Die Schlüssel der Heizkurve eines Heizkreises und die Namen, unter denen sie stehen."""
    return {f"{praefix}_{teil}": namen for teil, namen in HEIZKURVE_TEILE.items()}


VERBRAUCHSKORREKTUR = "Verbrauchskorrektur"
"""So heißt die Einstellung am Pelletkessel, die den gezählten Verbrauch angleicht.

An einer echten Anlage steht sie unter "Kessel > Einschub", gleich neben
der "Brennstoffverstärkung", die in die Verbrennung eingreift. Gesucht
wird deshalb nur über den Namen, nie über die Kennung: Der Wert wird
beschrieben.
"""


HEIZZEITEN = ["Heizkreis", "Heizzeiten"]
"""Darunter liegt das Zeitprogramm eines Heizkreises.

Je Wochentag "Zeitfenster 1" bis "Zeitfenster 3" und der "Wert außerhalb
der Zeitfenster". So an zwei echten Anlagen gesehen.
"""


ABSENKWERT = "Wert außerhalb der Zeitfenster"
"""Die Raumtemperatur eines Tages außerhalb seiner Zeitfenster."""


def _zeitfenster(fub, praefix):
    """Die Zeitfenster eines Heizkreises und je Tag der Wert außerhalb, nur über die Namen.

    Beides wird beschrieben, deshalb nie über Kennungen.
    """
    heizzeiten = _find_path(fub, HEIZZEITEN) if fub is not None else None
    if heizzeiten is None:
        return {}
    return _zeitfenster_unter(heizzeiten, praefix)


def _zeitfenster_unter(programm, praefix):
    """Je Wochentag die drei Zeitfenster und den Wert außerhalb unter einem Zeitprogramm."""
    heizzeiten = programm
    gefunden = {}
    for tag, name in WOCHENTAGE.items():
        for nummer in range(1, ZEITFENSTER_JE_TAG + 1):
            knoten = _find_path(heizzeiten, [name, f"Zeitfenster {nummer}"])
            if knoten is not None and knoten.get("@uri"):
                gefunden[zeitfenster_schluessel(praefix, tag, nummer)] = knoten["@uri"]
        knoten = _find_path(heizzeiten, [name, ABSENKWERT])
        if knoten is not None and knoten.get("@uri"):
            gefunden[absenkwert_schluessel(praefix, tag)] = knoten["@uri"]
    return gefunden


WEITERE_ZEITPROGRAMME = {
    _rolle(k): k for k in [*PUFFER_SPEICHER, *WARMWASSER_SPEICHER]
}
"""In diesen Funktionsblöcken stehen Lade- und Bereitschaftszeiten - Rolle -> Komponente.

An einer echten Anlage gesehen: "Puffer > Erzeuger Kessel/Puffer >
Ladezeiten", "Puffer > Warmwasserbereich > Ladezeiten" und beim
Frischwassermodul "Warmwasser > Bereitschaftszeiten", an der Zweitanlage
"Puffer > Puffer oben > Ladezeiten", an einer Testanlage mit
Warmwasserspeicher (Block "WW") "Warmwasserspeicher > Ladezeiten" und,
wo eine Zirkulation aktiviert ist, "Zirkulation > Zirkulationszeiten".
Gesucht wird deshalb nicht über feste Pfade, sondern nach jedem Knoten,
der je Wochentag Zeitfenster hat.
"""

WARMWASSER_MAXIMUM = "Warmwasserspeicher max."
"""Die höchste Temperatur eines Warmwasserspeichers, im selben Block wie seine Ladezeiten."""

WARMWASSER_SOLL = ("Soll Temperatur", "Warmwasserspeicher Soll")
"""So heißt die Solltemperatur im Warmwasserbereich eines Puffers.

Den Warmwasserbereich samt "Ladezeiten" führt ein PufferFlex im Menübaum
auch dann, wenn er gar kein Kombispeicher ist - so an der Anlage des
Nutzers. Ob er eingerichtet ist, verrät seine Solltemperatur: Dort meldet
"Puffer > Warmwasserbereich > Soll Temperatur" keine Einheit, an einer
Testanlage mit Kombispeicher "°C". Im älteren Puffer heißt sie
"Warmwasserspeicher Soll".
"""

ZIRKULATION = "Zirkulation"
"""Der Knoten, unter dem die Zirkulationszeiten stehen - zugleich der Zustand der Zirkulation.

Ein Warmwasserspeicher führt ihn auch ohne Zirkulation, samt
Zirkulationszeiten. An einer Testanlage meldete er dann "xxx" (Block
"WW 2" ohne Zirkulation), mit Zirkulation "Aus" (Block "WW"). Nur dann
gehören die Zirkulationszeiten in die Karte.
"""


def _finde_namen(knoten, name: str):
    """Die URI des ersten Objekts mit diesem Namen irgendwo unterhalb, oder None."""
    for kind in _as_list(knoten.get("object")):
        if kind.get("@name", "").casefold() == name.casefold() and kind.get("@uri"):
            return kind["@uri"]
        gefunden = _finde_namen(kind, name)
        if gefunden:
            return gefunden
    return None


def _ist_zeitprogramm(knoten) -> bool:
    """Hat der Knoten je Wochentag ein "Zeitfenster 1"?"""
    return all(
        _find_path(knoten, [name, "Zeitfenster 1"]) is not None for name in WOCHENTAGE.values()
    )


def _weitere_zeitprogramme(fub, komponente, namen_aus):
    """Die Zeitprogramme eines Funktionsblocks, außer den Heizzeiten eines Heizkreises.

    Schlüssel wie bei den Heizzeiten, als Präfix Komponente und Kennung
    des Programms, etwa puffer_12130_zeitfenster_monday_1. Haben zwei
    Programme dieselbe Kennung, kommt beim zweiten der Rest seiner URI
    dazu, damit sich ihre Fenster nicht vermischen. In namen_aus landet je
    Präfix der Weg im Menübaum, damit die Karte das Programm benennen kann,
    und - falls der Block eine hat - die URI von WARMWASSER_MAXIMUM. Liegt
    ein Programm eines Puffers im Warmwasserbereich, kommt die URI von
    dessen Solltemperatur dazu, siehe WARMWASSER_SOLL; liegt es unter
    einem Knoten "Zirkulation", dessen URI, siehe ZIRKULATION.
    """
    gefunden = {}
    maximum = _finde_namen(fub, WARMWASSER_MAXIMUM) if fub is not None else None

    def soll_im_bereich(bereich):
        if bereich is None or not komponente.startswith("puffer"):
            return None
        namen = {name.casefold() for name in WARMWASSER_SOLL}
        for kind in _as_list(bereich.get("object")):
            if kind.get("@name", "").casefold() in namen and kind.get("@uri"):
                return kind["@uri"]
        return None

    def suchen(knoten, pfad, bereich=None, zirkulation=None):
        for kind in _as_list(knoten.get("object")):
            name = kind.get("@name", "")
            if not _ist_zeitprogramm(kind):
                suchen(
                    kind,
                    [*pfad, name],
                    kind if "warmwasser" in name.casefold() else bereich,
                    kind.get("@uri") if name.casefold() == ZIRKULATION.casefold() else zirkulation,
                )
                continue
            teile = (kind.get("@uri") or "").strip("/").split("/")
            if len(teile) < 3:
                continue
            praefix = f"{komponente}_{teile[2]}"
            if praefix in namen_aus:
                praefix = f"{komponente}_{'_'.join(teile[2:])}"
            if praefix in namen_aus:
                _LOGGER.debug("ETA: Zeitprogramm %s doppelt im Menübaum, übersprungen", kind.get("@uri"))
                continue
            gefunden.update(_zeitfenster_unter(kind, praefix))
            namen_aus[praefix] = {
                "komponente": komponente,
                "pfad": [*pfad, name],
                "maximum_uri": maximum,
                "soll_uri": soll_im_bereich(bereich),
                "zirkulation_uri": zirkulation,
            }

    if fub is not None:
        suchen(fub, [])
    return gefunden


SWITCH_ROLES = {
    "kessel_schalter": "kessel",
    **{
        f"{praefix}_schalter": _rolle(heizkreis)
        for heizkreis, (praefix, _name) in HEIZKREIS_NAMEN.items()
    },
    **{f"{k}_schalter": k for k in EXTERNE_ANFORDERUNGEN},
}


def _as_list(node):
    if node is None:
        return []
    if isinstance(node, list):
        return node
    return [node]


def _vergleichsname(name) -> str:
    """Ein Name so, wie er verglichen wird: ohne Leerzeichen am Rand, ohne Groß und Klein.

    Manche Anlagen melden Namen mit einem Leerzeichen am Ende, etwa "Sys "
    oder "Puffer ". Am Display und im Formular ist das nicht zu sehen.
    """
    return (name or "").strip().casefold()


def _find_path(node, names):
    """Sucht rekursiv den 'object'-Knoten entlang des angegebenen Namenspfads."""
    if not names:
        return node
    target = _vergleichsname(names[0])
    for child in _as_list(node.get("object")):
        if _vergleichsname(child.get("@name")) == target:
            found = _find_path(child, names[1:])
            if found is not None:
                return found
    return None


def _find_fub(fubs, fub_name):
    target = _vergleichsname(fub_name)
    for fub in fubs:
        if _vergleichsname(fub.get("@name")) == target:
            return fub
    return None


RAUM_NUMMERN = range(10441, 10457)
"""Die Nummern der Räume einer Einzelraumregelung, der Reihe nach, siehe const.RAEUME."""


def raum_nach_nummer(uri: str | None) -> str | None:
    """Welcher Raum einer Einzelraumregelung hinter der Adresse eines Funktionsblocks steht, sonst None."""
    letzte = (uri or "").rstrip("/").rsplit("/", 1)[-1]
    if not letzte.isdigit() or int(letzte) not in RAUM_NUMMERN:
        return None
    return f"raum{RAUM_NUMMERN.index(int(letzte)) + 1}"


NUMMERN_DER_ROLLE = {
    "pufferflex": ("1060", "1025"),
    "fwm": ("1053", "1011", "1023"),
    "lager": ("1020", "1021"),
    "solar": ("1022",),
}
"""Womit die Nummern der Blöcke dieser Rollen beginnen, siehe bloecke.NUMMERN und _nach_nummer_finden."""


SYS_NUMMER = "1024"
"""Die Nummer des Blocks mit der Außentemperatur ohne ihre letzte Ziffer, siehe bloecke.NUMMERN."""


def _resolve_fubs_by_role(fubs, fub_name_overrides, fub_adressen=None):
    """Ordnet jeder FUB-Rolle einmalig den passenden FUB-Knoten zu.

    Zuerst gilt die gespeicherte Adresse des Blocks, siehe bloecke.py. Sie
    bleibt, wenn jemand den Block am Display umbenennt, und trennt zwei
    Blöcke desselben Namens. Ältere Einrichtungen kennen nur Namen, für
    sie gilt alles Folgende.

    Ein vom Nutzer im Setup angegebener Name hat immer Vorrang vor den
    ETA-Standardnamen, da FUBs am Gerät umbenannt werden können.

    Das Formular speichert auch unveränderte Vorbelegungen. Ist der
    gespeicherte Name selbst ein Standardname der Rolle, werden deshalb
    danach die übrigen Standardnamen probiert - sonst bliebe etwa "HK 2"
    unentdeckt, nur weil das Formular "HK2" vorbelegt hat. Ein wirklich
    eigener Name gilt dagegen allein.

    Jeder Funktionsblock gehört zu höchstens einer Rolle. Zuerst bekommt
    jede Rolle den Block, dessen Namen sie gespeichert hat; erst danach
    greifen die übrigen Standardnamen, und zwar nur auf Blöcke, die noch
    frei sind. Sonst nähme etwa Puffer 1 mit seinem Standardnamen "Puffer"
    den Block, den Puffer 3 ausdrücklich so genannt hat.

    Bleibt der Block mit der Außentemperatur dabei übrig, zählt seine
    Nummer, siehe _sys_nach_nummer. Ebenso, wenn ein umbenannter Puffer,
    ein Warmwasser, das Lager oder Solar übrig bleibt, siehe
    _nach_nummer_finden. Die Räume einer Einzelraumregelung kommen immer
    nach ihrer Nummer dazu.
    """
    overrides = fub_name_overrides or {}
    resolved = {}
    vergeben = set()
    nach_adresse = {fub.get("@uri"): fub for fub in fubs}

    for role, adresse in (fub_adressen or {}).items():
        fub = nach_adresse.get(adresse) if adresse else None
        if fub is not None and id(fub) not in vergeben:
            resolved[role] = fub
            vergeben.add(id(fub))

    for role in FUB_ROLE_DEFAULT_NAMES:
        if role in resolved:
            continue
        fub = _find_fub(fubs, overrides[role]) if overrides.get(role) else None
        if fub is not None and id(fub) not in vergeben:
            resolved[role] = fub
            vergeben.add(id(fub))

    for role, default_names in FUB_ROLE_DEFAULT_NAMES.items():
        override = overrides.get(role)
        if role in resolved or (
            override
            and _vergleichsname(override) not in {name.casefold() for name in default_names}
        ):
            continue
        for name in default_names:
            fub = _find_fub(fubs, name)
            if fub is not None and id(fub) not in vergeben:
                resolved[role] = fub
                vergeben.add(id(fub))
                break

    sys_name = overrides.get("sys")
    if "sys" not in resolved and (
        not sys_name or _vergleichsname(sys_name) in {n.casefold() for n in FUB_ROLE_DEFAULT_NAMES["sys"]}
    ):
        fub = _sys_nach_nummer([fub for fub in fubs if id(fub) not in vergeben])
        if fub is not None:
            resolved["sys"] = fub
    resolved |= _nach_nummer_finden(
        [fub for fub in fubs if id(fub) not in vergeben], overrides, resolved
    )
    for fub in fubs:
        if raum := raum_nach_nummer(fub.get("@uri")):
            resolved[raum] = fub
    return resolved


def _nach_nummer_finden(fubs, namen, gefunden) -> dict[str, dict]:
    """Umbenannte Blöcke zu eingerichteten Teilen, die unter ihrem Standardnamen nicht zu finden sind.

    Einrichtungen bis 0.32 haben nur einen Namen gespeichert, und zwar den
    Standardnamen, auch wenn der Block am Display anders heißt. Dann fehlen
    alle Werte dieses Teils. Zugeordnet wird nur, wenn es eindeutig ist:
    Genau ein Teil dieser Art fehlt, und genau ein Block dieser Art ist
    noch frei. Hat der Nutzer einen eigenen Namen gewählt, gilt nur der.
    """
    treffer = {}
    for anfang, nummern in NUMMERN_DER_ROLLE.items():
        rollen = [rolle for rolle in namen if re.fullmatch(rf"{anfang}\d*", rolle)]
        offen = [rolle for rolle in rollen if rolle not in gefunden]
        frei = [
            fub for fub in fubs
            if (fub.get("@uri") or "").rstrip("/").rsplit("/", 1)[-1][:-1] in nummern
        ]
        if len(offen) != 1 or len(frei) != 1:
            continue
        rolle = offen[0]
        standard = {name.casefold() for name in FUB_ROLE_DEFAULT_NAMES[rolle]}
        if not namen[rolle] or _vergleichsname(namen[rolle]) in standard:
            treffer[rolle] = frei[0]
    return treffer


def _sys_nach_nummer(fubs) -> dict | None:
    """Der Block mit der Außentemperatur, wenn er am Display umbenannt ist, erkannt an SYS_NUMMER.

    Einrichtungen bis 0.32 haben den Standardnamen "Sys" gespeichert, auch
    wenn der Block anders heißt. Die Außentemperatur fehlte dann. Der
    Block gehört zu jeder Anlage, deshalb sucht ihn die Integration selbst,
    statt auf eine neue Einrichtung zu warten. Führt das Menü mehrere,
    bleibt es dabei, dass keiner gilt.
    """
    gefunden = [
        fub for fub in fubs if (fub.get("@uri") or "").rstrip("/").rsplit("/", 1)[-1][:-1] == SYS_NUMMER
    ]
    return gefunden[0] if len(gefunden) == 1 else None


def _block_eintraege(fub) -> list[tuple[tuple[str, ...], str]]:
    """Alle benannten Objekte eines Funktionsblocks: der Weg dorthin und die Adresse.

    In der Reihenfolge der Anlage. Steht eine Adresse mehrfach im Block,
    zählt die erste Stelle.
    """
    eintraege: list[tuple[tuple[str, ...], str]] = []
    gesehen: set[str] = set()

    def sammeln(knoten, weg: tuple[str, ...]) -> None:
        for kind in _as_list(knoten.get("object")):
            if not isinstance(kind, dict):
                continue
            name = (kind.get("@name") or "").strip()
            uri = (kind.get("@uri") or "").strip()
            pfad = (*weg, name) if name else weg
            if name and uri and uri not in gesehen:
                gesehen.add(uri)
                eintraege.append((pfad, uri))
            sammeln(kind, pfad)

    if isinstance(fub, dict):
        sammeln(fub, ())
    return eintraege


def _ausgeschlossen(pfad: tuple[str, ...], ausschluss: tuple[str, ...]) -> bool:
    """Ob im Weg eines der Wörter steht, die einen Vorschlag ausschließen."""
    gesamt = " ".join(pfad).casefold()
    return any(wort.casefold() in gesamt for wort in ausschluss)


def _vermutung(eintraege: list[tuple[tuple[str, ...], str]], key: str) -> str | None:
    """Die Adresse, die nach FLEXIBLE_PFAD_MUSTER zu einem Messwert passen könnte.

    Zuerst die Wege, die auf eines der Muster enden, dann die bloßen
    Namen. Ein Weg mit einem Ausschlusswort zählt nicht.
    """
    muster = FLEXIBLE_PFAD_MUSTER.get(key)
    if not muster:
        return None
    ausschluss = muster.get("ausschluss", ())
    for ende in muster.get("pfade", ()):
        ziel = tuple(_vergleichsname(teil) for teil in ende)
        for pfad, uri in eintraege:
            if tuple(_vergleichsname(teil) for teil in pfad[-len(ziel) :]) == ziel and not (
                _ausgeschlossen(pfad, ausschluss)
            ):
                return uri
    namen = {_vergleichsname(name) for name in muster.get("namen", ())}
    for pfad, uri in eintraege:
        if _vergleichsname(pfad[-1]) in namen and not _ausgeschlossen(pfad, ausschluss):
            return uri
    return None


_ZEITPLAN_NAMEN = {_vergleichsname(tag) for tag in WOCHENTAGE.values()} | {"absenktemperatur"}


def _im_zeitprogramm(pfad: tuple[str, ...]) -> bool:
    """Ob ein Weg durch ein Zeitprogramm führt: über einen Wochentag oder ein Zeitfenster.

    Solche Einträge sind Schaltzeiten, kein Messwert. Ein Zeitprogramm
    hat an jedem Wochentag drei Fenster - sie füllten die Auswahl beim
    Zuordnen, ohne dass je eines passte.
    """
    return any(
        _vergleichsname(teil) in _ZEITPLAN_NAMEN or _vergleichsname(teil).startswith("zeitfenster ")
        for teil in pfad
    )


def _block_des_messwerts(key, fubs_by_role, twin):
    """Der Funktionsblock, in dem die Erkennung einen Messwert sucht - None, wenn es ihn nicht gibt."""
    eintrag = DISCOVERY_PATHS.get(key) or PUMPEN.get(key)
    if eintrag is None:
        return None
    if twin is not None and key in TWIN_SCHLUESSEL:
        return twin
    return fubs_by_role.get(eintrag[0])


def _bloecke(parsed, fub_name_overrides, fub_adressen=None):
    """Die Funktionsblöcke eines gelesenen Menübaums je Rolle und der Block "Twin", wenn er gewählt ist."""
    wurzel = parsed.get("eta", {}).get("menu", {}) if isinstance(parsed, dict) else {}
    fubs = _as_list(wurzel.get("fub") if isinstance(wurzel, dict) else None)
    fubs_by_role = _resolve_fubs_by_role(fubs, fub_name_overrides, fub_adressen)
    twin = fubs_by_role.get("twin") if "twin" in (fub_name_overrides or {}) else None
    return fubs_by_role, twin


def kandidaten_fuer_zuordnung(
    parsed, schluessel, fub_name_overrides=None, fub_adressen=None
) -> dict[str, dict[str, str]]:
    """Je Messwert die Einträge seines Funktionsblocks, die sich ihm von Hand zuordnen lassen.

    Je Adresse der Weg im Block, etwa "Kessel › Rücklauf". Zur Wahl steht
    nur der eigene Funktionsblock des Messwerts, ohne die Einträge seiner
    Zeitprogramme. Ob ein Eintrag nach Art und Einheit passt, zeigt erst
    sein gelesener Wert, siehe zuordnung.passt. Für Messwerte, die sich
    nicht zuordnen lassen (zuordnung.zuordenbar), und für gesperrte
    Funktionsblöcke (weitere_werte.gesperrt) gibt es nichts.

    Führt der Block an einer Stelle zwei Objekte desselben Namens mit
    verschiedenen Adressen, bekommt das zweite eine Nummer - wie bei den
    weiteren Werten, siehe weitere_werte.menue_werte.
    """
    fubs_by_role, twin = _bloecke(parsed, fub_name_overrides, fub_adressen)
    ergebnis: dict[str, dict[str, str]] = {}
    for key in schluessel:
        fub = _block_des_messwerts(key, fubs_by_role, twin)
        if fub is None or not zuordenbar(key) or gesperrt(fub):
            continue
        eintraege: dict[str, str] = {}
        vergeben: dict[tuple[str, ...], int] = {}
        for pfad, uri in _block_eintraege(fub):
            vergeben[pfad] = vergeben.get(pfad, 0) + 1
            if not _im_zeitprogramm(pfad):
                weg = " › ".join(pfad)
                eintraege[uri] = weg if vergeben[pfad] == 1 else f"{weg} ({vergeben[pfad]})"
        ergebnis[key] = eintraege
    return ergebnis


def vorschlaege_fuer_zuordnung(
    parsed, schluessel, fub_name_overrides=None, fub_adressen=None
) -> dict[str, str]:
    """Je Messwert die Adresse, die FLEXIBLE_PFAD_MUSTER für ihn vermutet.

    Nur ein Vorschlag für die Zuordnung von Hand, nie von selbst
    übernommen - siehe FLEXIBLE_PFAD_MUSTER. Messwerte ohne Vermutung
    fehlen.
    """
    fubs_by_role, twin = _bloecke(parsed, fub_name_overrides, fub_adressen)
    vorschlaege: dict[str, str] = {}
    for key in schluessel:
        fub = _block_des_messwerts(key, fubs_by_role, twin)
        if fub is None or not zuordenbar(key) or gesperrt(fub):
            continue
        uri = _vermutung(
            [(pfad, uri) for pfad, uri in _block_eintraege(fub) if not _im_zeitprogramm(pfad)],
            key,
        )
        if uri:
            vorschlaege[key] = uri
    return vorschlaege


def _zugeordnet(key, fub, zuordnungen) -> str | None:
    """Die von Hand zugeordnete Adresse eines Messwerts, wenn sie gilt.

    Sie gilt nur für einen Messwert, der sich zuordnen lässt, und nur,
    solange die Adresse im eigenen Funktionsblock des Messwerts steht -
    nie außerhalb und nie in einem gesperrten Block.
    """
    uri = (zuordnungen or {}).get(key)
    if not isinstance(uri, str) or not zuordenbar(key) or gesperrt(fub):
        return None
    return uri if any(uri == adresse for _, adresse in _block_eintraege(fub)) else None


def _finde_schalter(fub):
    """Sucht im ganzen Funktionsblock nach einem Ein/Aus-Objekt.

    Gesucht wird über den Namen, weil der Pfad dorthin je nach Firmware
    abweicht.
    """
    if fub is None:
        return None

    def durchsuchen(knoten):
        for kind in _as_list(knoten.get("object")):
            if not isinstance(kind, dict):
                continue
            if kind.get("@name", "").strip().casefold() in _SCHALTER_NAMEN:
                if kind.get("@uri"):
                    return kind["@uri"]
            treffer = durchsuchen(kind)
            if treffer:
                return treffer
        return None

    return durchsuchen(fub)


def _finde_pumpe(fub, stichwort):
    """Sucht unter "Ausgänge" eine Pumpe und liefert ihre Anforderung. Auch mehrere Stichwörter gehen, siehe PUMPEN."""
    if isinstance(stichwort, tuple):
        return next((uri for wort in stichwort if (uri := _finde_pumpe(fub, wort))), None)
    if fub is None:
        return None
    ausgaenge = _find_path(fub, ["Ausgänge"])
    if ausgaenge is None:
        return None

    for kind in _as_list(ausgaenge.get("object")):
        if not isinstance(kind, dict):
            continue
        if stichwort not in (kind.get("@name") or "").casefold():
            continue
        anforderung = _find_path(kind, ["Anforderung"])
        if anforderung is not None and anforderung.get("@uri"):
            return anforderung["@uri"]
    return None


def _finde_nach_namen(fub, name):
    """Sucht im ganzen Funktionsblock das erste Objekt mit diesem Namen."""
    if fub is None:
        return None
    ziel = name.casefold()

    def durchsuchen(knoten):
        for kind in _as_list(knoten.get("object")):
            if not isinstance(kind, dict):
                continue
            if kind.get("@name", "").strip().casefold() == ziel and kind.get("@uri"):
                return kind["@uri"]
            treffer = durchsuchen(kind)
            if treffer:
                return treffer
        return None

    return durchsuchen(fub)


def _kennung(uri):
    """Die hinteren drei Zahlen einer URI, oder None bei anderer Form."""
    teile = (uri or "").strip("/").split("/")
    return "/".join(teile[2:]) if len(teile) == 5 else None


def _finde_nach_kennung(fub, kennung):
    """Sucht im Funktionsblock das Objekt mit dieser Kennung."""
    if fub is None:
        return None

    def durchsuchen(knoten):
        for kind in _as_list(knoten.get("object")):
            if not isinstance(kind, dict):
                continue
            if _kennung(kind.get("@uri")) == kennung:
                return kind["@uri"]
            treffer = durchsuchen(kind)
            if treffer:
                return treffer
        return None

    return durchsuchen(fub)


def _alte_puffer_fuehler(knoten):
    """Die Fühler des älteren Puffers direkt unter diesem Knoten, von oben nach unten."""
    if knoten is None:
        return {}
    nach_name = {
        _vergleichsname(child.get("@name")): child.get("@uri")
        for child in _as_list(knoten.get("object"))
        if isinstance(child, dict) and child.get("@uri")
    }
    vorhanden = [
        nach_name[name.casefold()]
        for name in ALTE_PUFFER_FUEHLER
        if name.casefold() in nach_name
    ]
    return {index: uri for index, uri in enumerate(vorhanden, start=1)}


def _discover_puffer_fuehler(fub):
    """Ermittelt die tatsächlich vorhandenen Pufferfühler (1 bis N).

    PufferFlex kann je nach Anlage zwischen 3 und PUFFER_FUEHLER_MAX Fühler
    haben - Fühler 1 ist immer oben, der zuletzt nummerierte immer unten.
    Da die Anzahl variiert, werden die "Eingänge" von PufferFlex nach allen
    Objekten durchsucht, deren Name mit "Fühler <Zahl>" beginnt.

    Der ältere Funktionsblock "Puffer" nennt seine Fühler anders, siehe
    ALTE_PUFFER_FUEHLER. Fehlt ihm der Zweig "Eingänge", stehen sie unter
    ALTE_PUFFER_FUNKTION. Ein PufferFlex ohne diesen Zweig zeigt nur oben
    und unten, siehe PUFFERFLEX_ANZEIGE.
    """
    if fub is None:
        return {}
    eingaenge = _find_path(fub, ["Eingänge"])
    if eingaenge is None:
        return _alte_puffer_fuehler(_find_path(fub, ALTE_PUFFER_FUNKTION)) or {
            nummer: uri
            for nummer, kennung in PUFFERFLEX_ANZEIGE.items()
            if not _finde_nach_kennung(fub, EINGAENGE) and (uri := _finde_nach_kennung(fub, kennung))
        }

    found = _nummerierte_fuehler(eingaenge)
    if found:
        return found
    return _alte_puffer_fuehler(eingaenge) or _alte_puffer_fuehler(
        _find_path(fub, ALTE_PUFFER_FUNKTION)
    )


def _nummerierte_fuehler(eingaenge):
    """Die Fühler eines PufferFlex unter "Eingänge": je Nummer der erste "Fühler <Zahl>"."""
    found = {}
    if eingaenge is None:
        return found
    for child in _as_list(eingaenge.get("object")):
        if not isinstance(child, dict):
            continue
        match = _FUEHLER_NAME_RE.match(child.get("@name", ""))
        if not match:
            continue
        index = int(match.group(1))
        if index < 1 or index > PUFFER_FUEHLER_MAX:
            continue
        uri = child.get("@uri")
        if uri and index not in found:
            found[index] = uri
    return found


def _merkmale_des_kessels(fubs, kessel) -> dict[str, list[str]]:
    """Woran sich die Bauart des Kessels zeigt, je Merkmal die Adressen im Menübaum.

    diagnose: der Funktionsblock Diagnose - gezeigt wird er nirgends, siehe
    weitere_werte. twin und brennwert: siehe NEBEN_DEM_KESSEL.
    wt_reinigung: die automatische Reinigung des Wärmetauschers, siehe
    WT_REINIGUNG. ausgaenge: ob der Kessel seine Ausgänge überhaupt zeigt.
    glutbett, design, angefordert und leistung: siehe GLUTBETT,
    DESIGNVARIANTE, ANGEFORDERTE_LEISTUNG und KESSELLEISTUNG. Ausgewertet
    wird das in
    ETADataUpdateCoordinator.kesselbauart.
    """
    kennungen = {
        "wt_reinigung": WT_REINIGUNG,
        "ausgaenge": (AUSGAENGE,),
        "glutbett": (GLUTBETT,),
        "design": (DESIGNVARIANTE,),
        "angefordert": (ANGEFORDERTE_LEISTUNG,),
        "leistung": (KESSELLEISTUNG,),
    }
    merkmale = {
        "diagnose": [fub.get("@uri", "") for fub in fubs if isinstance(fub, dict) and verborgen(fub)],
        **{
            merkmal: [
                uri
                for fub in fubs
                if isinstance(fub, dict) and (uri := fub.get("@uri", "")).rsplit("/", 1)[-1][:-1] == nummer
            ]
            for merkmal, nummer in NEBEN_DEM_KESSEL.items()
        },
        **{
            merkmal: [uri for kennung in gesucht if (uri := _finde_nach_kennung(kessel, kennung))]
            for merkmal, gesucht in kennungen.items()
        },
    }
    return {merkmal: adressen for merkmal, adressen in merkmale.items() if adressen}


async def async_discover_uris(
    client,
    fub_name_overrides=None,
    ueber_kennung=None,
    fub_namen=None,
    zeitprogramme=None,
    zuordnungen=None,
    von_hand=None,
    menue=None,
    fub_adressen=None,
    merkmale=None,
    ersatzwerte=None,
):
    """Ruft /user/menu ab und ermittelt die URIs anhand der Namenspfade.

    Gibt ein Tupel (discovered, puffer_fuehler_indices) zurück:
    - discovered: {schluessel: uri} aller gefundenen Messwerte, inklusive
      "puffer_fuehler_<n>" je gefundenem Fühler.
    - puffer_fuehler_indices: sortierte Nummern der gefundenen Fühler.

    Nicht gefundene Schlüssel fehlen im Ergebnis. Ist der Menübaum nicht
    lesbar, wird der ETAApiError durchgereicht. In ueber_kennung, falls
    übergeben, landen die Schlüssel, die erst über KENNUNGEN gefunden
    wurden - ein Hinweis, dass der Namenspfad an dieser Anlage nicht passt.
    In fub_namen, falls übergeben, landet je Rolle der Name des
    Funktionsblocks, wie er im Menübaum steht - etwa "Puffer" statt des
    vorbelegten "PufferFlex", wenn die Erkennung auf den älteren Block
    ausgewichen ist. In zeitprogramme, falls übergeben, landen die Lade-
    und Bereitschaftszeiten, siehe WEITERE_ZEITPROGRAMME.

    zuordnungen sind die Adressen, die der Nutzer fehlenden Messwerten von
    Hand zugeordnet hat, je Schlüssel. Eine gültige Zuordnung geht der
    Suche vor, siehe _zugeordnet; in von_hand, falls übergeben, landen die
    Schlüssel, bei denen sie gegriffen hat. Ist der Menübaum schon gelesen,
    kommt er als menue mit und wird nicht noch einmal geholt.
    fub_adressen sind die gespeicherten Adressen der Funktionsblöcke je
    Rolle; sie gehen den Namen vor, siehe _resolve_fubs_by_role. In
    merkmale, falls übergeben, landet, woran sich die Bauart des Kessels
    zeigt, siehe _merkmale_des_kessels. In ersatzwerte, falls übergeben,
    landen die Schlüssel aus OHNE_AUSGAENGE und OHNE_EINGAENGE.
    """
    discovered = {}

    parsed = menue if menue is not None else await client.async_get_menu()

    fubs = _as_list(parsed.get("eta", {}).get("menu", {}).get("fub"))
    fubs_by_role = _resolve_fubs_by_role(fubs, fub_name_overrides, fub_adressen)
    if merkmale is not None:
        merkmale.update(_merkmale_des_kessels(fubs, fubs_by_role.get("kessel")))
    if fub_namen is not None:
        fub_namen.update(
            {rolle: fub["@name"] for rolle, fub in fubs_by_role.items() if fub.get("@name")}
        )
    twin = fubs_by_role.get("twin") if "twin" in (fub_name_overrides or {}) else None

    for key, (role, path) in DISCOVERY_PATHS.items():
        fub = fubs_by_role.get(role)
        if twin is not None and key in TWIN_SCHLUESSEL:
            fub = twin
        if fub is None:
            continue
        uri = _zugeordnet(key, fub, zuordnungen)
        if uri:
            discovered[key] = uri
            if von_hand is not None:
                von_hand.add(key)
            continue
        found = _find_path(fub, path) if path else None
        uri = found.get("@uri") if found is not None else None
        for ausweichpfad in AUSWEICHPFADE.get(key, []):
            if uri:
                break
            found = _find_path(fub, ausweichpfad)
            uri = found.get("@uri") if found is not None else None
        if not uri and key in NAMENSSUCHE:
            uri = _finde_nach_namen(fub, NAMENSSUCHE[key])
        for kennungen in (KENNUNGEN, ANZEIGEWERTE):
            if uri or key not in kennungen:
                continue
            uri = _finde_nach_kennung(fub, kennungen[key])
            if uri and ueber_kennung is not None:
                ueber_kennung.add(key)
        for kennung in WEITERE_ANZEIGEWERTE.get(key, ()):
            if uri:
                break
            uri = _finde_nach_kennung(fub, kennung)
            if uri and ueber_kennung is not None:
                ueber_kennung.add(key)
        if uri:
            discovered[key] = uri

    for key, (role, stichwort) in PUMPEN.items():
        fub = fubs_by_role.get(role)
        uri = _zugeordnet(key, fub, zuordnungen) if fub is not None else None
        if uri and von_hand is not None:
            von_hand.add(key)
        uri = uri or _finde_pumpe(fub, stichwort)
        if uri:
            discovered[key] = uri

    for zweig, ersatz in ((AUSGAENGE, OHNE_AUSGAENGE), (EINGAENGE, OHNE_EINGAENGE)):
        for key, kennung in ersatz.items():
            fub = fubs_by_role.get((DISCOVERY_PATHS.get(key) or PUMPEN[key])[0])
            if key in discovered or fub is None or _finde_nach_kennung(fub, zweig):
                continue
            uri = _finde_nach_kennung(fub, kennung)
            if uri:
                discovered[key] = uri
                if ueber_kennung is not None:
                    ueber_kennung.add(key)
                if ersatzwerte is not None:
                    ersatzwerte.add(key)

    for definition in THERMOSTATE.values():
        fub = fubs_by_role.get(definition["role"])
        if fub is None or _find_path(fub, RAUM_EXTERN) is None:
            continue
        for key, weg in thermostat_objekte(definition["praefix"]).items():
            if isinstance(weg, list):
                gefunden = _find_path(fub, weg)
                uri = gefunden.get("@uri") if gefunden is not None else None
            else:
                uri = _finde_nach_namen(fub, weg)
            if uri:
                discovered[key] = uri

    for definition in THERMOSTATE.values():
        fub = fubs_by_role.get(definition["role"])
        if fub is None:
            continue
        for key, namen in heizkurve_objekte(definition["praefix"]).items():
            uri = next((u for name in namen if (u := _finde_nach_namen(fub, name))), None)
            if uri:
                discovered[key] = uri

    for definition in THERMOSTATE.values():
        discovered.update(
            _zeitfenster(fubs_by_role.get(definition["role"]), definition["praefix"])
        )
    namen = zeitprogramme if zeitprogramme is not None else {}
    for rolle, komponente in WEITERE_ZEITPROGRAMME.items():
        discovered.update(_weitere_zeitprogramme(fubs_by_role.get(rolle), komponente, namen))

    for key, role in SWITCH_ROLES.items():
        fub = fubs_by_role.get(role)
        uri = _finde_schalter(fub)
        if uri:
            discovered[key] = uri

    am_pelletteil = _finde_nach_namen(twin, ENTASCHEN_TASTE)
    am_kessel = _finde_nach_namen(fubs_by_role.get("kessel"), ENTASCHEN_TASTE)
    if am_pelletteil or am_kessel:
        discovered["kessel_entaschen"] = am_pelletteil or am_kessel
    if am_pelletteil and am_kessel:
        discovered[STUECKHOLZ_ENTASCHEN] = am_kessel

    if twin is not None:
        for key, kennung in TWIN_PLAN.items():
            uri = _finde_nach_kennung(twin, kennung)
            if uri:
                discovered[key] = uri

    if "kessel_austragung" in discovered:
        for key, kennung in HACKGUT_VOLUMEN.items():
            uri = _finde_nach_kennung(fubs_by_role.get("kessel"), kennung)
            if uri:
                discovered[key] = uri

    korrektur = _finde_nach_namen(fubs_by_role.get("kessel"), VERBRAUCHSKORREKTUR)
    if korrektur and "kessel_austragung" not in discovered:
        discovered["kessel_verbrauchskorrektur"] = korrektur

    for key, role in BETRIEBSART_ROLES.items():
        fub = fubs_by_role.get(role)
        if fub is None:
            continue
        for modus, name in BETRIEBSART_TASTEN.items():
            uri = _finde_nach_namen(fub, name)
            if uri:
                discovered[f"{key}_{modus}"] = uri
        for modus, kennung in BETRIEBSART_BIS.items():
            uri = _finde_nach_kennung(fub, kennung)
            if uri:
                discovered[f"{key}_{modus}"] = uri

    puffer_fuehler_indices = []
    alle_fuehler = set()
    for komponente in PUFFER_SPEICHER:
        puffer = fubs_by_role.get(COMPONENTS[komponente]["roles"][0])
        fuehler = _discover_puffer_fuehler(puffer)
        for index, uri in fuehler.items():
            discovered[f"{komponente}_fuehler_{index}"] = uri
            alle_fuehler.add(f"{komponente}_fuehler_{index}")
        if komponente == "puffer":
            puffer_fuehler_indices = sorted(fuehler)
        volumen = _finde_nach_namen(puffer, PUFFER_VOLUMEN[0]) or _finde_nach_kennung(
            puffer, PUFFER_VOLUMEN[1]
        )
        if volumen:
            discovered[f"{komponente}_volumen"] = volumen

    gesucht = set(DISCOVERY_PATHS) | set(PUMPEN) | {f"{k}_volumen" for k in PUFFER_SPEICHER}
    messwerte = (gesucht & set(discovered)) | alle_fuehler
    zeitprogramm = {key for key in discovered if "_zeitfenster_" in key or "_absenkwert_" in key}
    zeitfenster = {key for key in zeitprogramm if "_zeitfenster_" in key}
    _LOGGER.info(
        "ETA Webservices: %d von %d Messwerten im Menübaum gefunden "
        "(%d Pufferfühler), dazu %d Schalt- und Betriebsart-Objekte und %d Zeitfenster",
        len(messwerte),
        len(gesucht) + len(alle_fuehler),
        len(alle_fuehler),
        len(discovered) - len(messwerte) - len(zeitprogramm),
        len(zeitfenster),
    )
    missing = sorted(gesucht - set(discovered))
    if missing:
        _LOGGER.debug(
            "ETA Webservices: Für folgende Messwerte wurde keine passende URI "
            "im Menübaum gefunden (evtl. an dieser Anlage nicht vorhanden, oder "
            "der FUB wurde umbenannt): %s",
            ", ".join(missing),
        )

    return discovered, puffer_fuehler_indices
