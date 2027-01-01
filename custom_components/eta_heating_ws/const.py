"""Feste Tabellen der Integration.

Hier steht, welche Komponenten es gibt und welche Entitäten je Komponente
entstehen - Name, Einheit, Geräteklasse und Übersetzungsschlüssel. Was
sich von Anlage zu Anlage unterscheidet, steht bewusst nicht hier: Die
zugehörigen ETA-Objekt-URIs ermittelt uri_discovery zur Laufzeit aus dem
Menübaum.
"""

import json
from pathlib import Path

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import Platform

DOMAIN = "eta_heating_ws"
DEFAULT_PORT = 8080

VERSION = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))[
    "version"
]
"""Die Version der Integration, aus manifest.json.

Die Karten hängen sie an ihre Adresse, damit der Browser nach einem
Update die neue Fassung lädt.
"""

URL_OBERFLAECHE = f"/{DOMAIN}/oberflaeche"
"""Unter dieser Adresse liefert Home Assistant die eigenen Dashboard-Karten aus.

Die Dateien liegen im Ordner oberflaeche/ der Integration. Home Assistant
lädt sie in jedem Dashboard von selbst, niemand muss sie als Ressource
eintragen.
"""

KARTE_ZEITPROGRAMM = "eta-zeitprogramm-karte.js"
"""Die Karte "ETA Zeitprogramm", siehe zeitprogramm.py."""

KARTE_RAEUME = "eta-raeume-karte.js"
"""Die Karte "ETA Räume", siehe raeume.py."""

KARTE_UEBERSICHT = "eta-uebersicht-karte.js"
"""Die Karte "ETA Übersicht", siehe uebersicht.py."""

ALTE_DOMAIN = "eta_webservices"
"""So hieß die Integration intern bis Version 0.25.

Denselben Namen benutzt seit 2022 eine andere ETA-Integration (nigl,
Tidone, heute meinETA). Beide landeten im selben Ordner und überschrieben
sich gegenseitig, deshalb seit 0.26 eta_heating_ws. Was alte
Einrichtungen übernimmt, steht in uebernahme.py.
"""

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.DATETIME,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONF_SCHEMA = "schema"
CONF_COMPONENTS = "components"
CONF_PELLET_KWH_PER_KG = "pellet_kwh_per_kg"
CONF_ENABLE_SWITCHES = "enable_switches"
"""Die Freigabe zum Schalten aus der Zeit bis 0.32.

Seit 0.33 bedient die Integration alles, was die Anlage als beschreibbar
meldet. Gelesen wird der Schlüssel nur noch beim Umstellen einer
Einrichtung von damals, siehe ohne_eigenes_schreiben.
"""
CONF_ENABLE_ERRORS = "enable_errors"

DEFAULT_ENABLE_ERRORS = True
CONF_FUB_NAMES = "fub_names"
CONF_FUB_ADRESSEN = "fub_adressen"
"""Je Rolle die Adresse ihres Funktionsblocks, etwa "/120/10101". Fehlt bei Einrichtungen bis 0.32."""
CONF_ZUORDNUNGEN = "zuordnungen"
"""Je Messwert die Adresse, die der Nutzer ihm von Hand zugeordnet hat, siehe zuordnung.py."""
CONF_FEHLENDE_AUSBLENDEN = "fehlende_ausblenden"
"""Ob Messwerte, die die Anlage nicht führt, keinen Sensor bekommen.

Ohne den Haken entsteht für jeden festen Messwert einer gewählten
Komponente eine Entität, notfalls als Platzhalter mit "-". So war es
immer, und Dashboards aus der Zeit davor verlassen sich darauf: Fehlt
dort eine Entität, zeigt Home Assistant eine Warnung. Deshalb gilt für
bestehende Einrichtungen weiter DEFAULT_FEHLENDE_AUSBLENDEN, bis der
Nutzer den Haken setzt. Eine neue Einrichtung schlägt den Haken vor,
siehe config_flow.py.
"""
DEFAULT_FEHLENDE_AUSBLENDEN = False
CONF_VERBINDUNGEN = "verbindungen"
"""Je Teil der Anlage, woher es seine Wärme bekommt - siehe verbindungen.py."""
CONF_SCAN_INTERVAL = "scan_interval"
CONF_SCHNELL_INTERVALL = "schnell_intervall"
"""Alle wie viele Sekunden die schnelle Gruppe gelesen wird, 0 = gar nicht.

Die Vorgabe sind 3 Sekunden. An einer Anlage lief über längere Zeit sogar
die volle Abfrage im Sekundentakt, ohne dass die Platinen laut Display
stark ausgelastet waren.

Die schnelle Gruppe sind die wenigen Werte, die ein Dashboard ohne Verzug
zeigen soll - siehe ETADataUpdateCoordinator.schnelle_uris.
"""

DEFAULT_PELLET_KWH_PER_KG = 4.8
"""Heizwert von Holzpellets in kWh/kg.

ENplus A1 liegt je nach Restfeuchte zwischen etwa 4,6 und 5,0; 4,8 ist der
übliche Richtwert. In den Optionen an die eigene Lieferung anpassbar.
"""
HACKGUT_KWH_PER_KG = 3.5
"""Heizwert von Hackgut in kWh/kg bei etwa 25 bis 30 % Wassergehalt.

Damit rechnet nur der Ausgleich der Puffer in der Prognose, wo eine grobe
Zahl genügt. Der eingestellte Heizwert gilt den Pellets.
"""

HACKGUT_FOERDERT = ("Vor", "Vorwärts", "Ein")
"""Woran sich zeigt, dass Austragung oder Stoker eines Hackgutkessels gerade fördern.

Eine echte Anlage nennt für ihre Austragschnecke Halt, Vor und Zurück, für
ihren Stoker Aus, Vorwärts und Rückwärts, für andere Ausgänge Aus und Ein.
"""
HACKGUT_NACHLAUF = 300
"""So viele Sekunden nach dem letzten Fördern gilt das Hackgutlager noch als in Betrieb.

Nur, wo die Heizung nicht in Prozent nennt, wie viel gefördert werden
soll. Austragung und Stoker laufen beim Heizen immer nur kurz. Ohne
Nachlauf stünde in der Karte fast immer "Ruht".
"""

CONF_HACKGUT_ECHTZEIT = "hackgut_echtzeit"
"""Ob die Austragung alle ECHTZEIT_TAKT Sekunden gelesen wird, ab Werk aus.

Dann zeigt die Karte jeden einzelnen Lauf der Austragung. Den Haken gibt
es nur am Hackgutkessel, unter Konfigurieren > Abfrage. Siehe
ETADataUpdateCoordinator.async_austragung_lesen.
"""
ECHTZEIT_TAKT = 1
"""So viele Sekunden liegen bei der Austragung in Echtzeit zwischen zwei Abfragen."""
ECHTZEIT_PAUSE = 10
"""So viele Takte ruht sie, nachdem die Heizung nicht geantwortet hat."""

CONF_HACKGUT_KORREKTUR = "hackgut_korrektur"
"""Womit der Verbrauch eines Hackgutkessels malgenommen wird, 1 heißt: wie die Heizung ihn zählt.

Die Heizung wiegt das Hackgut nicht. Wer weiß, wie viel er wirklich
verbrannt hat, gleicht den Verbrauch damit an, siehe
ETADataUpdateCoordinator.verbrauch_faktor. Gestellt wird er über das
Zahlenfeld HACKGUT_KORREKTUR_ZAHL, nicht in den Formularen der Einrichtung.
"""
DEFAULT_HACKGUT_KORREKTUR = 1.0
MIN_HACKGUT_KORREKTUR = 0.2
MAX_HACKGUT_KORREKTUR = 5.0

CONF_HACKGUT_EINHEIT = "hackgut_einheit"
"""Ob der Verbrauch eines Hackgutkessels in Kilogramm oder in Kubikmetern gezählt wird, eine aus HACKGUT_EINHEITEN.

Hackgut wird nach Schüttraummetern geliefert und abgerechnet. Die
Kilogramm der Heizung hängen an der eingestellten Dichte, und die ist
geschätzt. Die Kubikmeter rechnet die Integration aus der Laufzeit der
Austragschnecke, siehe ETADataUpdateCoordinator.hackgut_volumen. Gewählt
wird am Gerät Kessel über HACKGUT_EINHEIT_AUSWAHL, nicht in den
Formularen der Einrichtung. Die Wahl gilt für den Verbrauch je Zeitraum
und die Heizsaison. Alles zur Aschebox und die Prognose bleiben in
Kilogramm, so führt sie die Heizung.
"""
HACKGUT_KG = "kg"
HACKGUT_M3 = "m3"
HACKGUT_EINHEITEN = (HACKGUT_KG, HACKGUT_M3)
CONF_HACKGUT_KORREKTUR_M3 = "hackgut_korrektur_m3"
"""Der Korrekturfaktor für die Kubikmeter, siehe CONF_HACKGUT_KORREKTUR.

Jede Einheit hat ihren eigenen: In Kilogramm gleicht er die geschätzte
Dichte aus, in Kubikmetern, wie voll die Schnecke läuft. Das Zahlenfeld
stellt den der gewählten Einheit.
"""

MIN_PELLET_KWH_PER_KG = 3.0
MAX_PELLET_KWH_PER_KG = 6.0

CONF_PELLET_PREIS = "pellet_preis"
"""Pelletpreis in Euro je Tonne. 0 heißt: keine Kosten berechnen.

Gestellt wird er über das Zahlenfeld PELLET_PREIS_ZAHL oder mit einer
Lieferung, nicht in den Formularen der Einrichtung.
"""
DEFAULT_PELLET_PREIS = 0.0
MAX_PELLET_PREIS = 2000.0

CONF_LAGER_MAXIMUM = "lager_fassungsvermoegen"
"""Fassungsvermögen des Pelletlagers in kg, das nur Home Assistant kennt. 0 heißt: keines.

Hier merkt sich das Zahlenfeld "Lager Fassungsvermögen" seinen Wert, wenn
es ihn nicht an die Anlage schreiben kann: weil sie "Maximaler Vorrat"
nicht führt oder nicht beschreibbar meldet. Ältere Regelungen führen ihn nicht im Menübaum - ohne diesen
Wert bliebe der Füllstand des Lagers dort leer. Der Wert steht in den
Optionen der Einrichtung, in keinem Formular.
"""
MAX_LAGER_MAXIMUM = 100000

CONF_EIGENE_WERTE = "eigene_werte"
"""Je Teil der Anlage die Entitäten, die die Karte "ETA Übersicht" dort zusätzlich zeigt.

Der Nutzer wählt sie über das Zahnrad an der Karte, siehe
uebersicht.eigene_werte. Sie stehen in den Optionen der Einrichtung und
gelten damit für jede Karte dieser Anlage - nicht im Dashboard, wo man
sie nur über "Dashboard bearbeiten" fände.
"""
EIGENE_WERTE_HOECHSTENS = 3
"""So viele eigene Werte zeigt die Karte je Teil."""
CONF_EIGENE_ANTIPPEN = "eigene_antippen"
"""Je Teil die eigenen Werte, die die Karte "ETA Übersicht" erst beim Antippen zeigt.

Eine Teilmenge von CONF_EIGENE_WERTE. Was hier steht, hält die Karte
zurück, bis jemand das Teil antippt - so bleibt eine Kachel schlank und
der Wert trotzdem einen Tipp entfernt. Alle übrigen eigenen Werte stehen
immer da. Gewählt wird je Wert im Fenster hinter dem Zahnrad, siehe
uebersicht.eigene_antippen.
"""

CONF_EIGENE_KURVE = "eigene_kurve"
"""Je Teil die eigenen Werte, die die Karte "ETA Übersicht" als Kurve zeigt.

Eine Teilmenge von CONF_EIGENE_WERTE, getrennt von CONF_EIGENE_ANTIPPEN.
Wie dort erscheint der Wert erst beim Antippen des Teils, dann aber mit
seinem Verlauf der letzten 24 Stunden als Linie. So bleibt die Kachel
ruhig, und wer will, sieht auf einen Tipp, wie sich der Wert entwickelt.
Gewählt wird je Wert im Fenster hinter dem Zahnrad, siehe
uebersicht.eigene_kurve.
"""

CONF_BEIM_TIPPEN = "beim_tippen"
"""Je Teil die Entität, die ein Tipp auf sein Bild in der Karte "ETA Übersicht" öffnet.

Zum Beispiel die Kamera im Lager. Ein Teil ohne Eintrag öffnet wie sonst
seinen Messwert. Gewählt wird sie im Fenster hinter dem Zahnrad, siehe
uebersicht.beim_tippen.
"""

CONF_WEITERE_WERTE = "weitere_werte"
"""Die frei aus dem Menübaum gewählten Werte, siehe weitere_werte.py.

Je Wert ein Eintrag mit "uri", "fub" und "pfad" - Funktionsblock und Weg
im Menübaum, wie beim Auswählen gelesen -, dazu "zahl" und bei Zahlen
"einheit" und "stellen". "schnell" trägt ein Wert, der zusätzlich mit der
schnellen Abfrage gelesen wird. Sie stehen in den Optionen der Einrichtung.
"""

CONF_WEITERE_SCHNELL = "weitere_schnell"
"""Das Feld im Dialog, in dem die schnell gelesenen weiteren Werte gewählt werden.

Gespeichert wird es nicht eigens: Die Wahl steht als "schnell" an den
Einträgen von CONF_WEITERE_WERTE.
"""

CONF_WEITERE_JE_ABFRAGE = "weitere_je_abfrage"
"""Wie viele der weiteren Werte eine Abfrage liest, siehe weitere_werte.je_abfrage."""

CONF_WEITERE_INTERVALL = "weitere_intervall"
"""Abstand der Abfragen der weiteren Werte in Sekunden, siehe weitere_werte.intervall."""

CONF_SEITENLEISTE = "seitenleiste"
"""Wer den Eintrag "ETA" in der Seitenleiste von Home Assistant sieht, siehe seitenleiste.py.

Ab Werk nur Administratoren: Auf der Seite lässt sich die Heizung bedienen.
Ein Update soll sie niemandem hinstellen, der bisher nichts davon sah.
"""
SEITENLEISTE_ALLE = "alle"
SEITENLEISTE_ADMIN = "administratoren"
SEITENLEISTE_AUS = "aus"
SEITENLEISTE_WAHL = (SEITENLEISTE_ALLE, SEITENLEISTE_ADMIN, SEITENLEISTE_AUS)
DEFAULT_SEITENLEISTE = SEITENLEISTE_ADMIN

CONF_LIEFERUNGEN = "lieferungen"
"""Die eingetragenen Pelletlieferungen, die neueste zuletzt.

Je Lieferung ein Eintrag mit "datum" (JJJJ-MM-TT), "menge" in kg und
"preis" in Euro je Tonne - der Preis fehlt, wenn keiner angegeben wurde.
Sie stehen in der Reihenfolge, in der sie eingetragen wurden: Zurücknehmen
lässt sich immer die zuletzt eingetragene. "nachtrag" trägt eine frühere
Lieferung, die nur für die Übersicht eingetragen wurde.
Sie stehen in den Optionen der Einrichtung, in keinem Formular, siehe
ETADataUpdateCoordinator.async_lieferung_eintragen.
"""
MAX_LIEFERUNGEN = 20
"""So viele Lieferungen bleiben gemerkt - die mit dem ältesten Datum fallen weg."""
PELLET_PREIS_ZAHL = "pellet_preis"
"""Schlüssel des Zahlenfelds "Pelletpreis". Es stellt CONF_PELLET_PREIS."""
HACKGUT_KORREKTUR_ZAHL = "hackgut_korrektur"
"""Schlüssel des Zahlenfelds "Hackgut Korrekturfaktor". Es stellt CONF_HACKGUT_KORREKTUR oder CONF_HACKGUT_KORREKTUR_M3."""
HACKGUT_EINHEIT_AUSWAHL = "hackgut_einheit"
"""Schlüssel der Auswahl "Hackgutverbrauch in". Sie stellt CONF_HACKGUT_EINHEIT."""
HACKGUT_GESAMT = "hackgut_gesamtverbrauch"
"""Schlüssel des Sensors "Hackgut Gesamtverbrauch" in Kubikmetern, siehe ETADataUpdateCoordinator.hackgut_volumen."""
HACKGUT_ZEITRAUM = "hackgut_volumen"
"""Womit die Schlüssel des Verbrauchs in Kubikmetern beginnen: hackgut_volumen_heute, hackgut_volumen_saison.

Eigene Entitäten neben denen in Kilogramm, es gibt je nach Wahl nur die
einen oder die anderen. Dieselbe Entität mit wechselnder Einheit nähme
Home Assistant für die Langzeitstatistik nicht an.
"""
VERBRAUCHSKORREKTUR_ZAHL = "kessel_verbrauchskorrektur_stellen"
"""Schlüssel des Zahlenfelds "Verbrauchskorrektur" in ZAHLEN."""
LAGER_VORRAT_ZAHL = "lager_vorrat_stellen"
"""Schlüssel des Zahlenfelds "Lager Vorrat" in ZAHLEN."""

CONF_KESSEL_SPERRE = "kessel_sperre"
"""Legt den Schalter "Kessel sperren" an.

Der Schalter lässt den Kessel pausieren, solange ein Gerät heizt, das die
Regelung nicht kennt - etwa ein Kaminofen. Er schaltet den Kessel über
dessen Ein/Aus-Taste aus und später wieder ein. An der Heizung ist dafür
nichts einzurichten, und im Notfall lässt sich der Kessel jederzeit am
Display wieder einschalten.

Damit er nie einen Kessel einschaltet, den jemand von Hand ausgeschaltet
hat, merkt er sich, was er selbst getan hat, siehe CONF_KESSEL_GESPERRT.
"""
DEFAULT_KESSEL_SPERRE = False


def kessel_sperre_gewaehlt(einstellungen) -> bool:
    """Ob der Schalter "Kessel sperren" angelegt werden soll."""
    return einstellungen.get(CONF_KESSEL_SPERRE, DEFAULT_KESSEL_SPERRE) is True


CONF_KESSEL_SPERRE_BRENNER = "kessel_sperre_brenner"
"""Welchen Brenner eines SH TWIN die Kesselsperre ausschaltet, einer aus SPERRE_BRENNER.

Gefragt wird nur dort. Es gilt für den Schalter "Kessel sperren" und für
den Fremderzeuger.
"""
SPERRE_BEIDE = "beide"
SPERRE_BRENNER = {
    SPERRE_BEIDE: ("kessel_schalter", "twin_schalter"),
    "stueckholz": ("kessel_schalter",),
    "pellets": ("twin_schalter",),
}
"""Je Auswahl die Ein/Aus-Tasten, die gesperrt werden."""


def gesperrte_tasten(einstellungen, komponenten) -> tuple[str, ...]:
    """Die Ein/Aus-Tasten, um die es der Kesselsperre geht - am SH TWIN nach Wahl, sonst die des Kessels."""
    if "twin" not in komponenten:
        return SPERRE_BRENNER["stueckholz"]
    gewaehlt = einstellungen.get(CONF_KESSEL_SPERRE_BRENNER)
    return SPERRE_BRENNER.get(gewaehlt, SPERRE_BRENNER[SPERRE_BEIDE])


CONF_FREMDERZEUGER_NAME = "fremderzeuger_name"
"""Wie der Fremderzeuger in der Karte heißt, siehe COMPONENTS["fremderzeuger"]."""
DEFAULT_FREMDERZEUGER_NAME = "Ofen"
CONF_FREMDERZEUGER_ENTITAET = "fremderzeuger_entitaet"
"""Die Entität, die an ist, solange der Fremderzeuger heizt - freiwillig.

Sie oder der Temperaturfühler (CONF_FREMDERZEUGER_FUEHLER) muss angegeben
sein, siehe fremderzeuger.py.
"""
FREMDERZEUGER_SCHALTER = "fremderzeuger_schalter"
"""Schlüssel des eigenen Ein/Aus-Schalters des Fremderzeugers.

Es gibt ihn nur, wenn keine Entität gewählt ist, sondern allein ein
Temperaturfühler: Aus heißt dann, der Fremderzeuger wird nicht beachtet -
gleich, was der Fühler meldet. Mit gewählter Entität übernimmt sie diese
Rolle, und die Karte zeigt nur ihren Zustand.
"""
FREMDERZEUGER_HEIZT = "fremderzeuger_heizt"
"""Schlüssel des Binärsensors "Fremderzeuger heizt" - so bewertet es die Integration."""
CONF_FREMDERZEUGER_FUEHLER = "fremderzeuger_fuehler"
"""Ein Temperaturfühler am Fremderzeuger - freiwillig.

Mit ihm gilt der Fremderzeuger erst als heizend, wenn der Fühler die
Sperrtemperatur erreicht hat (CONF_FREMDERZEUGER_SCHWELLE) - allein oder
zusammen mit der Entität. Die Temperatur ersetzt dann die Wartezeit
"Sperren nach".
"""
CONF_FREMDERZEUGER_SCHWELLE = "fremderzeuger_schwelle"
"""Die Sperrtemperatur in °C, siehe CONF_FREMDERZEUGER_FUEHLER.

Sie steht in den Optionen der Einrichtung, in keinem Formular: Gestellt
wird sie mit dem Zahlenfeld "Fremderzeuger Sperrtemperatur" oder aus der
Karte. FREMDERZEUGER_SCHWELLE_ZAHL ist der Schlüssel dieses Zahlenfelds.
"""
FREMDERZEUGER_SCHWELLE_ZAHL = "fremderzeuger_schwelle"
DEFAULT_FREMDERZEUGER_SCHWELLE = 60.0
MAX_FREMDERZEUGER_SCHWELLE = 500
"""Der Fühler kann auch am Rauchrohr sitzen - deshalb reicht der Bereich weit."""
FREMDERZEUGER_HYSTERESE = 5.0
"""Um so viel Grad muss der Fühler unter die Sperrtemperatur fallen, bevor freigegeben wird."""
CONF_FREMDERZEUGER_SPERRT = "fremderzeuger_sperrt"
"""Welche Kessel gesperrt werden, solange der Fremderzeuger heizt - eine Liste aus SPERRBARE_KESSEL.

Leer zeigt die Karte den Fremderzeuger nur an. Gesperrt wird wie mit dem
Schalter "Kessel sperren", den es dann auch ohne sein Häkchen gibt, siehe
CONF_KESSEL_SPERRE.
"""
SPERRBARE_KESSEL = ["kessel"]
"""Die Kessel, die ein Fremderzeuger sperren kann. Bisher kennt die Integration einen."""
CONF_FREMDERZEUGER_SPERREN_NACH = "fremderzeuger_sperren_nach"
"""So viele Minuten muss der Fremderzeuger heizen, bevor gesperrt wird - ohne Temperaturfühler."""
DEFAULT_FREMDERZEUGER_SPERREN_NACH = 1
CONF_FREMDERZEUGER_FREIGEBEN_NACH = "fremderzeuger_freigeben_nach"
"""So viele Minuten muss der Fremderzeuger aus sein, bevor der Kessel wieder frei ist."""
DEFAULT_FREMDERZEUGER_FREIGEBEN_NACH = 5
MAX_FREMDERZEUGER_WARTEZEIT = 240
FREMDERZEUGER_FELDER = (
    CONF_FREMDERZEUGER_NAME,
    CONF_FREMDERZEUGER_ENTITAET,
    CONF_FREMDERZEUGER_FUEHLER,
    CONF_FREMDERZEUGER_SPERRT,
    CONF_FREMDERZEUGER_SPERREN_NACH,
    CONF_FREMDERZEUGER_FREIGEBEN_NACH,
)
"""Die Felder des Einrichtungsschritts "Fremderzeuger"."""


def fremderzeuger_eingerichtet(einstellungen, komponenten) -> bool:
    """Ob es einen Fremderzeuger gibt: gewählt und mit Entität oder Temperaturfühler."""
    return "fremderzeuger" in komponenten and bool(
        einstellungen.get(CONF_FREMDERZEUGER_ENTITAET)
        or einstellungen.get(CONF_FREMDERZEUGER_FUEHLER)
    )


def fremderzeuger_sperrt(einstellungen, komponenten) -> list[str]:
    """Die Kessel, die der Fremderzeuger dieser Einrichtung sperrt - leer ohne ihn."""
    if not fremderzeuger_eingerichtet(einstellungen, komponenten):
        return []
    gewaehlt = einstellungen.get(CONF_FREMDERZEUGER_SPERRT) or []
    return [kessel for kessel in SPERRBARE_KESSEL if kessel in gewaehlt and kessel in komponenten]


CONF_KESSEL_GESPERRT = "kessel_gesperrt"
"""Was sich der Schalter "Kessel sperren" gemerkt hat.

Fehlt der Eintrag, ist der Kessel nicht von Home Assistant gesperrt.
KESSEL_GESPERRT_AUSGESCHALTET: Home Assistant hat ihn ausgeschaltet und
schaltet ihn beim Freigeben wieder ein. KESSEL_GESPERRT_WAR_AUS: Er war
beim Sperren schon aus und bleibt es beim Freigeben.
KESSEL_GESPERRT_WARTET: Im Stückholzkessel brennt noch Holz. So lange
lässt er sich nicht ausschalten, danach holt die Sperre es nach.

Der Eintrag steht in den Optionen der Einrichtung, in keinem Formular,
und übersteht so einen Neustart von Home Assistant.
"""
KESSEL_GESPERRT_AUSGESCHALTET = "ausgeschaltet"
KESSEL_GESPERRT_WAR_AUS = "war_aus"
KESSEL_GESPERRT_WARTET = "wartet"
CONF_TWIN_GESPERRT = "twin_gesperrt"
"""Dasselbe für den Pelletbrenner eines SH TWIN."""
KESSEL_TASTE = "kessel_schalter"
"""Der Schlüssel der Ein/Aus-Taste des Kessels in SWITCHES."""
TWIN_TASTE = "twin_schalter"
"""Der Schlüssel der Ein/Aus-Taste des Pelletbrenners an einem SH TWIN in SWITCHES."""
SPERRE_GEMERKT = {KESSEL_TASTE: CONF_KESSEL_GESPERRT, TWIN_TASTE: CONF_TWIN_GESPERRT}
"""Je Ein/Aus-Taste der Eintrag, in dem sich die Kesselsperre ihren Stand merkt."""

CONF_PROGNOSE = "prognose"
"""Selbstlernende Pelletprognose und Reichweite des Lagers anlegen."""
DEFAULT_PROGNOSE = True

CONF_ZEITRAEUME = "verbrauch_zeitraeume"
"""Pelletverbrauch (und -kosten) für heute, diese Woche und dieses Jahr anlegen."""
DEFAULT_ZEITRAEUME = True

MAX_PUFFER_VOLUMEN = 100000


def puffer_volumen_zahl(komponente):
    """Der Schlüssel des Zahlenfelds "Puffervolumen" eines Puffers, siehe ZAHLEN."""
    return f"{komponente}_volumen_stellen"


def puffer_volumen_schluessel(komponente):
    """Unter welchem Schlüssel das eingetragene Volumen eines Puffers steht, in Litern.

    Eingetragen wird es bei der Einrichtung - dort fragt sie nur beim
    älteren Funktionsblock "Puffer", der kein Gesamtvolumen führt - oder
    im Zahlenfeld "Puffervolumen", siehe ZAHLEN. Der erste Puffer heißt
    "puffer_volumen" wie schon in Version 0.23, ein dort eingetragener
    Wert gilt also weiter. 0 heißt: nichts eingetragen.
    """
    return f"{komponente}_volumen"


CONF_WETTER = "wetter"
"""Wetter-Entität, deren Vorhersage die Verbrauchsprognose nutzt.

Fehlt der Eintrag, sucht sich die Integration selbst eine; leer heißt:
keine Vorhersage, nur das langjährige Mittel.
"""

DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 1
"""Bis Version 0.27 waren es 10 Sekunden.

Welche Abfragerate eine Anlage verträgt, ist an keiner gemessen. Wer weit
heruntergeht, beobachtet die Auslastung am Display der Anlage und ob Werte
zeitweise ausbleiben.
"""
MAX_SCAN_INTERVAL = 600

DEFAULT_SCHNELL_INTERVALL = 3
MAX_SCHNELL_INTERVALL = MAX_SCAN_INTERVAL
"""Dieselbe Obergrenze wie beim Abfrageintervall, damit beide Felder gleich aussehen.

Home Assistant zeigt ein Zahlenfeld mit einer Spanne unter 256 als
Schieberegler. Wirksam ist die schnelle Abfrage ohnehin nur unterhalb des
Abfrageintervalls.
"""

REQUEST_TIMEOUT = 8
MENU_TIMEOUT = 20
MAX_PARALLEL_REQUESTS = 5

PUFFER_ANZAHL = 8
"""So viele Pufferspeicher lassen sich einrichten, PufferFlex und ältere Puffer zusammen."""

WARMWASSER_ANZAHL = 8
"""So viele Frischwassermodule und Warmwasserspeicher lassen sich einrichten, zusammen."""

FERNLEITUNG_ANZAHL = 8
"""So viele Fernleitungen lassen sich einrichten."""

PUFFER_SPEICHER = {
    "puffer": "",
    **{f"puffer{nummer}": f" {nummer}" for nummer in range(2, PUFFER_ANZAHL + 1)},
}
"""Die Pufferspeicher-Komponenten und der Zusatz in ihren Namen.

Der Komponentenname ist zugleich das Präfix ihrer Schlüssel: Der erste
Puffer behält die von früher (puffer_fuehler_1, puffer_ladezustand), die
weiteren heißen puffer2_… bis puffer8_…. Die Entitäten heißen
"Puffer 2 Fühler 1" usw. Jeder Platz nimmt einen PufferFlex oder einen
älteren Puffer.

Je Puffer gibt es bewusst nur wenig: die Fühler, den Zustand, den
Ladezustand (PufferFlex meldet ihn, der ältere Funktionsblock "Puffer"
nur mit zusätzlichen Fühlern), das Puffervolumen als Zahlenfeld, siehe
ZAHLEN, und - bei dezentraler Ladung - die Ladepumpe.
"""

WARMWASSER_SPEICHER = {
    "fwm": "",
    **{f"fwm{nummer}": f" {nummer}" for nummer in range(2, WARMWASSER_ANZAHL + 1)},
}
"""Die Warmwasser-Komponenten und der Zusatz in ihren Namen.

Jeder Platz nimmt ein Frischwassermodul oder einen Warmwasserspeicher.
Der erste heißt aus der Zeit, als es nur das Frischwassermodul gab,
"fwm" (Schlüssel fwm_warmwasser), die weiteren fwm2 bis fwm8 mit
Entitäten wie "Warmwasser 2 Temperatur".
"""

FERNLEITUNGEN = {
    "fernleitung": "",
    **{f"fernleitung{nummer}": f" {nummer}" for nummer in range(2, FERNLEITUNG_ANZAHL + 1)},
}
"""Die Fernleitungen und der Zusatz in ihren Namen.

Die erste behält ihren Schlüssel aus der Zeit, als es nur eine gab
(fernleitung_pumpe), die weiteren heißen fernleitung2_… bis fernleitung8_….
"""

EXTERNE_ANZAHL = 8
"""So viele externe Anforderungen lassen sich einrichten."""

EXTERNE_ANFORDERUNGEN = {
    "externe_anforderung": "",
    **{f"externe_anforderung{nummer}": f" {nummer}" for nummer in range(2, EXTERNE_ANZAHL + 1)},
}
"""Die externen Anforderungen und der Zusatz in ihren Namen.

Dahinter steht ein fremdes Gerät, das bei der Heizung Wärme anfordert, über
einen Kontakt oder mit einer Temperatur. Welches es ist, weiß die Heizung
nicht; am Display hat der Block deshalb meist einen eigenen Namen.
"""

RAUM_ANZAHL = 16
"""So viele einzeln geregelte Räume kann eine Anlage haben."""

RAEUME = {f"raum{nummer}": nummer for nummer in range(1, RAUM_ANZAHL + 1)}
"""Die Räume einer Einzelraumregelung und ihre Nummer an der Anlage.

Jeder Raum ist ein eigener Funktionsblock mit eigenem Fühler, eigenem
Sollwert und eigenem Ventil, alle hängen an einem gemeinsamen Heizkreis.
Eine Komponente ist ein Raum nicht: Ausgewählt wird nichts, was die Anlage
an Räumen führt, zeigt die Integration. In der Karte "ETA Übersicht"
stehen sie nicht, dafür gibt es "ETA Räume", siehe raeume.py.
"""

RAUM_HEIZKREIS = "1048"
"""Womit die Nummer des gemeinsamen Heizkreises der Räume beginnt, siehe bloecke.NUMMERN."""

CONF_RAUM_SOLL_ABGELEHNT = "raum_soll_abgelehnt"
"""Gemerkt, sobald eine alte Regelung das Verstellen von "Raum Soll" abgelehnt hat.

Sie sagt nicht vorher, ob sich ein Wert verstellen lässt. Danach bietet die
Karte es dort nicht mehr an, siehe climate.ETARaumThermostat.
"""

UNBENUTZT = ("xxx", "Keine Klemme zugewiesen")
"""So zeigt die Heizung einen Menüpunkt, den sie zwar führt, aber nicht nutzt."""

WAHLWEISE = {
    "solar_kollektor_2": ("solar_ventil_1", "solar_ventil_2"),
    **{f"{komponente}_warmwasser": (f"{komponente}_warmwasser_zustand",) for komponente in PUFFER_SPEICHER},
}
"""Fühler, die nicht jede Anlage hat, und was ohne sie ebenfalls wegfällt.

Im Menü kann so ein Fühler trotzdem stehen. Ist keiner angeschlossen,
zeigt die Heizung Striche ohne Einheit, siehe
ETADataUpdateCoordinator._unbenutztes_entfernen.
"""

KESSELNUMMERN = {
    "1002": "pellets",
    "1026": "pellets",
    "1051": "pellets",
    "1089": "epe",
    "1030": "hackgut",
    "1034": "hackgut",
    "1056": "hackgut",
    "1039": "stueckholz",
}
"""Was für ein Kessel hinter der Nummer seines Funktionsblocks steht, ohne ihre letzte Ziffer.

So an den gemeldeten Anlagen, siehe bloecke.NUMMERN und
ETADataUpdateCoordinator.kesselart. Hinter "pellets" stehen PU und PC.
"""

GROSSE_PELLETKESSEL = ("1026", "1051")
"""Diese Blöcke gehören zum PE-K und zum großen PC, siehe bloecke.NUMMERN.

Beide leisten mehr als jeder PU. Gezeichnet wird deshalb der PC, auch wenn
die Heizung ihre Leistung nicht nennt.
"""

PC_AB_KW = 17
"""Ab dieser Leistung ist ein Pelletkessel ein PC: Den PU gibt es bis 15 kW, den PC ab 20 kW."""

PC_AB_KG = 35
"""Mit so viel im Tagesbehälter ist er ein PC: Der des PU fasst 30 kg, der des PC 60 kg."""

CONF_PC_ERKANNT = "pc_erkannt"
"""Gemerkt, sobald der Tagesbehälter einmal mehr als PC_AB_KG enthielt, denn er wird auch wieder leer.

Siehe ETADataUpdateCoordinator._tagesbehaelter_pruefen.
"""

HEIZKREIS_ANZAHL = 8
"""So viele Heizkreise führt die Integration."""

HEIZKREIS_NAMEN = {
    "hk1": ("heizkreis", "Heizkreis"),
    **{
        f"hk{nummer}": (f"heizkreis{nummer}", f"Heizkreis {nummer}")
        for nummer in range(2, HEIZKREIS_ANZAHL + 1)
    },
}
"""Je Heizkreis der Anfang seiner Schlüssel und sein Name.

Der erste heißt aus der Zeit, als es nur einen gab, ohne Nummer.
"""

HEIZKREISE = list(HEIZKREIS_NAMEN)
"""Die Heizkreis-Komponenten, in der Reihenfolge der Anlage."""


def _puffer_komponente(komponente, zusatz):
    """Ein Pufferspeicher als Komponente - die Rolle seines Funktionsblocks heißt pufferflex…."""
    return {
        "name": f"Pufferspeicher{zusatz}",
        "roles": [f"pufferflex{zusatz.strip()}"],
        "discovery_prefixes": [f"{komponente}_"],
    }


def _warmwasser_komponente(komponente, zusatz):
    """Ein Frischwassermodul oder Warmwasserspeicher als Komponente."""
    return {
        "name": f"Warmwasser{zusatz}" if zusatz else "FWM",
        "roles": [f"fwm{zusatz.strip()}"],
        "discovery_prefixes": [f"{komponente}_warmwasser"],
    }


COMPONENTS = {
    "kessel": {
        "name": "Kessel",
        "roles": ["kessel", "sys"],
        "discovery_prefixes": ["kessel_", "aussentemperatur"],
        "required": True,
    },
    **{k: _puffer_komponente(k, zusatz) for k, zusatz in PUFFER_SPEICHER.items()},
    **{k: _warmwasser_komponente(k, zusatz) for k, zusatz in WARMWASSER_SPEICHER.items()},
    **{
        heizkreis: {
            "name": f"Heizkreis {nummer}",
            "roles": ["hk" if nummer == 1 else heizkreis],
            "discovery_prefixes": [f"{praefix}_"],
        }
        for nummer, (heizkreis, (praefix, _name)) in enumerate(HEIZKREIS_NAMEN.items(), start=1)
    },
    "lager": {
        "name": "Pelletlager",
        "roles": ["lager"],
        "discovery_prefixes": ["lager_"],
    },
    "solar": {
        "name": "Solar",
        "roles": ["solar"],
        "discovery_prefixes": ["solar_"],
    },
    "pvm": {
        "name": "PV-Heizmodul",
        "roles": ["pvm"],
        "discovery_prefixes": ["pvm_"],
    },
    "partikelabscheider": {
        "name": "Partikelabscheider",
        "roles": ["partikelabscheider"],
        "discovery_prefixes": ["partikelabscheider"],
    },
    "brennwert": {
        "name": "Brennwert-Wärmetauscher",
        "roles": ["brennwert"],
        "discovery_prefixes": ["brennwert_"],
    },
    "brenner": {
        "name": "Brenner",
        "roles": ["brenner"],
        "discovery_prefixes": ["brenner_"],
    },
    "fremdwaerme": {
        "name": "Fremdwärme",
        "roles": ["fremdwaerme"],
        "discovery_prefixes": ["fremdwaerme_"],
    },
    "fremderzeuger": {
        "name": "Fremderzeuger",
        "roles": [],
        "discovery_prefixes": [],
    },
    **{
        komponente: {
            "name": f"Fernleitung{zusatz}",
            "roles": [komponente],
            "discovery_prefixes": [f"{komponente}_"],
        }
        for komponente, zusatz in FERNLEITUNGEN.items()
    },
    **{
        komponente: {
            "name": f"Externe Anforderung{zusatz}",
            "roles": [komponente],
            "discovery_prefixes": [f"{komponente}_"],
        }
        for komponente, zusatz in EXTERNE_ANFORDERUNGEN.items()
    },
    "twin": {
        "name": "TWIN",
        "roles": ["twin"],
        "discovery_prefixes": ["pellet_gesamtverbrauch"],
    },
}
"""Die wählbaren Bausteine einer Anlage.

Jede Komponente bringt Funktionsblock-Rollen und Messwerte mit.
Sensoren ordnen sich über ihr Feld "component" hier zu.

"twin" ist die Ausnahme ohne eigenes Teil in der Karte: Beim Stückholzkessel mit
angeflanschtem Pelletteil (SH TWIN) führt ein eigener Funktionsblock
"Twin" die Pelletwerte - Gesamtverbrauch, Tagesbehälter, Entaschung.
Sie erscheinen auf der Kessel-Kachel, als hätte die Anlage einen
Pelletkessel. Siehe TWIN_SCHLUESSEL in uri_discovery.py. Was der
Pelletbrenner für sich misst, beginnt mit "twin_"; die Karte zeichnet
ihn damit seitlich am Kessel. Sie steht
am Ende, weil sie nur wenige Anlagen betrifft und im Auswahlfeld sonst
ganz oben stünde.

"brenner" ist ein zweiter Wärmeerzeuger (Gastherme, Ölkessel,
Wärmepumpe), den die ETA-Regelung freigibt oder sperrt. Ob er wirklich
brennt, erfährt die Regelung nicht - deshalb zählt seine Anforderung,
kein Zustand. "fernleitung" ist die Leitung zu einem Nebengebäude; von
ihr kommt nur, ob die Fernpumpe läuft, weil ihre Temperaturen an den
meisten Anlagen nur errechnet sind. Beide nur lesend.

"externe_anforderung" ist ein fremdes Gerät, das bei der Heizung Wärme
anfordert, siehe EXTERNE_ANFORDERUNGEN. Schalten lässt sich nur ihre
Ein/Aus-Taste, siehe SWITCHES.

"fremdwaerme" ist eine Wärmequelle, die die ETA-Regelung nicht steuert,
etwa ein Kaminofen mit Wassertasche: Sie misst ihre Temperatur und lädt
mit der Ladepumpe in den Puffer, sobald sie warm genug ist. Ihr
Funktionsblock heißt ab Werk "F.Wärme"; an einer Anlage hat ihn der
Betreiber "Ofen" genannt. Nur lesend.

"fremderzeuger" ist eine Wärmequelle, die an keiner Stelle an der
ETA-Regelung hängt, etwa ein Kaminofen mit eigener Regelung. Die Anlage
weiß nichts von ihm: Er hat keinen Funktionsblock und keine Messwerte.
Ob er heizt, sagt eine Entität aus Home Assistant, siehe fremderzeuger.py
und die Einstellungen CONF_FREMDERZEUGER_*.
"""

ERZEUGER_BILDER = ("gas", "oel", "ofen", "allgemein")
"""Die Bilder, zwischen denen der Nutzer für Brenner, Fremdwärme und Fremderzeuger wählt.

Was hinter "Brenner" oder "Fremdwärme" wirklich steht - Gastherme,
Ölkessel, Kaminofen -, verrät die Anlage nicht. "allgemein" passt auf
alles. Die Karte "ETA Übersicht" zeichnet je Bild einen eigenen Erzeuger.
"""

ERZEUGER_VORGABE = {"brenner": "gas", "fremdwaerme": "ofen", "fremderzeuger": "ofen"}
"""Das Bild je Komponente, solange der Nutzer nichts gewählt hat: die Therme beim Brenner, der Kaminofen sonst."""

DEFAULT_COMPONENTS = ["kessel", "puffer"]

SWITCHES = {
    "kessel_schalter": {
        "component": "kessel",
        "translation_key": "kessel_schalter",
        "icon": "mdi:power",
    },
    "twin_schalter": {
        "component": "twin",
        "translation_key": "twin_schalter",
        "icon": "mdi:power",
    },
    **{
        f"{praefix}_schalter": {
            "component": heizkreis,
            "translation_key": f"{praefix}_schalter",
            "icon": "mdi:radiator",
            "nur_fuer_auswahl": True,
        }
        for heizkreis, (praefix, _name) in HEIZKREIS_NAMEN.items()
    },
    **{
        f"{komponente}_schalter": {
            "component": komponente,
            "translation_key": f"{komponente}_schalter",
            "icon": "mdi:power",
        }
        for komponente in EXTERNE_ANFORDERUNGEN
    },
}
"""Schaltbare Funktionen, je Komponente eine.

Die zu schreibenden Rohwerte stehen nicht hier, sondern kommen aus
/user/varinfo.

"nur_fuer_auswahl" markiert die Ein/Aus-Tasten der Heizkreise. Sie werden
gesucht und geprüft, ergeben aber keinen eigenen Schalter: Am Heizkreis
gibt es vier Betriebsarten, von denen immer genau eine gilt, und "Aus"
ist eine davon. Ein zusätzlicher Ein/Aus-Schalter daneben wäre ein
zweiter Bedienweg für dieselbe Sache. Die Auswahl braucht die Taste
trotzdem - sie schaltet damit auf "Aus".
"""

ENTASCHEN_TASTE = "Entaschentaste"
"""So heißt die Taste am Kessel, die eine Entaschung startet.

Sie steht unter "Sonstiges" und kennt die Zustände "Aus" und "Ein". Wie
jede Taste wird sie nur über den Namen gefunden und erst benutzt, wenn
/user/varinfo sie als beschreibbar mit genau zwei Zuständen meldet.
"""

STUECKHOLZ_ENTASCHEN = "kessel_entaschen_stueckholz"
"""Der zweite Knopf zum Entaschen am SH TWIN, für die Taste des Stückholzteils.

Sie reinigt nur dessen Wärmetauscher. "kessel_entaschen" bedient dort die
Taste des Pelletteils.
"""

ASCHEBOX_ENTITAETEN = (
    "kessel_entaschen",
    "aschebox_leeren_um",
    "aschebox_plan",
    "aschebox_plan_abbrechen",
)
"""Entaschen-Knopf und Aschebox-Plan - beide nur mit Entaschentaste am Kessel."""

ASCHEBOX_PHASEN = ["aus", "geplant", "glutabbrand", "entaschen", "leeren"]
"""Die Schritte des Aschebox-Plans, siehe aschebox.py."""

ASCHEBOX_DAUER_ANFANG = 30 * 60
"""So lange (Sekunden) vor der gewünschten Zeit schaltet der erste Plan ab.

Glutabbrand und Entaschung dauern laut Nutzer etwa eine halbe Stunde.
Danach gilt die gemessene Dauer.
"""

ASCHEBOX_AUFSCHLAG = 5 * 60
"""Kommt auf die gemessene Dauer obendrauf - die Asche soll etwas abkühlen."""

BETRIEBSART_TASTEN = {
    "automatik": "Auto Taste",
    "heizen": "Heizen Taste",
    "absenken": "Absenken Taste",
}
"""Die drei Tasten, die zusammen die Betriebsart eines Heizkreises ergeben.

Sie verhalten sich wie Radioknöpfe: Läuft der Heizkreis, steht genau eine
auf "Ein"; ist er aus, stehen alle drei auf "Aus".
"""

BETRIEBSART_BIS = {
    "heizen_bis_absenkzeit": "0/0/12218",
    "absenken_bis_heizzeit": "0/0/12231",
}
"""Heizen oder Absenken nur bis zur nächsten Schaltzeit, danach gilt wieder das Zeitprogramm.

Dahinter stehen zwei Tasten in der Regelung des Heizkreises. An einer
laufenden Heizung nachgesehen: Die Auto-Taste bleibt dabei auf "Ein", die
beiden schließen sich gegenseitig aus, und zur Schaltzeit stellt die
Anlage sie selbst zurück.
"""

KESSEL_SPERRE = {
    "component": "kessel",
    "translation_key": "kessel_sperre",
    "icon": "mdi:lock",
}
"""Der Schalter "Kessel sperren", siehe CONF_KESSEL_SPERRE.

Er steht nicht in SWITCHES, denn eine eigene Taste der Anlage ist er
nicht: Er bedient KESSEL_TASTE, siehe switch.ETAKesselSperre.
"""

BETRIEBSART_AUS = "aus"
"""Der vierte Eintrag der Auswahl, der keiner eigenen Taste entspricht."""

SELECTS = {
    f"{praefix}_betriebsart": {
        "component": heizkreis,
        "role": COMPONENTS[heizkreis]["roles"][0],
        "schalter": f"{praefix}_schalter",
        "translation_key": f"{praefix}_betriebsart",
        "icon": "mdi:home-thermometer",
    }
    for heizkreis, (praefix, _name) in HEIZKREIS_NAMEN.items()
}
"""Je Heizkreis eine Auswahl der Betriebsart."""

HEIZKREIS_BILDER = ["heizkoerper", "fussboden"]
"""Wie die Karte "ETA Übersicht" einen Heizkreis zeichnet: als Heizkörper oder als Fußbodenheizung.

Was verbaut ist, weiß die Anlage nicht - der Nutzer wählt es je Heizkreis,
siehe BILD_AUSWAHLEN.
"""

PUFFER_BILDER = ["gelb", "silber"]
"""In welcher Farbe die Karte "ETA Übersicht" einen Pufferspeicher zeichnet.

Es gibt ihn mit melonengelbem und mit silbernem Mantel. Welcher im Haus
steht, weiß die Anlage nicht. Gezeichnet wird er gelb, bis der Nutzer es
je Speicher anders wählt, siehe BILD_AUSWAHLEN.
"""

PARTIKEL_BILDER = ["automatisch", "kurz", "lang"]
"""Wie die Karte "ETA Übersicht" die Elektrode eines Partikelabscheiders zeichnet.

Kurz ist der eckige Bügel mit Zacken unter dem Isolator, wie ihn Pellet-
und Stückholzkessel haben, lang der hohe Stab mit Ästen nach beiden
Seiten der Hackgutkessel. Automatisch heißt: lang am Hackgutkessel, sonst
kurz, siehe ETADataUpdateCoordinator.hackgut. Ein großer Pelletkessel hat
ebenfalls die lange - deshalb lässt sich das Bild auch von Hand wählen,
siehe BILD_AUSWAHLEN.
"""

KESSEL_BILDER = ["automatisch", "pu", "pugrau", "pc", "pcgrau", "epe", "epebw", "sh", "esh", "hack", "ehack"]
"""Wie die Karte "ETA Übersicht" den Kessel zeichnet.

Automatisch heißt: wie die Integration ihn einordnet, siehe
ETADataUpdateCoordinator.kesselbauart. Nicht jede Heizung verrät genug
dafür, deshalb lässt sich das Bild auch von Hand wählen, siehe
BILD_AUSWAHLEN. Den Pelletteil eines SH TWIN zeichnet die Karte dazu.
"""

BILD_AUSWAHLEN = {
    "kessel_bild": {
        "component": "kessel",
        "name": "Kessel Bild",
        "translation_key": "kessel_bild",
        "icon": "mdi:image-edit-outline",
        "vorgabe": KESSEL_BILDER[0],
        "optionen": KESSEL_BILDER,
    },
    "partikelabscheider_bild": {
        "component": "partikelabscheider",
        "name": "Partikelabscheider Bild",
        "translation_key": "partikelabscheider_bild",
        "icon": "mdi:image-edit-outline",
        "vorgabe": PARTIKEL_BILDER[0],
        "optionen": PARTIKEL_BILDER,
    },
    "brenner_bild": {
        "component": "brenner",
        "name": "Brenner Bild",
        "translation_key": "brenner_bild",
        "icon": "mdi:image-edit-outline",
        "vorgabe": ERZEUGER_VORGABE["brenner"],
    },
    "fremdwaerme_bild": {
        "component": "fremdwaerme",
        "name": "Fremdwärme Bild",
        "translation_key": "fremdwaerme_bild",
        "icon": "mdi:image-edit-outline",
        "vorgabe": ERZEUGER_VORGABE["fremdwaerme"],
    },
    "fremderzeuger_bild": {
        "component": "fremderzeuger",
        "name": "Fremderzeuger Bild",
        "translation_key": "fremderzeuger_bild",
        "icon": "mdi:image-edit-outline",
        "vorgabe": ERZEUGER_VORGABE["fremderzeuger"],
    },
    **{
        f"{praefix}_bild": {
            "component": komponente,
            "name": f"Heizkreis {nummer} Bild",
            "translation_key": f"{praefix}_bild",
            "icon": "mdi:image-edit-outline",
            "vorgabe": HEIZKREIS_BILDER[0],
            "optionen": HEIZKREIS_BILDER,
        }
        for nummer, (komponente, (praefix, _name)) in enumerate(HEIZKREIS_NAMEN.items(), start=1)
    },
    **{
        f"{komponente}_bild": {
            "component": komponente,
            "name": f"Puffer{zusatz} Bild",
            "translation_key": f"{komponente}_bild",
            "icon": "mdi:image-edit-outline",
            "vorgabe": PUFFER_BILDER[0],
            "optionen": PUFFER_BILDER,
        }
        for komponente, zusatz in PUFFER_SPEICHER.items()
    },
}
"""Für Kessel, Erzeuger und Heizkreise eine Auswahl des Bildes am Gerät, unter "Konfiguration".

Die Auswahl ändert nichts an der Anlage. Die Karte "ETA Übersicht" fragt
sie ab, siehe ERZEUGER_BILDER und HEIZKREIS_BILDER. vorgabe: das Bild,
solange der Nutzer nichts gewählt hat - es ist das, was die Karten vor
dieser Auswahl gezeigt haben. optionen: was zur Wahl steht; ohne Angabe
die Bilder der Erzeuger.
"""

HEIZKURVE_ZAHLEN = {
    "kurve_minus10": ("Vorlauf bei minus 10 Grad", (10.0, 95.0), "mdi:chart-line", "°C"),
    "kurve_plus10": ("Vorlauf bei plus 10 Grad", (10.0, 95.0), "mdi:chart-line", "°C"),
    "vorlauf_absenkung": ("Vorlauf Absenkung", (0.0, 50.0), "mdi:arrow-collapse-down", "K"),
    "heizgrenze_heizen": (
        "Heizgrenze Heizen", (-20.0, 40.0), "mdi:thermometer-chevron-up", "°C"
    ),
    "heizgrenze_absenken": (
        "Heizgrenze Absenken", (-20.0, 40.0), "mdi:thermometer-chevron-down", "°C"
    ),
}
"""Die Heizkurve je Heizkreis als Zahlen: Name, Bereich falls die Anlage keinen nennt, Symbol, Einheit.

Vorlauf Max fehlt mit Absicht: Am Display lässt er sich nur mit Passwort
stellen. Die Karte zeigt ihn nur als Linie im Bild der Heizkurve.

Die Vorlauf Absenkung ist ein Abstand, keine Temperatur: um so viel liegt
der Vorlauf im Absenken unter der Kurve. Deshalb in Kelvin - als °C
rechnete Home Assistant sie für Fahrenheit falsch um.

"minus", "plus" und "Grad" statt der Zeichen: Aus "-10 °C" und "+10 °C"
würde dieselbe Entitäts-ID, aus "°C" ein "degc". Gefunden werden sie über
uri_discovery.HEIZKURVE_TEILE.
"""

def heizkurve_zahl(praefix: str, teil: str) -> str:
    """Der Schlüssel des Zahlenfelds zu einem Wert der Heizkurve, etwa heizkreis_kurve_minus10_stellen."""
    return f"{praefix}_{teil}_stellen"


ZAHLEN = {
    "lager_maximum_stellen": {
        "component": "lager",
        "name": "Lager Fassungsvermögen",
        "translation_key": "lager_maximum_stellen",
        "icon": "mdi:silo-outline",
        "quelle": "lager_maximum",
        "einheit": "kg",
        "schritt": 1,
        "grenzen": (0, MAX_LAGER_MAXIMUM),
        "sonst_in_home_assistant": True,
    },
    LAGER_VORRAT_ZAHL: {
        "component": "lager",
        "name": "Lager Vorrat",
        "translation_key": "lager_vorrat_stellen",
        "icon": "mdi:silo",
        "quelle": "lager_vorrat",
        "einheit": "kg",
        "schritt": 1,
        "grenzen": (0, MAX_LAGER_MAXIMUM),
    },
    VERBRAUCHSKORREKTUR_ZAHL: {
        "component": "kessel",
        "name": "Verbrauchskorrektur",
        "translation_key": VERBRAUCHSKORREKTUR_ZAHL,
        "icon": "mdi:scale-balance",
        "quelle": "kessel_verbrauchskorrektur",
        "von_der_anlage": True,
    },
    **{
        puffer_volumen_zahl(komponente): {
            "component": komponente,
            "name": f"Puffer{zusatz} Volumen" if zusatz else "Puffervolumen",
            "translation_key": puffer_volumen_zahl(komponente),
            "icon": "mdi:storage-tank-outline",
            "quelle": f"{komponente}_volumen",
            "einheit": "L",
            "schritt": 1,
            "grenzen": (0, MAX_PUFFER_VOLUMEN),
            "sonst_in_home_assistant": True,
            "puffer": komponente,
        }
        for komponente, zusatz in PUFFER_SPEICHER.items()
    },
    **{
        heizkurve_zahl(praefix, teil): {
            "component": heizkreis,
            "name": f"{name} {bezeichnung}",
            "translation_key": heizkurve_zahl(praefix, teil),
            "icon": symbol,
            "quelle": f"{praefix}_{teil}",
            "einheit": einheit,
            "schritt": 0.5,
            "grenzen": grenzen,
            "heizkurve": True,
        }
        for heizkreis, (praefix, name) in HEIZKREIS_NAMEN.items()
        for teil, (bezeichnung, grenzen, symbol, einheit) in HEIZKURVE_ZAHLEN.items()
    },
}
"""Zahlen, die sich an der Anlage einstellen lassen.

An die Anlage geschrieben wird nur, wenn sie die Zahl in /user/varinfo
als beschreibbar meldet. quelle:
der Messwert, dessen Objekt geschrieben wird - die Zahl zeigt denselben
Wert wie sein Sensor. grenzen: der Bereich, falls die Anlage keinen
nennt; nennt sie einen, gilt der engere. sonst_in_home_assistant: Das
Zahlenfeld gibt es auch, wenn nicht an die Anlage geschrieben werden
kann - es merkt sich seinen Wert dann in Home Assistant, siehe
CONF_LAGER_MAXIMUM und puffer_volumen_schluessel. puffer: die
Puffer-Komponente, zu der ein Puffervolumen gehört.

von_der_anlage: Einheit, Schrittweite und Grenzen nennt allein die
Anlage. Fehlt eine der beiden Grenzen, gibt es das Zahlenfeld nicht.

Die Verbrauchskorrektur eines Pelletkessels ("Kessel > Einschub >
Verbrauchskorrektur", neuere Software) gleicht an der Heizung an, wie viele
Kilogramm sie zählt. Am Hackgutkessel gibt es dafür HACKGUT_KORREKTUR_ZAHL.

Das Fassungsvermögen des Pelletlagers ("Lager > Vorrat > Maximaler
Vorrat") steht an der Anlage. Eine Anlage meldet es als beschreibbar, von
0 bis 100000 kg. Der Füllstand in Prozent rechnet mit ihm - oder mit dem
Wert, den sich das Zahlenfeld in Home Assistant gemerkt hat.

Den Vorrat des Pelletlagers ("Lager > Vorrat") stellt man am Display nach
einer Lieferung ein. Eine Anlage meldet ihn auch über die Webservices
als beschreibbar, in kg von -100000 bis 100000; hier gilt 0 als untere
Grenze. Das Zahlenfeld entsteht nur, wenn die Anlage ihn so meldet. Die
Aktion "Lieferung eintragen" erhöht ihn dann um die gelieferte Menge.

Die Heizkurve eines Heizkreises - Vorlauf bei -10 °C und +10 °C, die
Vorlauf Absenkung und die Heizgrenzen für Heizen und Absenken - stellt man in der Karte "ETA
Übersicht" am Knopf neben dem Heizkreis, siehe HEIZKURVE_ZAHLEN. Wie alle
nur, wenn die Anlage sie als beschreibbar meldet.

Das Puffervolumen ist beim PufferFlex das Gesamtvolumen der Anlage, siehe
uri_discovery.PUFFER_VOLUMEN. Das Zahlenfeld stellt es an der Anlage, und
Home Assistant meldet die Änderung eigens - es ist eine Einstellung der
Anlage. Beim älteren Funktionsblock "Puffer", der kein Gesamtvolumen
führt, merkt sich das Feld die Liter in Home Assistant.
"""

THERMOSTATE = {
    heizkreis: {
        "role": COMPONENTS[heizkreis]["roles"][0],
        "praefix": praefix,
        "betriebsart": f"{praefix}_betriebsart",
    }
    for heizkreis, (praefix, _name) in HEIZKREIS_NAMEN.items()
}
"""Je Heizkreis ein Thermostat - nur, wenn er einen Raumfühler über die externe Schnittstelle hat.

Das ist der Fall, wenn der Heizkreis im ETA-Assistenten mit "Raumfühler
ext. Schnittstelle" eingerichtet ist: Dann führt sein Menübaum
"Raumtemperatur über externe Schnittstellen". Der Thermostat zeigt als
Istwert "Raum" - den Wert, mit dem die Anlage gerade regelt - und stellt
"Raum Soll". Die Betriebsart kommt von der Auswahl desselben Heizkreises.
Beides schreibt in die Anlage und entsteht deshalb nur, wenn sie es als
beschreibbar meldet.
"""

THERMOSTAT_SOLL_GRENZEN = (10.0, 30.0)
"""In diesem Bereich lässt sich "Raum Soll" stellen.

Die Anlage nimmt 0 bis 80 °C an. Für einen Raum ergibt das nichts
Sinnvolles, und ein Tippfehler soll das Haus weder auskühlen noch
überheizen.
"""

WARMWASSER_GRENZEN = (0.0, 80.0)
"""In diesem Bereich lässt die Karte die Temperatur von Warmwasser-Zeitfenstern stellen.

So vom Nutzer festgelegt; enger, wenn die Anlage engere Grenzen meldet.
Bei den Ladezeiten des Puffers gibt es keine Temperatur - die Zeiten
steuern dort nur, ob geladen wird. Vor dem Speichern weist die Karte bei
jedem Warmwasser darauf hin, dass über WARMWASSER_VERBRUEHSCHUTZ zwingend
ein Verbrühschutz verbaut sein muss, beim Frischwassermodul außerdem, dass
unter FWM_REGELUNG keine gleichmäßige Regelung mehr gewährleistet ist.
"""

KOMBI_GRENZEN = (0.0, 100.0)
"""Warmwasser im Kombi-Puffer: was die Anlage als Minimum und Maximum meldet.

So vom Nutzer festgelegt - beim Kombispeicher ist immer ein Verbrühschutz
verbaut. Die 100 °C greifen nur, wenn die Anlage keine Grenze meldet.
"""

WARMWASSER_VERBRUEHSCHUTZ = 60.0
FWM_REGELUNG = 40.0

RAUMFUEHLER_TAKT = 30
"""So oft (Sekunden) schreibt die Integration die Raumtemperatur in die Anlage.

Höchstens halb so lang wie die Zeitüberwachung der Anlage, siehe
raumfuehler.py.
"""

RAUMFUEHLER_STUMM_NACH = 12 * 3600
"""Nach so vielen Sekunden ohne Lebenszeichen des Thermometers gibt es einen Hinweis.

Ein Thermometer mit leerer Batterie bleibt in Home Assistant oft auf
seinem letzten Wert stehen, statt als nicht verfügbar zu gelten. Die
Integration schreibt diesen Wert weiter, die Zeitüberwachung der Anlage
greift also nicht. So vom Nutzer festgelegt: weiterschreiben, aber nach
12 Stunden unter Reparaturen darauf hinweisen.
"""


ZEITPROGRAMM_ZUSTAENDE = {"ein": "heizzeit", "aus": "absenkzeit"}
"""Was der Schaltzustand der Heizzeiten eines Heizkreises bedeutet.

"Ein" meldet die Anlage, solange eines der Zeitfenster läuft, sonst
"Aus" - dann gilt die Absenktemperatur. Das Zeitprogramm läuft auch in
den Betriebsarten "Heizen" und "Absenken" weiter, bestimmt dort aber
nichts; die Karte zeigt es deshalb nur im Auto-Modus.
"""


def raumfuehler_schluessel(heizkreis):
    """Unter welchem Schlüssel das gewählte Thermometer eines Heizkreises steht."""
    return f"{heizkreis}_raumfuehler"


def zeitueberwachung_schluessel(heizkreis):
    """Feld im Dialog für die Zeitüberwachung eines Heizkreises, in Minuten."""
    return f"{heizkreis}_zeitueberwachung"


WOCHENTAGE = {
    "monday": "Montag",
    "tuesday": "Dienstag",
    "wednesday": "Mittwoch",
    "thursday": "Donnerstag",
    "friday": "Freitag",
    "saturday": "Samstag",
    "sunday": "Sonntag",
}
"""Die Wochentage, links wie der Zeitplan-Helfer von Home Assistant sie
nennt, rechts wie sie im Menübaum unter "Heizzeiten" stehen."""

ZEITFENSTER_JE_TAG = 3
"""So viele Zeitfenster hat das Zeitprogramm eines Heizkreises je Tag."""

ZEITPLAN_TAKT = 300
"""So oft (Sekunden) sieht die Integration nach, ob sich ein gewählter Zeitplan geändert hat.

Meist merkt sie es sofort: Ein geänderter Helfer schreibt seinen Zustand
neu. Der Takt ist die Rückfallebene. Gelesen wird dabei nur der Zeitplan,
nicht die Anlage.
"""

ZEITPLAN_TEMPERATUR = ("temperatur", "temperature")
"""Unter diesen Namen darf ein Block des Zeitplans eine Raumtemperatur mitbringen."""


def zeitfenster_schluessel(praefix, tag, nummer):
    """Unter welchem Schlüssel ein Zeitfenster gefunden wird, etwa heizkreis_zeitfenster_monday_1."""
    return f"{praefix}_zeitfenster_{tag}_{nummer}"


def absenkwert_schluessel(praefix, tag):
    """Unter welchem Schlüssel der "Wert außerhalb der Zeitfenster" eines Tages gefunden wird."""
    return f"{praefix}_absenkwert_{tag}"


def zeitplan_schluessel(heizkreis):
    """Unter welchem Schlüssel der gewählte Zeitplan eines Heizkreises steht."""
    return f"{heizkreis}_zeitplan"


def ohne_eigenes_schreiben(einstellungen) -> dict:
    """Was eine Einrichtung bis 0.32 ohne Freigabe zum Schalten ablegt, wenn sie auf 0.33 kommt.

    Seit 0.33 ist das Schalten immer möglich. Wer es vorher abgeschaltet
    hatte, konnte trotzdem noch einen Raumfühler, einen Zeitplan oder die
    Sperre durch den Fremderzeuger gespeichert haben, wirkungslos. Alle
    drei schreiben von selbst in die Anlage. Nach dem Update sollen nur
    Schalter und Tasten dazukommen, die jemand bedienen muss - deshalb
    werden die drei hier geleert. Mit Freigabe bleibt alles, wie es war.
    """
    if einstellungen.get(CONF_ENABLE_SWITCHES):
        return {}
    leer: dict = {
        schluessel(heizkreis): None
        for heizkreis in THERMOSTATE
        for schluessel in (raumfuehler_schluessel, zeitplan_schluessel)
        if einstellungen.get(schluessel(heizkreis))
    }
    if einstellungen.get(CONF_FREMDERZEUGER_SPERRT):
        leer[CONF_FREMDERZEUGER_SPERRT] = []
    return leer


LEGACY_SCHEMA_COMPONENTS = {
    "Kessel": ["kessel"],
    "Kessel + Puffer": ["kessel", "puffer"],
    "Kessel + Puffer + 1x Heizkreis": ["kessel", "puffer", "hk1"],
    "Kessel + Puffer + FWM": ["kessel", "puffer", "fwm"],
    "Kessel + Puffer + 1x Heizkreis + FWM": ["kessel", "puffer", "hk1", "fwm"],
    "Kessel + Puffer + 2x Heizkreis": ["kessel", "puffer", "hk1", "hk2"],
    "Kessel + Puffer + 2x Heizkreis + FWM": ["kessel", "puffer", "hk1", "hk2", "fwm"],
}
"""Übersetzt die festen Anlagenschemata bis Version 0.14 in Komponenten."""

def _weitere_puffer_sensoren():
    """Zustand, Ladezustand, Volumen und Ladepumpe des zweiten bis achten Puffers.

    Der erste hat eigene Einträge, weil es ihn schon vorher gab.
    """
    sensoren = {}
    for komponente, zusatz in list(PUFFER_SPEICHER.items())[1:]:
        sensoren.update(
            {
                f"{komponente}_zustand": {
                    "component": komponente,
                    "name": f"Puffer{zusatz} Zustand",
                    "translation_key": f"{komponente}_zustand",
                    "icon": "mdi:storage-tank",
                    "is_string": True,
                },
                f"{komponente}_ladezustand": {
                    "component": komponente,
                    "name": f"Puffer{zusatz} Ladezustand",
                    "translation_key": f"{komponente}_ladezustand",
                    "nur_wenn_vorhanden": True,
                    "icon": "mdi:battery-charging-60",
                    "device_class": None,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "default_unit": "%",
                },
                f"{komponente}_ladepumpe": {
                    "component": komponente,
                    "name": f"Puffer{zusatz} Ladepumpe",
                    "translation_key": f"{komponente}_ladepumpe",
                    "nur_wenn_vorhanden": True,
                    "icon": "mdi:pump",
                    "is_string": True,
                },
            }
        )
    return sensoren


def _fernleitung_sensoren():
    """Fernpumpe und Zustand je Fernleitung - den Zustand nur, wenn der Menübaum ihn führt."""
    sensoren = {}
    for komponente, zusatz in FERNLEITUNGEN.items():
        sensoren.update(
            {
                f"{komponente}_pumpe": {
                    "component": komponente,
                    "name": f"Fernleitung{zusatz} Pumpe",
                    "translation_key": f"{komponente}_pumpe",
                    "icon": "mdi:pump",
                    "is_string": True,
                },
                f"{komponente}_zustand": {
                    "component": komponente,
                    "name": f"Fernleitung{zusatz} Zustand",
                    "translation_key": f"{komponente}_zustand",
                    "nur_wenn_vorhanden": True,
                    "icon": "mdi:pipe",
                    "is_string": True,
                },
            }
        )
    return sensoren


def _externe_sensoren():
    """Je externer Anforderung ihr Zustand, ob gerade Wärme angefordert ist, welche, und ihre Pumpe.

    Zustand, Anforderung und Pumpe stehen in den Worten der Heizung da. Es
    gibt mehrere Arten externer Anforderungen, nicht jede hat alles davon,
    siehe ETADataUpdateCoordinator._unbenutztes_entfernen.
    """
    arten = {
        "zustand": ("Zustand", {"icon": "mdi:electric-switch", "is_string": True}),
        "angefordert": ("Angefordert", {"icon": "mdi:heat-wave", "is_string": True}),
        "pumpe": ("Pumpe", {"icon": "mdi:pump", "is_string": True}),
        "temperatur": (
            "Angeforderte Temperatur",
            {
                "icon": "mdi:thermometer",
                "device_class": SensorDeviceClass.TEMPERATURE,
                "state_class": SensorStateClass.MEASUREMENT,
                "default_unit": "°C",
            },
        ),
        "leistung": (
            "Angeforderte Leistung",
            {
                "icon": "mdi:fire",
                "device_class": SensorDeviceClass.POWER,
                "state_class": SensorStateClass.MEASUREMENT,
                "default_unit": "kW",
                "einheiten": ("W", "kW"),
            },
        ),
    }
    return {
        f"{komponente}_{art}": {
            "component": komponente,
            "name": f"Externe Anforderung{zusatz} {bezeichnung}",
            "translation_key": f"{komponente}_{art}",
            "nur_wenn_vorhanden": True,
            **angaben,
        }
        for komponente, zusatz in EXTERNE_ANFORDERUNGEN.items()
        for art, (bezeichnung, angaben) in arten.items()
    }


def _raum_sensoren():
    """Je Raum einer Einzelraumregelung Temperatur, Sollwert, Ventil und Zustand."""
    temperatur = {
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    }
    arten = {
        "temperatur": ("Raumtemperatur", {"icon": "mdi:home-thermometer-outline", **temperatur}),
        "soll": ("Raum Soll", {"icon": "mdi:thermometer-check", **temperatur}),
        "ventil": (
            "Ventil",
            {
                "icon": "mdi:valve",
                "device_class": None,
                "state_class": SensorStateClass.MEASUREMENT,
                "default_unit": "%",
            },
        ),
        "zustand": ("Zustand", {"icon": "mdi:information-outline", "is_string": True}),
    }
    return {
        f"{raum}_{art}": {
            "component": raum,
            "name": f"Raum {nummer} {bezeichnung}",
            "translation_key": f"{raum}_{art}",
            "nur_wenn_vorhanden": True,
            **angaben,
        }
        for raum, nummer in RAEUME.items()
        for art, (bezeichnung, angaben) in arten.items()
    }


def _heizkreis_sensoren():
    """Je Heizkreis Vorlauf, Anforderung, Raumtemperatur und Zeitprogramm."""
    temperatur = {
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    }
    arten = {
        "vorlauf": ("Vorlauftemperatur", {"icon": "mdi:thermometer", **temperatur}),
        "anforderung": ("Anforderung", {"icon": "mdi:heat-wave", "is_string": True}),
        "raum": (
            "Raumtemperatur",
            {"nur_wenn_vorhanden": True, "icon": "mdi:home-thermometer-outline", **temperatur},
        ),
        "zeitprogramm": (
            "Zeitprogramm",
            {
                "nur_wenn_vorhanden": True,
                "icon": "mdi:calendar-clock",
                "device_class": SensorDeviceClass.ENUM,
                "is_string": True,
                "zustaende": ZEITPROGRAMM_ZUSTAENDE,
            },
        ),
    }
    return {
        f"{praefix}_{art}": {
            "component": heizkreis,
            "name": f"{name} {bezeichnung}",
            "translation_key": f"{praefix}_{art}",
            **angaben,
        }
        for heizkreis, (praefix, name) in HEIZKREIS_NAMEN.items()
        for art, (bezeichnung, angaben) in arten.items()
    }


def _kombi_sensoren():
    """Das Warmwasser im Kombispeicher, je Puffer: Temperatur und - beim älteren Puffer - Zustand.

    Den Warmwasserbereich führt ein Puffer im Menübaum auch ohne
    Kombispeicher. Die Sensoren entstehen deshalb nur, wenn er eingerichtet
    ist, siehe ETADataUpdateCoordinator._kombi_pruefen.
    """
    sensoren = {}
    for komponente, zusatz in PUFFER_SPEICHER.items():
        sensoren.update(
            {
                f"{komponente}_warmwasser": {
                    "component": komponente,
                    "name": f"Puffer{zusatz} Warmwasser",
                    "translation_key": f"{komponente}_warmwasser",
                    "nur_wenn_vorhanden": True,
                    "icon": "mdi:water-thermometer",
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "default_unit": "°C",
                },
                f"{komponente}_warmwasser_zustand": {
                    "component": komponente,
                    "name": f"Puffer{zusatz} Warmwasser Zustand",
                    "translation_key": f"{komponente}_warmwasser_zustand",
                    "nur_wenn_vorhanden": True,
                    "icon": "mdi:water-boiler",
                    "is_string": True,
                },
            }
        )
    return sensoren


def _warmwasser_zustand_sensoren():
    """Zustand und Pumpen je Frischwassermodul oder Warmwasserspeicher.

    Der Zustand sagt beim Warmwasserspeicher, ob er lädt, die Ladepumpe, ob
    dafür gerade Wärme fließt. Das Frischwassermodul hat stattdessen eine
    Pufferpumpe: Sie läuft, solange es Wasser erwärmt - beim Zapfen und bei
    laufender Zirkulation. Jeder Sensor nur, wenn der Menübaum ihn führt.

    Die Anforderung der Pufferpumpe bleibt nach dem Zapfen stehen, obwohl
    kein Wasser mehr fließt: Geregelt wird die Pumpe über ihre Drehzahl,
    und die steht in Ruhe auf 0 % (Rückmeldung von einer Anlage mit
    Frischwassermodul). Ob gerade Wasser erwärmt wird, zeigen deshalb die
    Drehzahl der Pufferpumpe und der Durchfluss. Ihre Einheit kommt von der
    Anlage (einheit_der_anlage): Belegt ist sie an keinem Bericht.

    Der Durchfluss ist "Warmwasser > Sekundär Durchfluss". Der Eingang
    "Durchflusssensor" meldet an derselben Anlage die Impulse in Hz und
    fällt in Ruhe nicht auf null - die Karte zeigte damit dauerhaft
    "Zapfung läuft".

    Ein Warmwasserspeicher kann einen zweiten Fühler unten haben, etwa für
    eine Solaranlage. Eingerichtet steht er unter "Eingänge >
    Warmwasserspeicher unten" (Menübaum einer Anlage mit diesem Fühler).
    Der Anzeigewert gleichen Namens unter "Warmwasserspeicher" steht
    dagegen an jedem Warmwasserspeicher, auch ohne den Fühler - gesucht
    wird deshalb nur der Eingang.
    """
    sensoren = {}
    for komponente, zusatz in WARMWASSER_SPEICHER.items():
        name = f"Warmwasser{zusatz}" if zusatz else "FWM"
        sensoren[f"{komponente}_warmwasser_unten"] = {
            "component": komponente,
            "name": f"{name} Temperatur unten" if zusatz else f"{name} Warmwassertemperatur unten",
            "translation_key": f"{komponente}_warmwasser_unten",
            "nur_wenn_vorhanden": True,
            "icon": "mdi:water-thermometer",
            "device_class": SensorDeviceClass.TEMPERATURE,
            "state_class": SensorStateClass.MEASUREMENT,
            "default_unit": "°C",
        }
        for art, bezeichnung, symbol in (
            ("durchfluss", "Durchfluss", "mdi:waves-arrow-right"),
            ("pufferpumpe_drehzahl", "Pufferpumpe Drehzahl", "mdi:pump"),
        ):
            sensoren[f"{komponente}_{art}"] = {
                "component": komponente,
                "name": f"{name} {bezeichnung}",
                "translation_key": f"{komponente}_{art}",
                "nur_wenn_vorhanden": True,
                "icon": symbol,
                "einheit_der_anlage": True,
            }
        for art, bezeichnung, symbol in (
            ("zustand", "Zustand", "mdi:water-boiler"),
            ("ladepumpe", "Ladepumpe", "mdi:pump"),
            ("pufferpumpe", "Pufferpumpe", "mdi:pump"),
        ):
            sensoren[f"{komponente}_{art}"] = {
                "component": komponente,
                "name": f"{name} {bezeichnung}",
                "translation_key": f"{komponente}_{art}",
                "nur_wenn_vorhanden": True,
                "icon": symbol,
                "is_string": True,
            }
    return sensoren


def _weitere_warmwasser_sensoren():
    """Temperatur und Zirkulationspumpe des zweiten bis achten Warmwassers.

    Die Zirkulationspumpe nur, wenn es sie gibt - ein Speicher ohne
    Zirkulation hat keine.
    """
    sensoren = {}
    for komponente, zusatz in list(WARMWASSER_SPEICHER.items())[1:]:
        sensoren.update(
            {
                f"{komponente}_warmwasser": {
                    "component": komponente,
                    "name": f"Warmwasser{zusatz} Temperatur",
                    "translation_key": f"{komponente}_warmwasser",
                    "icon": "mdi:water-thermometer",
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "default_unit": "°C",
                },
                f"{komponente}_zirkulationspumpe": {
                    "component": komponente,
                    "name": f"Warmwasser{zusatz} Zirkulationspumpe",
                    "translation_key": f"{komponente}_zirkulationspumpe",
                    "nur_wenn_vorhanden": True,
                    "icon": "mdi:pump",
                    "is_string": True,
                },
            }
        )
    return sensoren


PARTIKEL_NETZTEILE = {
    "": ("", "14912"),
    "_2": (" 2", "14909"),
    "_3": (" 3", "14914"),
    "_4": (" 4", "14919"),
    "_5": (" 5", "14920"),
    "_6": (" 6", "14921"),
    "_rechts": (" rechts", "14913"),
}
"""Die Netzteile eines Partikelabscheiders.

Je Netzteil der Anhang in den Schlüsseln, der Zusatz hinter "Abscheider
Netzteil" im Menübaum und die Nummer in der Mitte seiner Adressen. So
führt der Menübaum einer echten Anlage sie unter "Partikelabscheider":
"Abscheider Netzteil", "Abscheider Netzteil 2" bis "6" und "Abscheider
Netzteil rechts" - alle sieben, gleich wie viele eingebaut sind. Die
meisten Anlagen haben eines, große mit zwei Elektroden zwei, Kaskaden
mehr. Welche es gibt, verrät der Menübaum also nicht: Die Sensoren des
ersten Netzteils sind deshalb von Anfang an da, die der übrigen ab Werk
ausgeschaltet ("ab_werk_aus").
"""

PARTIKEL_WERTE = (
    ("spannung", "Hochspannung", "Hochspannung Ist", "13125", "mdi:flash-triangle-outline"),
    ("strom", "Strom", "Strom Ist", "13127", "mdi:current-dc"),
    ("leistung", "Leistung", "Aktuelle Leistung", "14530", "mdi:lightning-bolt-outline"),
)
"""Was je Netzteil gelesen wird: Art, Name des Sensors, Name im Menübaum, Kennung am Ende der Adresse, Symbol."""


PARTIKEL_BEIWERTE = {"leistung_soll": "soll", "leistung_max": "maximum", "zustand": "zustand"}
"""Was am Partikelabscheider mitgelesen wird, ohne eigener Sensor zu sein.

Soll und Maximum der Leistung stehen als Attribute "soll" und "maximum"
an den Sensoren der Leistung: Die Karte misst daran, wie stark die
Elektrode leuchtet. Dazu "zustand": der Zustand des Abscheiders in den
Worten der Anlage - die Karte zeigt ihn als Schildchen. Schlüssel hinter
"partikelabscheider_" und Name des Attributs.
"""


def _partikel_sensoren():
    """Die Sensoren des Partikelabscheiders: je Netzteil Hochspannung, Strom und Leistung.

    Mehr führt die Integration aus diesem Funktionsblock nicht, und sie
    schreibt dort nie - er arbeitet mit Hochspannung. Auch unter "Weitere
    Werte" steht er nicht zur Wahl, siehe weitere_werte.GESPERRT.

    Die Einheiten sind an keinem Bericht belegt und kommen deshalb von
    der Anlage (einheit_der_anlage).
    """
    sensoren = {}
    for anhang, (zusatz, _nummer) in PARTIKEL_NETZTEILE.items():
        for art, bezeichnung, _name, _kennung, symbol in PARTIKEL_WERTE:
            key = f"partikelabscheider{anhang}_{art}"
            sensoren[key] = {
                "component": "partikelabscheider",
                "name": f"Partikelabscheider{' Netzteil' + zusatz if anhang else ''} {bezeichnung}",
                "translation_key": key,
                "icon": symbol,
                "einheit_der_anlage": True,
                **({"nur_wenn_vorhanden": True, "ab_werk_aus": True} if anhang else {}),
            }
    return sensoren


SENSORS = {
    "kessel_temperatur": {
        "component": "kessel",
        "name": "Kesseltemperatur",
        "translation_key": "kessel_temperatur",
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "ruecklauf_temperatur": {
        "component": "kessel",
        "name": "Rücklauftemperatur",
        "translation_key": "ruecklauf_temperatur",
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "kessel_druck": {
        "component": "kessel",
        "name": "Kesseldruck",
        "translation_key": "kessel_druck",
        "icon": "mdi:gauge",
        "device_class": SensorDeviceClass.PRESSURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "bar",
    },
    "pellet_tagesbehälter": {
        "component": "kessel",
        "name": "Pellet Inhalt Tagesbehälter",
        "translation_key": "pellet_tagesbehaelter",
        "icon": "mdi:weight-kilogram",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kg",
    },
    "aussentemperatur": {
        "component": "kessel",
        "name": "Außentemperatur",
        "translation_key": "aussentemperatur",
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "kessel_soll": {
        "component": "kessel",
        "name": "Kessel Solltemperatur",
        "translation_key": "kessel_soll",
        "icon": "mdi:thermostat",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "restsauerstoff": {
        "component": "kessel",
        "name": "Restsauerstoff",
        "translation_key": "restsauerstoff",
        "icon": "mdi:percent",
        "device_class": None,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "%",
    },
    "abgas_temperatur": {
        "component": "kessel",
        "name": "Abgastemperatur",
        "translation_key": "abgas_temperatur",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:smoke",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "pellet_gesamtverbrauch": {
        "component": "kessel",
        "name": "Pellet Gesamtverbrauch",
        "translation_key": "pellet_gesamtverbrauch",
        "icon": "mdi:counter",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kg",
    },
    "kessel_volllaststunden": {
        "component": "kessel",
        "name": "Kessel Volllaststunden",
        "translation_key": "kessel_volllaststunden",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:timer-outline",
        "device_class": SensorDeviceClass.DURATION,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "s",
        "suggested_unit": "h",
    },
    "kessel_waermeleistung": {
        "component": "kessel",
        "name": "Kessel Wärmeleistung",
        "translation_key": "kessel_waermeleistung",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:fire",
        "device_class": SensorDeviceClass.POWER,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kW",
        "einheiten": ("W", "kW"),
    },
    "kessel_waermemenge": {
        "component": "kessel",
        "name": "Kessel Wärmemenge",
        "translation_key": "kessel_waermemenge",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:heat-wave",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
        "einheiten": ("Wh", "kWh", "MWh"),
    },
    "kessel_ertrag_heute": {
        "component": "kessel",
        "name": "Kessel Ertrag heute",
        "translation_key": "kessel_ertrag_heute",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:heat-wave",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
        "einheiten": ("Wh", "kWh", "MWh"),
    },
    "kessel_strom": {
        "component": "kessel",
        "name": "Kessel Stromverbrauch",
        "translation_key": "kessel_strom",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:meter-electric-outline",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
        "einheiten": ("Wh", "kWh", "MWh"),
    },
    "umfeld_strom": {
        "component": "kessel",
        "name": "Heizungsumfeld Stromverbrauch",
        "translation_key": "umfeld_strom",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:meter-electric-outline",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
        "einheiten": ("Wh", "kWh", "MWh"),
    },
    "aschebox_verbrauch": {
        "component": "kessel",
        "name": "Aschebox Verbrauch seit Leerung",
        "translation_key": "aschebox_verbrauch",
        "icon": "mdi:trash-can",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kg",
    },
    "entaschung_verbrauch": {
        "component": "kessel",
        "name": "Verbrauch seit Entaschung",
        "translation_key": "entaschung_verbrauch",
        "icon": "mdi:fire",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kg",
    },
    "hackgut_anforderung": {
        "component": "kessel",
        "name": "Hackgut Austragung Anforderung",
        "translation_key": "hackgut_anforderung",
        "nur_wenn_vorhanden": True,
        "nur_hackgut": True,
        "icon": "mdi:screw-lag",
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "%",
    },
    "hackgut_austragung": {
        "component": "kessel",
        "name": "Hackgut Austragung",
        "translation_key": "hackgut_austragung",
        "nur_wenn_vorhanden": True,
        "nur_hackgut": True,
        "icon": "mdi:screw-lag",
        "is_string": True,
    },
    "hackgut_stoker": {
        "component": "kessel",
        "name": "Hackgut Stoker",
        "translation_key": "hackgut_stoker",
        "nur_wenn_vorhanden": True,
        "nur_hackgut": True,
        "icon": "mdi:screw-lag",
        "is_string": True,
    },
    "twin_zustand": {
        "component": "twin",
        "name": "Pelletbrenner Zustand",
        "translation_key": "twin_zustand",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:fire",
        "is_string": True,
    },
    "twin_einschub": {
        "component": "twin",
        "name": "Pelletbrenner Einschub",
        "translation_key": "twin_einschub",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:screw-lag",
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "%",
    },
    "twin_temperatur": {
        "component": "twin",
        "name": "Pelletbrenner Kesseltemperatur",
        "translation_key": "twin_temperatur",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "twin_abgas_temperatur": {
        "component": "twin",
        "name": "Pelletbrenner Abgastemperatur",
        "translation_key": "twin_abgas_temperatur",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:smoke",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "twin_restsauerstoff": {
        "component": "twin",
        "name": "Pelletbrenner Restsauerstoff",
        "translation_key": "twin_restsauerstoff",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:percent",
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "%",
    },
    "twin_volllaststunden": {
        "component": "twin",
        "name": "Pelletbrenner Volllaststunden",
        "translation_key": "twin_volllaststunden",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:timer-outline",
        "device_class": SensorDeviceClass.DURATION,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "s",
        "suggested_unit": "h",
    },
    "aschebox_schwelle": {
        "component": "kessel",
        "name": "Aschebox Leeren nach",
        "translation_key": "aschebox_schwelle",
        "icon": "mdi:trash-can-outline",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kg",
    },
    "puffer_ladezustand": {
        "component": "puffer",
        "name": "Puffer Ladezustand",
        "translation_key": "puffer_ladezustand",
        "icon": "mdi:battery-charging-60",
        "device_class": None,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "%",
    },
    "puffer_zustand": {
        "component": "puffer",
        "name": "Puffer Zustand",
        "translation_key": "puffer_zustand",
        "icon": "mdi:storage-tank",
        "is_string": True,
    },
    "puffer_ladepumpe": {
        "component": "puffer",
        "name": "Puffer Ladepumpe",
        "translation_key": "puffer_ladepumpe",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:pump",
        "is_string": True,
    },
    **_weitere_puffer_sensoren(),
    **_kombi_sensoren(),
    **_heizkreis_sensoren(),
    "fwm_warmwasser": {
        "component": "fwm",
        "name": "FWM Warmwassertemperatur",
        "translation_key": "fwm_warmwasser",
        "icon": "mdi:water-thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    **_weitere_warmwasser_sensoren(),
    **_warmwasser_zustand_sensoren(),
    "kessel_zustand": {
        "component": "kessel",
        "name": "Kessel Zustand",
        "translation_key": "kessel_zustand",
        "icon": "mdi:fire",
        "is_string": True,
    },
    "lager_vorrat": {
        "component": "lager",
        "name": "Lager Vorrat",
        "translation_key": "lager_vorrat",
        "nachkommastellen": 0,
        "icon": "mdi:silo",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kg",
    },
    "lager_warngrenze": {
        "component": "lager",
        "name": "Lager Warngrenze",
        "translation_key": "lager_warngrenze",
        "nachkommastellen": 0,
        "icon": "mdi:alert-outline",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kg",
    },
    "lager_maximum": {
        "component": "lager",
        "name": "Lager Fassungsvermögen",
        "translation_key": "lager_maximum",
        "nachkommastellen": 0,
        "icon": "mdi:silo-outline",
        "device_class": SensorDeviceClass.WEIGHT,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kg",
    },
    "lager_zustand": {
        "component": "lager",
        "name": "Lager Austragung",
        "translation_key": "lager_zustand",
        "icon": "mdi:screw-lag",
        "is_string": True,
    },
    "solar_kollektor": {
        "component": "solar",
        "name": "Solar Kollektortemperatur",
        "translation_key": "solar_kollektor",
        "icon": "mdi:solar-panel-large",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "solar_leistung": {
        "component": "solar",
        "name": "Solar Leistung",
        "translation_key": "solar_leistung",
        "icon": "mdi:flash",
        "device_class": SensorDeviceClass.POWER,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kW",
    },
    "solar_waermemenge": {
        "component": "solar",
        "name": "Solar Wärmemenge",
        "translation_key": "solar_waermemenge",
        "icon": "mdi:sun-thermometer",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
    },
    "solar_ertrag_heute": {
        "component": "solar",
        "name": "Solar Ertrag heute",
        "translation_key": "solar_ertrag_heute",
        "icon": "mdi:weather-sunny",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
    },
    "solar_ertrag_gestern": {
        "component": "solar",
        "name": "Solar Ertrag gestern",
        "translation_key": "solar_ertrag_gestern",
        "icon": "mdi:weather-sunset-down",
        "device_class": SensorDeviceClass.ENERGY,
        "default_unit": "kWh",
    },
    "solar_zustand": {
        "component": "solar",
        "name": "Solar Zustand",
        "translation_key": "solar_zustand",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:solar-power-variant",
        "is_string": True,
    },
    "solar_pumpe": {
        "component": "solar",
        "name": "Solar Kollektorpumpe",
        "translation_key": "solar_pumpe",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:pump",
        "is_string": True,
    },
    "solar_kollektor_2": {
        "component": "solar",
        "name": "Solar Kollektor 2 Temperatur",
        "translation_key": "solar_kollektor_2",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:solar-panel-large",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    **{
        f"solar_ventil_{feld}": {
            "component": "solar",
            "name": f"Solar Kollektor {feld} Ventil",
            "translation_key": f"solar_ventil_{feld}",
            "nur_wenn_vorhanden": True,
            "icon": "mdi:valve",
            "is_string": True,
        }
        for feld in (1, 2)
    },
    "pvm_heizstab": {
        "component": "pvm",
        "name": "PV-Heizmodul Heizstab",
        "translation_key": "pvm_heizstab",
        "icon": "mdi:heating-coil",
        "device_class": SensorDeviceClass.POWER,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kW",
    },
    "pvm_temperatur_oben": {
        "component": "pvm",
        "name": "PV-Heizmodul Temperatur oben",
        "translation_key": "pvm_temperatur_oben",
        "icon": "mdi:thermometer-chevron-up",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "pvm_temperatur_mitte": {
        "component": "pvm",
        "name": "PV-Heizmodul Temperatur Mitte",
        "translation_key": "pvm_temperatur_mitte",
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "pvm_temperatur_unten": {
        "component": "pvm",
        "name": "PV-Heizmodul Temperatur unten",
        "translation_key": "pvm_temperatur_unten",
        "icon": "mdi:thermometer-chevron-down",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "pvm_zustand": {
        "component": "pvm",
        "name": "PV-Heizmodul Zustand",
        "translation_key": "pvm_zustand",
        "icon": "mdi:solar-power",
        "is_string": True,
    },
    "pvm_gesamtenergie": {
        "component": "pvm",
        "name": "PV-Heizmodul Gesamtenergie",
        "translation_key": "pvm_gesamtenergie",
        "icon": "mdi:lightning-bolt",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
    },
    "pvm_ertrag_heute": {
        "component": "pvm",
        "name": "PV-Heizmodul Ertrag heute",
        "translation_key": "pvm_ertrag_heute",
        "icon": "mdi:weather-sunny",
        "device_class": SensorDeviceClass.ENERGY,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "kWh",
    },
    "pvm_ertrag_gestern": {
        "component": "pvm",
        "name": "PV-Heizmodul Ertrag gestern",
        "translation_key": "pvm_ertrag_gestern",
        "icon": "mdi:weather-sunset-down",
        "device_class": SensorDeviceClass.ENERGY,
        "default_unit": "kWh",
    },
    "fwm_zirkulationspumpe": {
        "component": "fwm",
        "name": "FWM Zirkulationspumpe",
        "translation_key": "fwm_zirkulationspumpe",
        "icon": "mdi:pump",
        "is_string": True,
    },
    "brenner_anforderung": {
        "component": "brenner",
        "name": "Brenner Anforderung",
        "translation_key": "brenner_anforderung",
        "icon": "mdi:fire-alert",
        "is_string": True,
    },
    "brenner_temperatur": {
        "component": "brenner",
        "name": "Brenner Temperatur",
        "translation_key": "brenner_temperatur",
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "brenner_leistung_soll": {
        "component": "brenner",
        "name": "Brenner Leistung Soll",
        "translation_key": "brenner_leistung_soll",
        "icon": "mdi:gauge",
        "device_class": SensorDeviceClass.POWER,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "kW",
    },
    "brenner_volllaststunden": {
        "component": "brenner",
        "name": "Brenner Volllaststunden",
        "translation_key": "brenner_volllaststunden",
        "icon": "mdi:timer-outline",
        "device_class": SensorDeviceClass.DURATION,
        "state_class": SensorStateClass.TOTAL_INCREASING,
        "default_unit": "s",
        "suggested_unit": "h",
    },
    "brenner_zustand": {
        "component": "brenner",
        "name": "Brenner Zustand",
        "translation_key": "brenner_zustand",
        "nur_wenn_vorhanden": True,
        "icon": "mdi:fire",
        "is_string": True,
    },
    "fremdwaerme_temperatur": {
        "component": "fremdwaerme",
        "name": "Fremdwärme Temperatur",
        "translation_key": "fremdwaerme_temperatur",
        "icon": "mdi:fireplace",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "fremdwaerme_speicher": {
        "component": "fremdwaerme",
        "name": "Fremdwärme Speichertemperatur",
        "translation_key": "fremdwaerme_speicher",
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    },
    "fremdwaerme_zustand": {
        "component": "fremdwaerme",
        "name": "Fremdwärme Zustand",
        "translation_key": "fremdwaerme_zustand",
        "icon": "mdi:fireplace",
        "is_string": True,
    },
    "fremdwaerme_ladepumpe": {
        "component": "fremdwaerme",
        "name": "Fremdwärme Ladepumpe",
        "translation_key": "fremdwaerme_ladepumpe",
        "icon": "mdi:pump",
        "is_string": True,
    },
    **_fernleitung_sensoren(),
    **_externe_sensoren(),
    **_raum_sensoren(),
    **_partikel_sensoren(),
    "brennwert_zustand": {
        "component": "brennwert",
        "name": "Brennwert-Wärmetauscher Zustand",
        "translation_key": "brennwert_zustand",
        "icon": "mdi:water-sync",
        "is_string": True,
    },
}
"""Alle Messwerte, die die Integration kennt.

Was der Menübaum einer Anlage nicht hergibt, bekommt keine Entität,
wenn fehlende Werte ausgeblendet sind, siehe CONF_FEHLENDE_AUSBLENDEN.
Sonst wird es trotzdem als Entität mit "-" angelegt - außer bei
"nur_wenn_vorhanden": Das gibt es nur an manchen Anlagen desselben
Aufbaus, etwa die Ladepumpe eines dezentral geladenen Puffers, und ein
dauerhaftes "-" wäre dort bloß Ballast.

"zustaende" übersetzt den Klartext der Anlage in feste Zustände, die
Home Assistant in der Sprache der Oberfläche zeigt - aus "Ein" wird so
"heizzeit", auf Deutsch angezeigt als "Tag".

"ab_werk_aus": Die Entität gibt es, sie ist aber ausgeschaltet, bis der
Nutzer sie einschaltet - für Werte, von denen der Menübaum nicht verrät,
ob die Anlage sie wirklich führt.
"""

PUFFER_FUEHLER_MAX = 9
"""Mehr Fühler kennt PufferFlex nicht."""

PUFFER_FUEHLER_MINDEST = 3
"""So viele Fühler bekommt ein Puffer, wenn der Menübaum keine nennt.

PufferFlex hat immer mindestens drei (oben, Mitte, unten).
"""


def puffer_fuehler_info(index, is_last, komponente="puffer"):
    """Baut den Info-Eintrag (Name/Icon/Klassen) für einen Puffer-Fühler."""
    zusatz = PUFFER_SPEICHER[komponente]
    if index == 1:
        position = "oben"
    elif is_last:
        position = "unten"
    else:
        position = None
    return {
        "name": f"Puffer{zusatz} Fühler {index}",
        "translation_key": f"{komponente}_fuehler_{index}",
        "component": komponente,
        "position": position,
        "icon": "mdi:thermometer-lines",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
        "default_unit": "°C",
    }


FUB_ROLE_DEFAULT_NAMES = {
    "kessel": ["Kessel"],
    "twin": ["Twin"],
    "sys": ["Sys"],
    "pufferflex": ["PufferFlex", "Puffer"],
    **{
        f"pufferflex{nummer}": [
            f"PufferFlex {nummer}", f"PufferFlex{nummer}", f"Puffer {nummer}", f"Puffer{nummer}"
        ]
        for nummer in range(2, PUFFER_ANZAHL + 1)
    },
    "fwm": ["FWM", "WW"],
    **{
        f"fwm{nummer}": [f"FWM {nummer}", f"FWM{nummer}", f"WW {nummer}", f"WW{nummer}"]
        for nummer in range(2, WARMWASSER_ANZAHL + 1)
    },
    "hk": ["HK", "HK1", "HK 1"],
    **{f"hk{nummer}": [f"HK{nummer}", f"HK {nummer}"] for nummer in range(2, HEIZKREIS_ANZAHL + 1)},
    "lager": ["Lager"],
    "solar": ["Solar"],
    "pvm": ["PVM"],
    "partikelabscheider": ["Part.-Absch.", "Partikelabscheider"],
    "brennwert": ["Brennwert-WT", "Brennwertwärmetauscher"],
    "brenner": ["Brenner"],
    "fremdwaerme": ["F.Wärme", "Fremdwärme", "Fremdw", "Ofen"],
    "fernleitung": ["Fernl", "Fernleitung"],
    **{
        f"fernleitung{nummer}": [
            f"Fernl {nummer}", f"Fernl{nummer}", f"Fernleitung {nummer}", f"Fernleitung{nummer}"
        ]
        for nummer in range(2, FERNLEITUNG_ANZAHL + 1)
    },
    **{
        komponente: [f"Externe Anforderung{zusatz}", f"Ext. Anforderung{zusatz}"]
        for komponente, zusatz in EXTERNE_ANFORDERUNGEN.items()
    },
}


def normalize_components(components):
    """Bringt eine Komponentenauswahl in eine gültige, feste Reihenfolge.

    Der Kessel ist nicht abwählbar, und die Reihenfolge bestimmt später die
    Anordnung der Kacheln im Dashboard - deshalb wird hier nicht die
    Eingabereihenfolge des Nutzers übernommen, sondern die aus COMPONENTS.
    """
    gewaehlt = set(components or [])
    gewaehlt |= {key for key, info in COMPONENTS.items() if info.get("required")}
    return [key for key in COMPONENTS if key in gewaehlt]


def components_from_config(config):
    """Ermittelt die Komponenten eines Config Entry.

    Einträge, die vor der Umstellung auf Komponenten angelegt wurden,
    tragen noch ein festes Anlagenschema - das wird hier übersetzt.
    """
    if config.get(CONF_COMPONENTS):
        return normalize_components(config[CONF_COMPONENTS])
    schema = config.get(CONF_SCHEMA)
    if schema in LEGACY_SCHEMA_COMPONENTS:
        return normalize_components(LEGACY_SCHEMA_COMPONENTS[schema])
    return normalize_components(DEFAULT_COMPONENTS)


def fub_roles_for_components(components):
    """Alle Funktionsblock-Rollen, die für diese Komponenten gebraucht werden."""
    rollen = []
    for key in normalize_components(components):
        for rolle in COMPONENTS[key]["roles"]:
            if rolle not in rollen:
                rollen.append(rolle)
    return rollen


GEAENDERT = f"{DOMAIN}_uebersicht_geaendert"
"""Das Signal, auf das hin jede offene Karte neu nachfragt, siehe _ws_aenderungen."""
