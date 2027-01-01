"""Koordiniert das regelmäßige Auslesen der ETA-Anlage."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import ChildDeviceInfo, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ETAApiClient, ETAApiError, ETAError, ETANotFoundError, ETAValue
from .bloecke import eigener_name
from .const import (
    BETRIEBSART_AUS,
    BETRIEBSART_BIS,
    BETRIEBSART_TASTEN,
    COMPONENTS,
    CONF_FREMDERZEUGER_NAME,
    CONF_FREMDERZEUGER_SCHWELLE,
    CONF_HACKGUT_EINHEIT,
    CONF_HACKGUT_KORREKTUR,
    CONF_HACKGUT_KORREKTUR_M3,
    CONF_LAGER_MAXIMUM,
    CONF_LIEFERUNGEN,
    CONF_PC_ERKANNT,
    CONF_PELLET_PREIS,
    CONF_RAUM_SOLL_ABGELEHNT,
    DEFAULT_FREMDERZEUGER_NAME,
    DEFAULT_HACKGUT_KORREKTUR,
    HACKGUT_EINHEITEN,
    HACKGUT_GESAMT,
    HACKGUT_KG,
    HACKGUT_M3,
    DOMAIN,
    ECHTZEIT_PAUSE,
    EXTERNE_ANFORDERUNGEN,
    GEAENDERT,
    GROSSE_PELLETKESSEL,
    HACKGUT_FOERDERT,
    HACKGUT_KWH_PER_KG,
    HACKGUT_NACHLAUF,
    HEIZKREISE,
    HEIZKREIS_NAMEN,
    HEIZKURVE_ZAHLEN,
    KESSELNUMMERN,
    KESSEL_GESPERRT_AUSGESCHALTET,
    KESSEL_GESPERRT_WARTET,
    KESSEL_GESPERRT_WAR_AUS,
    KESSEL_TASTE,
    KOMBI_GRENZEN,
    LAGER_VORRAT_ZAHL,
    MAX_LIEFERUNGEN,
    PARTIKEL_BEIWERTE,
    PC_AB_KG,
    PC_AB_KW,
    PUFFER_FUEHLER_MINDEST,
    PUFFER_SPEICHER,
    RAEUME,
    RAUM_HEIZKREIS,
    SELECTS,
    SENSORS,
    SPERRE_GEMERKT,
    STUECKHOLZ_ENTASCHEN,
    SWITCHES,
    THERMOSTATE,
    UNBENUTZT,
    VERBRAUCHSKORREKTUR_ZAHL,
    WAHLWEISE,
    WARMWASSER_GRENZEN,
    WARMWASSER_SPEICHER,
    WOCHENTAGE,
    ZAHLEN,
    ZEITFENSTER_JE_TAG,
    absenkwert_schluessel,
    normalize_components,
    puffer_fuehler_info,
    puffer_volumen_schluessel,
    puffer_volumen_zahl,
    zeitfenster_schluessel,
)
from . import logbuch
from . import weitere_werte as weitere
from . import zuordnung
from .entitaets_ids import Ids
from .geraete import geraet_des_teils, geraetename
from .pumpen import ein_oder_aus
from .quittierung import Quittierungen
from .repairs import async_check_components
from .uri_discovery import HACKGUT_VOLUMEN, HEIZKURVE_TEILE, TWIN_PLAN, async_discover_uris

_LOGGER = logging.getLogger(__name__)

VERALTET_AB = 2
"""So viele Abfragen darf ein Wert am Stück ausbleiben.

Danach gilt der Sensor als nicht erreichbar, statt weiter den letzten
bekannten Wert zu zeigen.
"""

FEHLER_ABSTAND = 10
"""Bei kürzerem Abfrageintervall wird die Störungsliste nur alle so viele Sekunden gelesen.

Sie ist eine eigene Anfrage. Bei einem Intervall von einer Sekunde
müsste die Anlage sonst doppelt so oft antworten, ohne dass eine Störung
dadurch früher auffiele.
"""

SCHNELL_PLATTFORMEN = ("switch", "button", "select", "climate")
"""Was sich schalten oder stellen lässt, gehört zur schnellen Gruppe."""

SCHNELL_WARMWASSER = ("warmwasser", "durchfluss", "pufferpumpe_drehzahl", "zirkulationspumpe")
"""Von Frischwassermodul und Warmwasserspeicher gehört zur schnellen Gruppe nur, woran sich das Zapfen zeigt.

Dazu zählt die Warmwassertemperatur: Am Frischwassermodul steigt sie beim
Zapfen in Sekunden.
"""

SCHNELL_PAUSE = 12
"""So viele Takte ruht die schnelle Gruppe, nachdem ihr Variablensatz gescheitert ist.

Scheitert er wieder, verdoppelt sich die Pause jedes Mal, bis zum
SCHNELL_PAUSE_HOECHSTENS-Fachen - eine Anlage ohne Variablensätze wird so
kaum noch gefragt.
"""

SCHNELL_PAUSE_HOECHSTENS = 32


def _gleich(alt: ETAValue | None, neu: ETAValue) -> bool:
    """Meldet die Anlage denselben Wert wie zuvor?"""
    return alt is not None and (alt.value, alt.text, alt.unit, alt.is_text) == (
        neu.value,
        neu.text,
        neu.unit,
        neu.is_text,
    )


VARSET_WARTEZYKLEN = 10
"""Nach so vielen Abfragen wird ein gescheiterter Variablensatz neu angelegt.

Scheitert das Anlegen - die Anlage startet gerade neu, das Netz hakt oder
sie kennt gar keine Variablensätze -, wird so lange einzeln gelesen. Ohne
neuen Versuch bliebe es dabei bis zum nächsten Neustart von Home
Assistant, mit einer Anfrage je Messwert statt einer für alle.
"""

FRISCHWASSERMODUL = ("1023", "1053")
"""Die Nummern im Block eines Frischwassermoduls, ohne ihre letzte Ziffer, siehe bloecke.NUMMERN."""

AUS_BEGRIFFE = {"aus", "off", "0", "nein", "no", "ausgeschaltet"}
"""Zustandsnamen, die eine ausgeschaltete Funktion bezeichnen.

Am Rohwert ist nicht ablesbar, welcher der beiden Zustände "aus" ist;
ausgewertet wird deshalb der Klartext.
"""

type ETAConfigEntry = ConfigEntry["ETADataUpdateCoordinator"]
"""Config Entry, der seinen Koordinator in runtime_data trägt."""


BLEIBT_OHNE_ADRESSE = frozenset({"lager_maximum"})
"""Messwerte, deren Sensor auch ohne Adresse entsteht, selbst wenn fehlende Werte ausgeblendet sind.

Das Fassungsvermögen des Pelletlagers kann aus Home Assistant stammen,
siehe sensor.ETALagerMaximumSensor.
"""


def build_sensor_defs(
    discovered_uris, puffer_fuehler_indices, components, fehlende_ausblenden: bool = False, raeume=()
):
    """Stellt zusammen, welche Sensoren diese Anlage hat und unter welcher URI.

    Jede URI stammt aus dem Menübaum dieser Anlage; feste Adressen gibt es
    nicht. Was der Menübaum nicht hergibt, bekommt mit fehlende_ausblenden
    keine Entität. Ohne bekommt es trotzdem eine, nur ohne URI - sie zeigt
    dann dauerhaft "-", siehe CONF_FEHLENDE_AUSBLENDEN. Ausgenommen ist,
    was als "nur_wenn_vorhanden" markiert ist: Das entsteht in jedem Fall
    nur mit URI. Umgekehrt bleibt, was in BLEIBT_OHNE_ADRESSE steht. Für
    nicht ausgewählte Komponenten entsteht nichts. raeume sind die Räume
    einer Einzelraumregelung, die die Anlage führt.

    Das Gesamtvolumen eines Puffers wird mitgelesen, bekommt aber keinen
    Sensor: Es steht im Zahlenfeld "Puffervolumen", daher der Vermerk
    "platform": "number". Ebenso Soll und Maximum der Leistung am
    Partikelabscheider: Sie stehen als Attribute an seinen Sensoren der
    Leistung, Vermerk "platform": "attribut", siehe PARTIKEL_BEIWERTE.
    Die Heizkurve eines Heizkreises - Vorlauf bei -10 °C und +10 °C, die
    Vorlauf Absenkung, die Heizgrenzen - ebenso: Sie steht in der Karte und, wo sie sich stellen lässt,
    in Zahlenfeldern, Vermerk "platform": "heizkurve", siehe
    uri_discovery.HEIZKURVE_TEILE. Auch die Verbrauchskorrektur des
    Pelletkessels steht nur im Zahlenfeld.
    """
    aktiv = {*normalize_components(components), *raeume}
    sensor_defs = {
        key: {**info, "uri": discovered_uris.get(key)}
        for key, info in SENSORS.items()
        if info["component"] in aktiv
        and (not info.get("nur_hackgut") or "kessel_austragung" in discovered_uris)
        and (
            discovered_uris.get(key)
            or key in BLEIBT_OHNE_ADRESSE
            or (not fehlende_ausblenden and not info.get("nur_wenn_vorhanden"))
        )
    }

    for komponente in PUFFER_SPEICHER:
        if komponente not in aktiv:
            continue
        praefix = f"{komponente}_fuehler_"
        indices = sorted(
            int(key.removeprefix(praefix))
            for key in discovered_uris
            if key.startswith(praefix)
        )
        if komponente == "puffer" and puffer_fuehler_indices:
            indices = puffer_fuehler_indices
        indices = indices or list(range(1, PUFFER_FUEHLER_MINDEST + 1))
        last_index = indices[-1]
        for index in indices:
            key = f"{praefix}{index}"
            uri = discovered_uris.get(key)
            if fehlende_ausblenden and not uri:
                continue
            sensor_defs[key] = {
                **puffer_fuehler_info(index, index == last_index, komponente),
                "uri": uri,
            }
        volumen = discovered_uris.get(f"{komponente}_volumen")
        if volumen:
            sensor_defs[f"{komponente}_volumen"] = {
                "component": komponente,
                "name": ZAHLEN[puffer_volumen_zahl(komponente)]["name"],
                "translation_key": puffer_volumen_zahl(komponente),
                "uri": volumen,
                "default_unit": "L",
                "platform": "number",
            }

    if "kessel" in aktiv and discovered_uris.get("kessel_verbrauchskorrektur"):
        sensor_defs["kessel_verbrauchskorrektur"] = {
            "component": "kessel",
            "name": ZAHLEN[VERBRAUCHSKORREKTUR_ZAHL]["name"],
            "translation_key": VERBRAUCHSKORREKTUR_ZAHL,
            "uri": discovered_uris["kessel_verbrauchskorrektur"],
            "platform": "number",
        }

    for heizkreis, definition in THERMOSTATE.items():
        if heizkreis not in aktiv:
            continue
        for teil in HEIZKURVE_TEILE:
            key = f"{definition['praefix']}_{teil}"
            if discovered_uris.get(key):
                sensor_defs[key] = {
                    "component": heizkreis,
                    "name": key,
                    "translation_key": key,
                    "uri": discovered_uris[key],
                    "default_unit": (
                        HEIZKURVE_ZAHLEN[teil][3] if teil in HEIZKURVE_ZAHLEN else "°C"
                    ),
                    "platform": "heizkurve",
                }

    if "partikelabscheider" in aktiv:
        for art in PARTIKEL_BEIWERTE:
            key = f"partikelabscheider_{art}"
            if discovered_uris.get(key):
                sensor_defs[key] = {
                    "component": "partikelabscheider",
                    "name": f"Partikelabscheider {art}",
                    "translation_key": key,
                    "uri": discovered_uris[key],
                    "platform": "attribut",
                }

    return sensor_defs


def _angaben_der_anlage(info: dict) -> dict | None:
    """Einheit, Schrittweite und Grenzen einer Zahl, so wie /user/varinfo sie nennt - None ohne Grenzen.

    Geschrieben wird ganzzahlig im Rohwert. Die Schrittweite ist deshalb
    nie feiner als die Skalierung und nie feiner als die Nachkommastellen
    am Display.
    """
    skala, unten, oben = info.get("scale") or 1.0, info.get("min_roh"), info.get("max_roh")
    if unten is None or oben is None or unten >= oben:
        return None
    stellen = info.get("stellen")
    return {
        "einheit": info.get("unit") or None,
        "schritt": max(1 / skala, 0.0 if stellen is None else 10**-stellen),
        "grenzen": (unten / skala, oben / skala),
    }


LAUFZEIT_IN_SEKUNDEN = {"": 1, "s": 1, "min": 60, "h": 3600}
"""Womit eine Laufzeit der Anlage malgenommen wird, damit Sekunden daraus werden, je nach ihrer Einheit.

Gemeldete Anlagen nennen Laufzeiten ohne Einheit in Sekunden, wie die
Volllaststunden. Eine unbekannte Einheit zählt nicht.
"""


def _sekunden(wert: ETAValue | None) -> float | None:
    """Eine Laufzeit der Anlage in Sekunden, oder None ohne gültigen Wert."""
    if wert is None or wert.is_text or wert.value is None:
        return None
    faktor = LAUFZEIT_IN_SEKUNDEN.get((wert.unit or "").strip().casefold())
    try:
        return None if faktor is None else float(wert.value) * faktor
    except (TypeError, ValueError):
        return None


def _foerdert(wert: ETAValue | None) -> bool:
    """Sagt dieser Zustand von Austragung oder Stoker, dass sie gerade fördern?"""
    if wert is None:
        return False
    if wert.is_text:
        return wert.text.strip() in HACKGUT_FOERDERT
    return (wert.value or 0) > 0


def puffer_fuehler_schluessel(sensor_defs, komponente="puffer"):
    """Die Fühler eines Puffers, oben zuerst."""
    praefix = f"{komponente}_fuehler_"
    return sorted(
        (key for key in sensor_defs if key.startswith(praefix)),
        key=lambda key: int(key.removeprefix(praefix)),
    )


KEINE_ANTWORT = "keine verwertbare Antwort auf /user/varinfo"
"""Die Anlage hat nicht geantwortet, nicht verständlich, oder kennt /user/varinfo nicht."""

NACHPRUEFEN_ABSTAND = 60
"""So viele Sekunden mindestens zwischen zwei Nachprüfungen der Zeitprogramme."""

NACHPRUEFEN_HOECHSTENS = 5
"""So oft wird nach dem Start höchstens nachgeprüft.

Kennt eine ältere Anlage /user/varinfo gar nicht, fehlt die Antwort jedes
Mal - ohne Grenze fragte die Karte dann bei jedem Öffnen von Neuem.
"""

VORRAT_UEBERNAHME = 120
"""So viele Sekunden nach dem Schreiben kann die Anlage noch den alten Vorrat melden."""


def _zeitfenster_befund(info: dict | None) -> str:
    """Was die Anlage über ein Zeitfenster meldet, kurz - für Protokoll und Diagnose."""
    if info is None:
        return KEINE_ANTWORT
    grenzen = "erkannt" if info.get("zeitfenster") else "nicht erkannt"
    return (
        f"Typ {info.get('type')}, beschreibbar {'ja' if info.get('writable') else 'nein'}, "
        f"Grenzen {grenzen}"
    )


class ETADataUpdateCoordinator(DataUpdateCoordinator[dict[str, ETAValue]]):
    """Liest alle bekannten Messwerte der Anlage in einem Rutsch aus."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ETAConfigEntry,
        client: ETAApiClient,
        scan_interval: int,
        components: list[str],
        pellet_kwh_per_kg: float,
        enable_errors: bool = True,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.components = normalize_components(components)
        self.pellet_kwh_per_kg = pellet_kwh_per_kg
        self.pellet_preis = 0.0
        self.hackgut_korrektur = DEFAULT_HACKGUT_KORREKTUR
        self.hackgut_korrektur_m3 = DEFAULT_HACKGUT_KORREKTUR
        self.hackgut_einheit = HACKGUT_KG
        """Was unter const.CONF_HACKGUT_EINHEIT gewählt ist. Ob es auch gilt, sagt hackgut_in_m3."""
        self.hackgut_echtzeit = False
        self._austragung_liest = False
        self._austragung_pause = 0
        self._hackgut_gefoerdert: float | None = None
        self.lager_maximum_eingetragen = 0.0
        self.kessel_sperre = False
        self.gesperrte_tasten: tuple[str, ...] = (KESSEL_TASTE,)
        self.kesselsperre = None
        self.fremderzeuger = None
        self._vorrat_geschrieben: tuple[float, float, float] | None = None
        """Der zuletzt geschriebene Vorrat: neuer Wert, Wert davor, Zeitpunkt nach time.monotonic()."""
        self._lieferung_schloss = asyncio.Lock()
        self.prognose = None
        self.saison = None
        """Der Heizsaison-Rückblick, siehe saison.py - nur mit Recorder und Gesamtverbrauch."""
        self.mit_prognose = True
        self.mit_zeitraeumen = True
        self.puffer_volumen_eingetragen: dict[str, float] = {}
        self.enable_errors = enable_errors
        self.fehlende_ausblenden = False
        """Ob Messwerte, die die Anlage nicht führt, keinen Sensor bekommen, siehe CONF_FEHLENDE_AUSBLENDEN."""
        self.zuordnungen: dict[str, str] = {}
        """Je Messwert die Adresse, die der Nutzer ihm von Hand zugeordnet hat, siehe zuordnung.py."""
        self.sensor_defs: dict[str, dict] = {}
        self.discovered_uris: dict[str, str] = {}
        self.ueber_kennung: set[str] = set()
        self.von_hand: set[str] = set()
        self.ersatzwerte: set[str] = set()
        """Die Messwerte, deren Adresse aus einer Zuordnung von Hand stammt."""
        self.zuordnungen_verworfen: dict[str, str] = {}
        """Zuordnungen von Hand, deren Eintrag beim Laden nicht mehr zum Messwert passte."""
        self.fub_namen: dict[str, str] = {}
        self.merkmale: dict[str, list[str]] = {}
        """Woran sich die Bauart des Kessels zeigt, siehe uri_discovery._merkmale_des_kessels und kesselbauart."""
        self.kessel_ist_pc: bool | None = None
        """Ob ein Pelletkessel ein PC ist, None heißt unbekannt, siehe _pelletkessel_pruefen."""
        self.kessel_ganz_grau = False
        """Ob PU oder PC noch so aussehen wie vor 2016, siehe _pelletkessel_pruefen."""
        self.thermostat_defs: dict[str, dict] = {}
        self.zeitprogramm_defs: dict[str, dict[tuple[str, int], dict]] = {}
        """Je Heizkreis mit beschreibbarem Zeitprogramm seine 21 Zeitfenster, siehe zeitplan.py."""
        self.zeitplan_abgleiche: dict[str, object] = {}
        """Je Heizkreis mit gewähltem Zeitplan sein Abgleich - für die Diagnose."""
        self.zeitprogramm_sperre = asyncio.Lock()
        """Damit zwei Dashboards nicht gleichzeitig ins Zeitprogramm schreiben."""
        self.zeitprogramm_pruefung: dict[str, dict] = {}
        """Je Heizkreis, dessen Zeitprogramm nicht beschreibbar erkannt wurde, der Grund - für die Diagnose."""
        self._zuletzt_nachgeprueft = float("-inf")
        self._nachpruefungen = 0
        self._nachpruef_sperre = asyncio.Lock()
        self.absenkung_pruefung: dict[str, dict] = {}
        """Je Heizkreis, dessen Wert außerhalb der Zeitfenster nicht beschreibbar erkannt wurde, der Grund."""
        self.bei_neuem_zeitprogramm = None
        """Wird ein Heizkreis erst nachträglich beschreibbar, startet das seinen Zeitplan-Abgleich."""
        self._erstpruefung: asyncio.Task | None = None
        """Die erste Prüfung der Zeitprogramme, die nach dem Laden im Hintergrund läuft."""
        self.zeitprogramm_absenkung: dict[str, dict[str, dict]] = {}
        """Je Heizkreis mit beschreibbarem Zeitprogramm je Tag der Wert außerhalb der Zeitfenster."""
        self.zeitprogramm_namen: dict[str, dict] = {}
        """Lade- und Bereitschaftszeiten im Menübaum: Präfix -> Komponente und Weg dorthin."""
        self.betriebsart_auswahl: dict[str, object] = {}
        """Die Betriebsart-Auswahlen je Schlüssel - der Thermostat stellt über sie um."""
        self.components_without_data: list[str] = []
        self.api_version: str | None = None
        self.errors: list[ETAError] = []
        self.hinweise: list[ETAError] = []
        """Meldungen, die keine Störung sind, siehe api.KEINE_STOERUNG."""
        self.quittiert: list[ETAError] = []
        """Störungen, die an der Heizung anstehen und nur in Home Assistant quittiert sind."""
        self.quittierungen = Quittierungen(hass, entry.entry_id)
        self.switch_defs: dict[str, dict] = {}
        self.select_defs: dict[str, dict] = {}
        self.zahl_defs: dict[str, dict] = {}
        """Je einstellbarer Zahl ihr Objekt, ihre Skalierung und ihre Grenzen, siehe ZAHLEN."""
        self.entaschen_def: dict | None = None
        self.stueckholz_entaschen_def: dict | None = None
        """Die Entaschentaste des Stückholzteils an einem SH TWIN, siehe _entaschen_pruefen."""
        self.pelletteil_def: dict | None = None
        self.raum_defs: dict[str, dict] = {}
        self.aschebox = None
        self.fehlzyklen: dict[str, int] = {}
        self.feste_ids: Ids = {}
        self._varset_name = f"ha{entry.entry_id}"[:32]
        self._varset_bereit = False
        self._varset_bewaehrt = False
        self._varset_wartezyklen = 0
        self._varset_gelesen: dict[str, ETAValue] | None = None
        """Was _varset_vorhanden eben gelesen hat - für die Abfrage direkt danach."""
        self.schnell_intervall = 0
        """Sekunden zwischen zwei Abfragen der schnellen Gruppe, 0 = keine."""
        self.volle_abfrage = True
        """False, solange nur die schnelle Gruppe ihre neuen Werte weitergibt.

        Wer Abfragen zählt - die Vorwegnahme nach dem Schalten, der
        Aschebox-Plan -, zählt nur die vollen.
        """
        self._lese_sperre = asyncio.Lock()
        """Volle und schnelle Abfrage lesen nie gleichzeitig.

        So kommen die Werte in der Reihenfolge an, in der sie gelesen
        wurden, und ein älterer überschreibt keinen neueren.
        """
        self.weitere_werte: dict[str, dict] = {}
        """Die frei gewählten Werte nach Schlüssel, siehe weitere_werte.py."""
        self.weitere_je_abfrage = weitere.JE_ABFRAGE
        """So viele weitere Werte liest eine Abfrage höchstens."""
        self.weitere_intervall = float(weitere.INTERVALL_GRENZEN[0])
        """Sekunden zwischen zwei Abfragen der weiteren Werte."""
        self._weitere_portionen: list[dict[str, str]] = []
        self._weitere_dran = 0
        """Welche Portion der weiteren Werte als nächste gelesen wird."""
        self._weitere_gelesen: set[int] = set()
        """Die Portionen, die seit dem Start schon einmal gelesen wurden."""
        self._weitere_saetze: set[int] = set()
        """Die Portionen, deren Variablensatz auf der Anlage steht."""
        self._weitere_beendet = False
        self._schnell_name = f"hs{entry.entry_id}"[:32]
        self._schnell_uris: set[str] | None = None
        """Die Werte, mit denen der Variablensatz der schnellen Gruppe auf der Anlage steht."""
        self._schnell_pause = 0
        self._schnell_fehlschlaege = 0
        self._schnell_beendet = False
        self._fehler_gelesen = float("-inf")
        self._fehler_bekannt = False
        """Ob die Fehlerliste schon einmal gelesen ist. Erst danach trägt
        das Logbuch Beginn und Ende von Störungen ein - sonst stünde jede
        anstehende Störung nach jedem Neustart als neu darin."""

        self.geraet_id: str | None = None
        """Die Kennung des Hauptgeräts im Geräteregister, siehe geraet."""
        self._geraetedaten: dict[str, Any] = dict(
            identifiers={(DOMAIN, entry.entry_id)},
            name="ETA Heizung",
            manufacturer="ETA",
            model=None,
            configuration_url=client.base_url,
        )

    def geraetedaten(self) -> dict[str, Any]:
        """Die Daten des Hauptgeräts samt gemeldeter Webservice-Version, als Wörterbuch.

        Fertige Gerätedaten wie ein Wörterbuch zu lesen, kündigt Home
        Assistant 2026.12 ab und stellt es mit 2027.12 ein. Deshalb liegen
        die Grunddaten als einfaches Wörterbuch bereit und werden erst in
        device_info zu Gerätedaten.
        """
        daten = dict(self._geraetedaten)
        if self.api_version:
            daten["sw_version"] = f"Webservices {self.api_version}"
        return daten

    @property
    def device_info(self) -> DeviceInfo:
        """Das Hauptgerät "ETA Heizung", siehe geraetedaten."""
        return DeviceInfo(**self.geraetedaten())

    def geraet(self, teil: str | None) -> DeviceInfo | ChildDeviceInfo:
        """Das Gerät einer Entität: das Untergerät ihres Teils oder das Hauptgerät.

        Siehe geraete.py. Ohne Teil, ohne angelegtes Hauptgerät (geraet_id)
        oder wenn das Teil nicht gewählt ist, das Hauptgerät. Der
        Fremderzeuger heißt, wie der Nutzer ihn genannt hat, Heizkreise und
        externe Anforderungen wie am Display, siehe name_am_display; die
        übrigen Teile tragen übersetzte Namen.
        """
        if teil is None or self.geraet_id is None:
            return self.device_info
        teil = geraet_des_teils(teil)
        if teil not in self.components and teil not in self.raeume:
            return self.device_info
        kennung = {(DOMAIN, f"{self.config_entry.entry_id}_{teil}")}
        if teil == "fremderzeuger":
            einstellungen = {**self.config_entry.data, **self.config_entry.options}
            return ChildDeviceInfo(
                identifiers=kennung,
                name=einstellungen.get(CONF_FREMDERZEUGER_NAME) or DEFAULT_FREMDERZEUGER_NAME,
                parent_device_id=self.geraet_id,
            )
        if name := self.name_am_display(teil):
            return ChildDeviceInfo(
                identifiers=kennung, name=name, parent_device_id=self.geraet_id
            )
        schluessel, platzhalter = geraetename(
            teil, teil in WARMWASSER_SPEICHER and self.frischwassermodul(teil)
        )
        return ChildDeviceInfo(
            identifiers=kennung,
            parent_device_id=self.geraet_id,
            translation_key=schluessel,
            translation_placeholders=platzhalter,
        )

    def sensor_status(self, key: str) -> str:
        """Sagt, warum ein Sensor gerade keinen frischen Wert hat.

        "nicht_vorhanden": stand schon beim Einrichten nicht im Menübaum.
        "nicht_erreichbar": vorhanden, kam zuletzt aber nicht an.
        "kein_messwert": kam an, die Anlage zeigt aber nur Striche oder
        "xxx" - etwa bei einem Fühler mit Unterbrechung.
        """
        info = self.sensor_defs.get(key) or self.weitere_werte.get(key)
        if info is None or not info.get("uri"):
            return "nicht_vorhanden"
        if self.fehlzyklen.get(key, 0) >= VERALTET_AB:
            return "nicht_erreichbar"
        wert = (self.data or {}).get(key)
        if wert is not None and not wert.is_text and wert.value is None:
            return "kein_messwert"
        return "ok"

    @property
    def abfragbare_uris(self) -> dict[str, str]:
        """Alle Messwerte, zu denen eine URI bekannt ist."""
        return {
            key: info["uri"]
            for key, info in self.sensor_defs.items()
            if info.get("uri")
        }

    @property
    def schnelle_uris(self) -> dict[str, str]:
        """Die schnelle Gruppe: das Wenige, das ein Dashboard ohne Verzug zeigen soll.

        Alles, was sich schalten oder stellen lässt - Kessel ein/aus,
        Entaschen, die Tasten der Heizkreise, Raum Soll -, dazu als deren
        Wirkung der Kessel-Zustand und die Raumtemperatur. Vom
        Frischwassermodul nur, woran sich das Zapfen zeigt:
        Warmwassertemperatur, Durchfluss, Drehzahl der Pufferpumpe und
        Zirkulationspumpe. Am Hackgutkessel Austragung und Stoker, die nur
        für Sekunden laufen - aber nur, wenn die Heizung ihre Anforderung
        nicht in Prozent nennt. Dazu die frei gewählten Werte, die der Nutzer
        ausdrücklich schnell lesen lässt, siehe weitere_werte.py.
        """
        return self._schnelle_feste_uris | {
            key: eintrag["uri"]
            for key, eintrag in self.weitere_werte.items()
            if eintrag.get("schnell")
        }

    @property
    def _schnelle_feste_uris(self) -> dict[str, str]:
        """Der feste Teil der schnellen Gruppe, siehe schnelle_uris."""
        ohne_prozent = self.hackgut_anforderung is None
        hackgut = ("hackgut_austragung", "hackgut_stoker") if ohne_prozent else ()
        return {
            key: info["uri"]
            for key, info in self.sensor_defs.items()
            if info.get("uri")
            and (
                info.get("platform") in SCHNELL_PLATTFORMEN
                or (
                    info.get("component") in WARMWASSER_SPEICHER
                    and key.partition("_")[2] in SCHNELL_WARMWASSER
                )
                or key in ("kessel_zustand", *hackgut)
                or (info.get("component") in HEIZKREISE and key.endswith("_raum"))
            )
        }

    async def async_schnell_lesen(self) -> None:
        """Liest die schnelle Gruppe und gibt geänderte Werte weiter.

        Mit einer Anfrage über einen eigenen kleinen Variablensatz. Läuft
        gerade die volle Abfrage oder noch die vorige schnelle, fällt der
        Takt aus. Scheitert der Variablensatz, ruht die Gruppe
        SCHNELL_PAUSE Takte - die volle Abfrage liest dieselben Werte
        weiter. Die Zähler für ausbleibende Werte führt nur sie.

        Ist die Anlage nicht erreichbar, ruht die Gruppe ganz: Jeder
        Versuch hielte die volle Abfrage auf, bis er am Zeitlimit
        scheitert. Erst wenn die volle Abfrage wieder gelingt, geht es
        weiter, und zwar sofort: Eine Pause, die der Ausfall ausgelöst
        hat, verfällt. Kennt die Anlage den Variablensatz dann nicht mehr
        - sie hält ihn nur im Arbeitsspeicher und wurde neu gestartet -,
        wird er im selben Takt neu angelegt.
        """
        if self.data is None or self._schnell_beendet or self._lese_sperre.locked():
            return
        if not self.last_update_success:
            self._schnell_pause = 0
            self._schnell_fehlschlaege = 0
            return
        uris = self.schnelle_uris
        if not uris:
            return
        if self._schnell_pause > 0:
            self._schnell_pause -= 1
            return
        async with self._lese_sperre:
            try:
                if self._schnell_uris != set(uris.values()):
                    await self._schnell_anlegen(uris)
                try:
                    nach_uri = await self.client.async_get_varset(self._schnell_name)
                except ETANotFoundError:
                    await self._schnell_anlegen(uris)
                    nach_uri = await self.client.async_get_varset(self._schnell_name)
            except ETAApiError as err:
                nach_uri = {}
                _LOGGER.debug("ETA: schnelle Gruppe nicht lesbar: %s", err)
        gelesen = {key: nach_uri[uri] for key, uri in uris.items() if uri in nach_uri}
        self._foerdern_merken(gelesen)
        if not gelesen:
            self._schnell_uris = None
            self._schnell_pause = SCHNELL_PAUSE * min(
                2**self._schnell_fehlschlaege, SCHNELL_PAUSE_HOECHSTENS
            )
            self._schnell_fehlschlaege += 1
            return
        self._schnell_fehlschlaege = 0
        self._schnell_uebernehmen(gelesen)

    async def async_austragung_lesen(self) -> None:
        """Liest die Austragung des Hackgutkessels, für "Austragung in Echtzeit" jede Sekunde.

        Nur diesen einen Wert, damit es bei einer kleinen Anfrage je Takt
        bleibt. Ist die vorige noch nicht beantwortet, fällt der Takt aus.
        Antwortet die Heizung nicht, ruht das Lesen ECHTZEIT_PAUSE Takte;
        ist sie nicht erreichbar, bis die volle Abfrage wieder gelingt.
        """
        if (
            self.data is None
            or self._schnell_beendet
            or self._austragung_liest
            or not self.last_update_success
        ):
            return
        if self._austragung_pause > 0:
            self._austragung_pause -= 1
            return
        key = self._austragung
        self._austragung_liest = True
        try:
            gelesen = {key: await self.client.async_get_value(self.sensor_defs[key]["uri"])}
        except ETAApiError as err:
            _LOGGER.debug("ETA: Austragung nicht lesbar: %s", err)
            self._austragung_pause = ECHTZEIT_PAUSE
            return
        finally:
            self._austragung_liest = False
        self._foerdern_merken(gelesen)
        self._schnell_uebernehmen(gelesen)

    async def async_nachlesen(self, uris: dict[str, str], dazu: tuple[str, ...] = ()) -> bool:
        """Liest einzelne Werte sofort und gibt sie weiter, siehe switch.Gegenkontrolle.

        Gibt zurück, ob die Anlage zu allen geantwortet hat. Sonst wird
        nichts übernommen: Aus einem Teil der Tasten einer Betriebsart
        ergäbe sich eine falsche. dazu nennt Werte, die mitgelesen werden,
        soweit die Anlage sie führt und beantwortet.
        """
        if self.data is None or not self.last_update_success:
            return False
        mit = {key: self.sensor_defs[key]["uri"] for key in dazu if self.sensor_defs.get(key, {}).get("uri")}
        gelesen = await self.client.async_get_values({**mit, **uris})
        if not set(uris) <= set(gelesen) or self.data is None:
            return False
        self._schnell_uebernehmen(gelesen)
        return True

    @callback
    def _schnell_uebernehmen(self, gelesen: dict[str, ETAValue]) -> None:
        """Gibt weiter, was sich zwischen zwei vollen Abfragen geändert hat."""
        neu = {
            key: wert
            for key, wert in self._pumpen_umsetzen(gelesen).items()
            if not _gleich(self.data.get(key), wert)
        }
        if not neu:
            return
        self.data = {**self.data, **neu}
        self.volle_abfrage = False
        try:
            self.async_update_listeners()
        finally:
            self.volle_abfrage = True

    async def _schnell_anlegen(self, uris: dict[str, str]) -> None:
        """Legt den Variablensatz der schnellen Gruppe an.

        Steht er schon mit genau diesen Werten auf der Anlage - Home
        Assistant wurde neu gestartet, die Anlage nicht -, bleibt er.
        """
        gesucht = set(uris.values())
        try:
            vorhanden = set(await self.client.async_get_varset(self._schnell_name))
        except ETAApiError:
            vorhanden = set()
        if vorhanden != gesucht:
            await self.client.async_delete_varset(self._schnell_name)
            await self.client.async_create_varset(self._schnell_name, list(uris.values()))
            _LOGGER.debug(
                "ETA: Variablensatz %s für die schnelle Gruppe mit %d Werten angelegt",
                self._schnell_name,
                len(gesucht),
            )
        self._schnell_uris = gesucht

    async def _varset_anlegen(self) -> None:
        """Legt den Variablensatz für die Sammelabfrage an.

        Die Anlage hält Variablensätze nur im Arbeitsspeicher. Nach einem
        Neustart der Anlage sind sie weg, deshalb wird das hier bei Bedarf
        wiederholt. Startet nur Home Assistant neu, steht der Satz noch auf
        der Anlage: Enthält er genau die gesuchten Werte, wird er weiter
        benutzt - neu anlegen kostet eine Anfrage je Wert.
        """
        uris = list(self.abfragbare_uris.values())
        if not uris:
            return
        if await self._varset_vorhanden(uris):
            self._varset_bereit = True
            self._varset_bewaehrt = True
            _LOGGER.debug("ETA: Variablensatz %s weiter benutzt", self._varset_name)
            return
        try:
            await self.client.async_delete_varset(self._varset_name)
            await self.client.async_create_varset(self._varset_name, uris)
            self._varset_bereit = True
            self._varset_bewaehrt = False
            _LOGGER.debug(
                "ETA: Variablensatz %s mit %d Messwerten angelegt",
                self._varset_name,
                len(uris),
            )
        except ETAApiError as err:
            self._varset_bereit = False
            self._varset_wartezyklen = VARSET_WARTEZYKLEN
            _LOGGER.info(
                "ETA: Sammelabfrage nicht möglich, lese einzeln weiter: %s", err
            )

    async def _varset_vorhanden(self, uris: list[str]) -> bool:
        """Steht der Variablensatz mit genau diesen Werten schon auf der Anlage?

        Die dabei gelesenen Werte nimmt die nächste Abfrage, statt den Satz
        gleich noch einmal zu lesen.
        """
        try:
            vorhanden = await self.client.async_get_varset(self._varset_name)
        except ETAApiError:
            return False
        if set(vorhanden) != set(uris):
            return False
        self._varset_gelesen = vorhanden
        return True

    async def async_varset_aufraeumen(self) -> None:
        """Gibt die Variablensätze auf der Anlage wieder frei.

        Die schnelle Gruppe liest danach nicht mehr - sonst legte ein
        letzter Takt ihren Satz gleich wieder an.
        """
        self._schnell_beendet = True
        self._weitere_beendet = True
        if self._varset_bereit:
            await self.client.async_delete_varset(self._varset_name)
            self._varset_bereit = False
        if self._schnell_uris is not None:
            await self.client.async_delete_varset(self._schnell_name)
            self._schnell_uris = None
        for nummer in sorted(self._weitere_saetze):
            await self.client.async_delete_varset(self._weitere_name(nummer))
        self._weitere_saetze = set()

    async def _schalter_pruefen(self) -> None:
        """Prüft die gefundenen Schalt-Kandidaten an der Anlage nach.

        Ein Kandidat wird nur zum Schalter, wenn die Anlage ihn als
        beschreibbar meldet und genau zwei Zustände kennt. Erkannte
        Schalter kommen zusätzlich in die Sensordefinitionen, mit dem
        Vermerk "platform": "switch" - so wird ihr Zustand im selben
        Abfragezyklus mitgelesen.
        """
        aktiv = set(self.components)
        for key, definition in SWITCHES.items():
            if definition["component"] not in aktiv:
                continue
            uri = self.discovered_uris.get(key)
            if not uri:
                continue

            geprueft = await self._zweizustand_pruefen(key, uri)
            if geprueft is None:
                continue

            self.switch_defs[key] = {**definition, "uri": uri, **geprueft}
            self.sensor_defs[key] = {
                "component": definition["component"],
                "translation_key": definition["translation_key"],
                "icon": definition["icon"],
                "is_string": True,
                "uri": uri,
                "platform": "switch",
            }
            _LOGGER.info(
                "ETA: Schalter %s erkannt (%s -> %s / %s -> %s)",
                key,
                geprueft["ein_text"],
                geprueft["ein_roh"],
                geprueft["aus_text"],
                geprueft["aus_roh"],
            )

    async def _entaschen_pruefen(self) -> None:
        """Prüft die Entaschentaste des Kessels - wie einen Schalter.

        Wird sie bestätigt, entsteht der Knopf "Kessel entaschen". Ihr
        Zustand wird mitgelesen: Steht sie auf "Ein", ist die Entaschung
        vorgemerkt, siehe button.ETAEntaschenKnopf. Und der Aschebox-Plan
        stellt sie zurück, falls die Anlage das nicht selbst tut.

        Am SH TWIN ist es die Taste des Pelletteils. Sie entascht ihn ganz
        und reinigt auch den Wärmetauscher des Stückholzkessels. Die Taste
        dort reinigt nur diesen, sie bekommt einen eigenen Knopf. An einem SH, den man mit dem Hebel reinigt, fehlt
        die Taste am Display. Führen die Webservices sie trotzdem, bewirkt
        sie nichts, und es gibt keinen Knopf.
        """
        self.entaschen_def = await self._entaschentaste("kessel_entaschen")
        self.stueckholz_entaschen_def = await self._entaschentaste(STUECKHOLZ_ENTASCHEN)

    async def _entaschentaste(self, key: str) -> dict | None:
        """Eine einzelne Entaschentaste: ihre Adresse und Rohwerte, oder None."""
        uri = self.discovered_uris.get(key)
        if "kessel" not in self.components or not uri or self.reinigungshebel:
            return None
        geprueft = await self._zweizustand_pruefen(key, uri)
        if geprueft is None:
            return None
        self.sensor_defs[key] = {
            "component": "kessel",
            "translation_key": key,
            "icon": "mdi:delete-sweep",
            "is_string": True,
            "uri": uri,
            "platform": "button",
        }
        _LOGGER.info("ETA: Entaschentaste erkannt (%s)", uri)
        return {"uri": uri, **geprueft}

    async def _pelletteil_pruefen(self) -> None:
        """Bereitet am SH TWIN vor, was der Aschebox-Plan am Pelletteil braucht.

        Seine Ein/Aus-Taste ist ein Schalter wie die des Kessels, siehe
        _schalter_pruefen. Der Plan bedient sie auch, denn zum Leeren der
        Aschebox müssen beide Brenner aus sein, siehe aschebox.TwinPlan.
        Was er sonst am Pelletteil beobachtet, wird mitgelesen, Vermerk
        "platform": "plan".
        """
        self.pelletteil_def = self.switch_defs.get("twin_schalter")
        if self.pelletteil_def is None:
            return
        for key in TWIN_PLAN:
            if key in self.discovered_uris and key not in self.sensor_defs:
                self.sensor_defs[key] = {
                    "component": "twin",
                    "translation_key": key,
                    "icon": "mdi:fire",
                    "uri": self.discovered_uris[key],
                    "platform": "plan",
                }

    def _hackgut_volumen_pruefen(self) -> None:
        """Liest am Hackgutkessel mit, woraus sich die Kubikmeter errechnen, siehe hackgut_volumen.

        Nur, wenn die Anlage alle drei Werte führt. Entitäten entstehen
        daraus nicht, Vermerk "platform": "volumen".
        """
        if not self.hackgut or not all(key in self.discovered_uris for key in HACKGUT_VOLUMEN):
            return
        for key in HACKGUT_VOLUMEN:
            self.sensor_defs[key] = {
                "component": "kessel",
                "translation_key": key,
                "icon": "mdi:screw-lag",
                "uri": self.discovered_uris[key],
                "platform": "volumen",
            }

    async def _zweizustand_pruefen(self, key: str, uri: str) -> dict | None:
        """Prüft an der Anlage nach, ob sich eine Taste schalten lässt.

        Bedingung: beschreibbar, genau zwei Zustände, einer davon
        erkennbar "aus". Die Rohwerte stammen aus /user/varinfo. Bleibt die
        Antwort aus, wird einmal nachgefragt - sonst fehlten Schalter,
        Betriebsart oder der Aschebox-Plan bis zum nächsten Neustart, nur
        weil die Anlage einmal nicht geantwortet hat.
        """
        [info] = await self._varinfos([uri])
        if not info or not info.get("writable"):
            _LOGGER.debug("ETA: %s ist nicht beschreibbar", key)
            return None

        roh = info.get("raw_values") or {}
        if len(roh) != 2:
            _LOGGER.debug("ETA: %s hat %d Zustände statt zwei", key, len(roh))
            return None

        aus_text = next((t for t in roh if t.strip().casefold() in AUS_BEGRIFFE), None)
        if aus_text is None:
            _LOGGER.debug(
                "ETA: bei %s ist unklar, welcher Zustand 'aus' bedeutet (%s)",
                key,
                list(roh),
            )
            return None
        ein_text = next(t for t in roh if t != aus_text)
        return {
            "ein_text": ein_text,
            "ein_roh": roh[ein_text],
            "aus_text": aus_text,
            "aus_roh": roh[aus_text],
        }

    async def _betriebsarten_pruefen(self) -> None:
        """Baut je Heizkreis eine Auswahl aus seinen drei Tasten.

        Auto, Heizen und Absenken sind an der Anlage drei Tasten; der
        vierte Eintrag "Aus" hängt an der Ein/Aus-Taste desselben
        Heizkreises. Ohne diese Taste entsteht keine Auswahl. Dazu kommen
        Heizen und Absenken bis zur nächsten Schaltzeit, wenn die Anlage
        ihre Tasten als beschreibbar meldet, siehe BETRIEBSART_BIS.
        """
        aktiv = set(self.components)
        for key, definition in SELECTS.items():
            if definition["component"] not in aktiv:
                continue
            if definition["schalter"] not in self.switch_defs:
                continue

            async def pruefen(modi) -> dict[str, dict]:
                gefunden = {}
                for modus in modi:
                    uri = self.discovered_uris.get(f"{key}_{modus}")
                    geprueft = await self._zweizustand_pruefen(f"{key}_{modus}", uri) if uri else None
                    if geprueft:
                        gefunden[modus] = {**geprueft, "uri": uri}
                return gefunden

            tasten = await pruefen(BETRIEBSART_TASTEN)
            if not tasten:
                continue
            bis = await pruefen(BETRIEBSART_BIS) if "automatik" in tasten else {}

            self.select_defs[key] = {**definition, "tasten": tasten, "bis": bis}
            for modus, taste in {**tasten, **bis}.items():
                self.sensor_defs[f"{key}_{modus}"] = {
                    "component": definition["component"],
                    "translation_key": definition["translation_key"],
                    "icon": definition["icon"],
                    "is_string": True,
                    "uri": taste["uri"],
                    "platform": "select",
                }
            _LOGGER.info(
                "ETA: Betriebsart %s erkannt (%s)", key, ", ".join(sorted(tasten))
            )

    async def _thermostate_pruefen(self) -> None:
        """Prüft je Heizkreis mit externer Schnittstelle, ob sich ein Thermostat bedienen lässt.

        Das Ziel des Raumwerts und "Raum Soll" müssen beide als beschreibbar
        gemeldet sein; Skalierung und Grenzen kommen aus /user/varinfo. Die
        Zeitüberwachung ist Zugabe - ohne sie gibt es den Thermostat
        trotzdem, nur ohne Feld im Dialog.

        "Raum Soll" und die Zeitüberwachung kommen mit "platform":
        "climate" in die Sensordefinitionen, damit sie im selben
        Abfragezyklus mitgelesen werden.
        """
        for heizkreis, definition in THERMOSTATE.items():
            if heizkreis not in self.components:
                continue
            praefix = definition["praefix"]
            objekte = {}
            for teil in ("raum_extern", "raum_soll", "zeitueberwachung"):
                uri = self.discovered_uris.get(f"{praefix}_{teil}")
                if not uri:
                    continue
                [info] = await self._varinfos([uri])
                if info and info.get("writable"):
                    objekte[teil] = {
                        "uri": uri,
                        "scale": info["scale"],
                        "min_roh": info["min_roh"],
                        "max_roh": info["max_roh"],
                    }
            if "raum_extern" not in objekte or "raum_soll" not in objekte:
                continue

            self.thermostat_defs[heizkreis] = {**definition, **objekte}
            for teil in ("raum_soll", "zeitueberwachung"):
                if teil in objekte:
                    self.sensor_defs[f"{praefix}_{teil}"] = {
                        "component": heizkreis,
                        "translation_key": f"{praefix}_thermostat",
                        "uri": objekte[teil]["uri"],
                        "platform": "climate",
                    }
            _LOGGER.info(
                "ETA: Thermostat für %s erkannt (%s)", heizkreis, ", ".join(sorted(objekte))
            )

    @property
    def raeume(self) -> list[str]:
        """Die Räume einer Einzelraumregelung, die diese Anlage führt, siehe const.RAEUME."""
        return [raum for raum in RAEUME if raum in self.fub_namen]

    async def _raeume_pruefen(self) -> None:
        """Prüft je Raum, ob sich "Raum Soll" verstellen lässt.

        Eine neue Regelung sagt es selbst. Eine alte mit Webservices vor 1.2
        kennt die Frage nicht. Dort steht "auf_verdacht" dabei: Das Verstellen
        wird angeboten, bis die Anlage es einmal ablehnt, siehe
        CONF_RAUM_SOLL_ABGELEHNT. Sie prüft Berechtigung und Grenzen selbst.
        """
        self.raum_defs = {}
        adressen = {
            raum: self.discovered_uris[f"{raum}_soll"]
            for raum in self.raeume
            if f"{raum}_soll" in self.discovered_uris
        }
        if self.api_version in ("1.0", "1.1"):
            if not self.config_entry.options.get(CONF_RAUM_SOLL_ABGELEHNT):
                self.raum_defs = {
                    raum: {"uri": uri, "auf_verdacht": True} for raum, uri in adressen.items()
                }
            return
        for (raum, uri), info in zip(adressen.items(), await self._varinfos(list(adressen.values()))):
            if info and info.get("writable"):
                self.raum_defs[raum] = {
                    "uri": uri,
                    "auf_verdacht": False,
                    **{name: info[name] for name in ("scale", "min_roh", "max_roh")},
                }

    @callback
    def raum_soll_abgelehnt(self) -> None:
        """Merkt sich, dass diese alte Regelung "Raum Soll" nicht verstellen lässt - für alle Räume."""
        self.raum_defs = {}
        self.hass.config_entries.async_update_entry(
            self.config_entry, options={**self.config_entry.options, CONF_RAUM_SOLL_ABGELEHNT: True}
        )
        self.async_update_listeners()

    def raum_heizkreis(self) -> str | None:
        """Der gemeinsame Heizkreis der Räume, erkannt an der Nummer seines Funktionsblocks."""
        return next(
            (
                heizkreis
                for heizkreis, (praefix, _name) in HEIZKREIS_NAMEN.items()
                if heizkreis in self.components
                and "".join(self._block(f"{praefix}_vorlauf")[1:])[:-1] == RAUM_HEIZKREIS
            ),
            None,
        )

    async def _zahlen_pruefen(self) -> None:
        """Prüft die Zahlen, die sich an der Anlage einstellen lassen, siehe ZAHLEN.

        Nur, was die Anlage selbst als beschreibbar meldet. Skalierung und
        Grenzen kommen aus /user/varinfo, bei "von_der_anlage" auch
        Einheit und Schrittweite.
        """
        self.zahl_defs = {}
        for key, definition in ZAHLEN.items():
            uri = self.discovered_uris.get(definition["quelle"])
            if definition["component"] not in self.components or not uri:
                continue
            [info] = await self._varinfos([uri])
            if not info or not info.get("writable"):
                _LOGGER.debug("ETA: %s ist nicht beschreibbar", key)
                continue
            if definition.get("von_der_anlage"):
                angaben = _angaben_der_anlage(info)
                if angaben is None:
                    _LOGGER.debug("ETA: %s nennt keine Grenzen", key)
                    continue
                definition = {**definition, **angaben}
            self.zahl_defs[key] = {
                **definition,
                "uri": uri,
                "scale": info.get("scale") or 1.0,
                "min_roh": info.get("min_roh"),
                "max_roh": info.get("max_roh"),
            }
            _LOGGER.info("ETA: %s lässt sich einstellen (%s)", key, uri)

    def zeitprogramm_art(self, programm: str) -> str:
        """heizzeiten, puffer, warmwasser oder zirkulation - danach wählt die Karte aus, was sie zeigt."""
        info = self.zeitprogramm_namen.get(programm)
        if info is None:
            return "heizzeiten"
        weg = " ".join(info["pfad"]).casefold()
        if "zirkulation" in weg:
            return "zirkulation"
        return "warmwasser" if info["komponente"].startswith("fwm") or "warmwasser" in weg else "puffer"

    def zeitprogramm_maximum_uri(self, programm: str) -> str | None:
        """Bei Warmwasser die URI von "Warmwasserspeicher max." - die Obergrenze seiner Temperaturen."""
        info = self.zeitprogramm_namen.get(programm)
        if info is None or self.zeitprogramm_art(programm) != "warmwasser":
            return None
        return info.get("maximum_uri")

    @property
    def hackgut(self) -> bool:
        """Ist der Kessel ein Hackgutkessel? Dann führt er die Austragung im eigenen Funktionsblock.

        So führt es eine gemeldete Hackgutanlage, an Pellet- und
        Stückholzkesseln steht es dort nicht. Danach richten sich das Bild
        der Elektrode am Partikelabscheider, das Hackgutlager in der Karte,
        die Namen der Verbrauchswerte und ihr Zähler.
        """
        return "kessel_austragung" in self.discovered_uris

    @property
    def kesselart(self) -> str:
        """Was für ein Kessel es ist: pellets, epe, hackgut oder stueckholz.

        Einen Hackgutkessel erkennt hackgut, die übrigen unterscheidet die
        Nummer ihres Funktionsblocks, siehe const.KESSELNUMMERN. Eine
        unbekannte Nummer gilt als Stückholzkessel, wenn der Kessel keinen
        Gesamtverbrauch zählt: Ein Pelletkessel tut das, ein
        Stückholzkessel misst seinen Verbrauch nicht.
        """
        if self.hackgut:
            return "hackgut"
        kessel = self._kesselblock
        ohne_verbrauch = len(kessel) == 2 and self._block("pellet_gesamtverbrauch") != kessel
        return KESSELNUMMERN.get(kessel[-1][:-1]) or ("stueckholz" if ohne_verbrauch else "pellets")

    def _block(self, key: str) -> list[str]:
        """Die ersten beiden Zahlen in der Adresse eines Messwerts: Modul und Funktionsblock."""
        return self.discovered_uris.get(key, "").strip("/").split("/")[:2]

    @property
    def _kesselblock(self) -> list[str]:
        """Modul und Funktionsblock des Kessels."""
        return self._block("kessel_zustand" if "kessel_zustand" in self.discovered_uris else "kessel_temperatur")

    @property
    def kesselbauart(self) -> str:
        """Welchen Kessel die Karte zeichnet, eines der Bilder aus const.KESSEL_BILDER.

        Ein ePE mit Brennwert-Wärmetauscher ist ein ePE-BW. Misst ein
        Hackgutkessel sein Glutbett in Prozent, ist es ein eHACK, sonst sein
        Vorgänger HACK. Von den Stückholzkesseln haben eSH und eSH TWIN
        einen Block Diagnose, SH und SH TWIN nicht. PU und PC unterscheidet
        _pelletkessel_pruefen; ist es unbekannt, steht der PU da. Passt das
        Bild nicht, wählt man es am Gerät.
        """
        pelletkessel = ("pc" if self.kessel_ist_pc else "pu") + ("grau" if self.kessel_ganz_grau else "")
        merkmal, mit, ohne = {
            "epe": ("brennwert", "epebw", "epe"),
            "hackgut": ("glutbett", "ehack", "hack"),
            "stueckholz": ("diagnose", "esh", "sh"),
        }.get(self.kesselart, ("", "", pelletkessel))
        return mit if merkmal in self.merkmale else ohne

    @property
    def reinigungshebel(self) -> bool:
        """Reinigt man den Wärmetauscher mit einem Hebel an der Seite?

        Nur am SH ohne automatische Reinigung, siehe
        uri_discovery.WT_REINIGUNG. Die Karte zeichnet den Hebel dann mit.
        Sicher ist das erst, wenn die Anlage die Ausgänge des Kessels zeigt
        und die Reinigung dort fehlt. Am SH TWIN gehört sie zum Pelletteil,
        der den Stückholzkessel mit reinigt.
        """
        return (
            self.kesselbauart == "sh"
            and "ausgaenge" in self.merkmale
            and not {"wt_reinigung", "twin"} & self.merkmale.keys()
        )

    @property
    def verbrauchszaehler(self) -> str | None:
        """Der Messwert, aus dem Verbrauch, Heizsaison und Prognose rechnen.

        Pelletkessel führen einen Gesamtverbrauch. Ein Hackgutkessel hat
        keinen, er zählt aber die Kilogramm seit der letzten Entaschung und
        seit dem Leeren der Aschebox. Genommen wird die Entaschung: Die
        gibt es an jedem Hackgutkessel, die Aschebox ist dort oft
        abgeschaltet. Der Zähler beginnt mit jeder Entaschung von vorn. Die
        Langzeitstatistik von Home Assistant zählt darüber hinweg weiter,
        ebenso sensor.ETAPelletZeitraumSensor. None heißt: Die Anlage
        misst ihren Verbrauch nicht, etwa ein Stückholzkessel.

        Für Hackgut ist die Menge ein Richtwert der Heizung, der auch von
        ihren Einstellungen zu Dichte und Wassergehalt abhängt. Kosten und
        Energie rechnet die Integration daraus nicht. Nennt die Anlage eine
        andere Einheit als kg, zählt der Wert nicht.
        """
        if self.sensor_defs.get("pellet_gesamtverbrauch", {}).get("uri"):
            return "pellet_gesamtverbrauch"
        for key in ("entaschung_verbrauch", "aschebox_verbrauch") if self.hackgut else ():
            wert = (self.data or {}).get(key)
            if self.sensor_defs.get(key, {}).get("uri") and (
                wert is None or wert.unit in ("", "kg")
            ):
                return key
        return None

    @property
    def hackgut_volumen_moeglich(self) -> bool:
        """Führt die Anlage alles, woraus sich der Verbrauch in Kubikmetern errechnet?"""
        return all(self.sensor_defs.get(key, {}).get("platform") == "volumen" for key in HACKGUT_VOLUMEN)

    @property
    def hackgut_volumen(self) -> float | None:
        """Wie viele Kubikmeter Hackgut die Austragschnecke seit der Inbetriebnahme gefördert hat.

        Laufzeit mal Umdrehungen je Minute mal Kubikzentimeter je
        Umdrehung. Alle drei nennt die Heizung, siehe
        uri_discovery.HACKGUT_VOLUMEN. Es sind lose Kubikmeter, also
        Schüttraummeter, und ein Richtwert: Die Rechnung nimmt an, dass die
        Schnecke voll läuft. None, solange einer der drei Werte fehlt, null
        ist oder in einer unerwarteten Einheit kommt.

        Die Laufzeit zählt seit der Inbetriebnahme durch, anders als der
        Verbrauch seit der Entaschung. Stellt jemand an der Heizung
        Getriebe oder Kubikzentimeter um, ändert sich der ganze Stand.
        """
        if not self.hackgut_volumen_moeglich:
            return None
        sekunden = _sekunden((self.data or {}).get("hackgut_laufzeit"))
        getriebe, cm3 = self.zahl("hackgut_getriebe"), self.zahl("hackgut_cm3")
        if sekunden is None or getriebe is None or cm3 is None:
            return None
        if sekunden < 0 or getriebe <= 0 or cm3 <= 0:
            return None
        return sekunden / 60 * getriebe * cm3 / 1_000_000

    @property
    def hackgut_in_m3(self) -> bool:
        """Gilt für Verbrauch und Heizsaison der Kubikmeter statt des Kilogramms, siehe const.CONF_HACKGUT_EINHEIT?"""
        return self.hackgut_einheit == HACKGUT_M3 and self.hackgut_volumen_moeglich

    @property
    def mengenzaehler(self) -> str | None:
        """Woraus der Verbrauch je Zeitraum und die Heizsaison rechnen.

        Am Hackgutkessel mit gewählten Kubikmetern der Stand aus
        hackgut_volumen, sonst der verbrauchszaehler. Die Prognose bleibt
        bei dem: Sie rechnet auf die Kilogramm der Aschebox hin.
        """
        return HACKGUT_GESAMT if self.hackgut_in_m3 else self.verbrauchszaehler

    def zaehlerstand(self, zaehler: str | None) -> float | None:
        """Der Stand eines Zählers aus mengenzaehler, oder None ohne gültigen Wert."""
        if zaehler == HACKGUT_GESAMT:
            return self.hackgut_volumen
        return self.zahl(zaehler) if zaehler else None

    @property
    def aschebox_abgeschaltet(self) -> bool:
        """Steht "Aschebox leeren nach" an der Heizung auf 0 kg?

        An Hackgutkesseln ist das üblich. Die Heizung verlangt das Leeren
        dann nie, also gibt es auch kein Datum und keinen Füllstand.
        """
        return self.zahl("aschebox_schwelle") == 0

    @property
    def brennstoff_kwh_per_kg(self) -> float:
        """Heizwert dessen, was verbrannt wird - für Pellets der eingestellte."""
        return HACKGUT_KWH_PER_KG if self.hackgut else self.pellet_kwh_per_kg

    @callback
    def _foerdern_merken(self, gelesen: dict[str, ETAValue]) -> None:
        """Merkt sich, wann der Hackgutkessel zuletzt Hackgut geholt hat, siehe hackgut_in_betrieb.

        Zu erkennen an Austragung und Stoker, solange sie laufen, oder
        daran, dass sein Verbrauchszähler seit dem letzten Lesen gestiegen
        ist. So fällt auch ein Lauf auf, der zwischen zwei Abfragen lag.
        """
        if not self.hackgut:
            return
        zaehler = self.verbrauchszaehler
        davor, jetzt = (self.data or {}).get(zaehler), gelesen.get(zaehler)
        gestiegen = (
            davor is not None
            and jetzt is not None
            and None not in (davor.value, jetzt.value)
            and jetzt.value > davor.value
        )
        if gestiegen or any(
            _foerdert(gelesen.get(key)) for key in ("hackgut_austragung", "hackgut_stoker")
        ):
            self._hackgut_gefoerdert = time.monotonic()

    @property
    def hackgut_anforderung(self) -> float | None:
        """Wie viel die Austragung gerade fördern soll, in Prozent - None, wenn die Heizung es nicht so nennt.

        100 heißt, sie läuft durchgehend, 0, sie steht. Dazwischen läuft
        sie in kurzen Takten.
        """
        wert = (self.data or {}).get("hackgut_anforderung")
        return None if wert is None or wert.is_text or wert.unit != "%" else wert.value

    @property
    def _austragung(self) -> str | None:
        """Der Messwert, der sagt, ob die Austragung läuft. Führt die Anlage ihn nicht, zählt der Stoker."""
        return next(
            (key for key in ("hackgut_austragung", "hackgut_stoker") if key in self.sensor_defs), None
        )

    @property
    def hackgut_echtzeit_aktiv(self) -> bool:
        """Wird die Austragung jede Sekunde gelesen, weil der Nutzer es so eingestellt hat?"""
        return self.hackgut_echtzeit and self._austragung is not None

    @property
    def hackgut_laeuft(self) -> bool:
        """Dreht sich die Austragung in diesem Augenblick?"""
        return _foerdert((self.data or {}).get(self._austragung))

    @property
    def hackgut_in_betrieb(self) -> bool:
        """Holt der Kessel gerade Hackgut?

        Das sagt die Anforderung der Austragung. Nennt die Heizung sie
        nicht in Prozent, zählt, ob in den letzten HACKGUT_NACHLAUF
        Sekunden gefördert wurde.
        """
        if (anforderung := self.hackgut_anforderung) is not None:
            return anforderung > 0
        return (
            self._hackgut_gefoerdert is not None
            and time.monotonic() - self._hackgut_gefoerdert < HACKGUT_NACHLAUF
        )

    @property
    def verbrauch_faktor(self) -> float:
        """Womit der gezählte Verbrauch malgenommen wird, nur am Hackgutkessel etwas anderes als 1.

        Er gilt für Verbrauch und Heizsaison, auch rückwirkend. Die Zähler
        der Heizung stehen weiter da, wie sie sie führt. Jede Einheit hat
        ihren eigenen Faktor, siehe const.CONF_HACKGUT_KORREKTUR_M3.
        """
        if not self.hackgut:
            return 1.0
        return self.hackgut_korrektur_m3 if self.hackgut_in_m3 else self.hackgut_korrektur

    @property
    def gewicht_faktor(self) -> float:
        """Der Faktor für die Kilogramm, auch wenn Kubikmeter gewählt sind: Damit rechnet die Prognose."""
        return self.hackgut_korrektur if self.hackgut else 1.0

    def verbrauch_schluessel(self, key: str) -> str:
        """Der Übersetzungsschlüssel eines Verbrauchswerts, am Hackgutkessel mit "hackgut_" davor.

        Danach richten sich Name, Gerät und vorgeschlagene Entitäts-ID. Der
        Schlüssel in der eindeutigen Kennung bleibt derselbe, damit die
        Karte die Werte an jedem Kessel gleich findet.
        """
        if self.hackgut and key.startswith("pellet_") and key != "pellet_saison_vergleich":
            return f"hackgut_{key.removeprefix('pellet_')}"
        return key

    def frischwassermodul(self, komponente: str) -> bool:
        """Ist dieses Warmwasser ein Frischwassermodul und kein Warmwasserspeicher?

        Das Frischwassermodul hat unter "Ausgänge" eine Pufferpumpe, der
        Warmwasserspeicher eine Warmwasser Ladepumpe. Das gilt auch, wenn der
        Funktionsblock umbenannt wurde. Eine ältere Regelung führt keine von
        beiden. Dann zählt die Nummer des Blocks, siehe bloecke.NUMMERN, und
        zuletzt der Name: Das Frischwassermodul heißt ab Werk "FWM".
        """
        if f"{komponente}_pufferpumpe" in self.discovered_uris:
            return True
        if f"{komponente}_ladepumpe" in self.discovered_uris:
            return False
        if any(
            key.startswith(f"{komponente}_") and uri.split("/")[2:3] and uri.split("/")[2][:-1] in FRISCHWASSERMODUL
            for key, uri in self.discovered_uris.items()
        ):
            return True
        return self.funktionsblock(komponente).casefold().startswith("fwm")

    def zeitprogramm_fwm(self, programm: str) -> bool:
        """Gehört das Programm zum Frischwassermodul? Nur dort gibt es den Hinweis zur Regelung."""
        info = self.zeitprogramm_namen.get(programm)
        if info is None or not info["komponente"].startswith("fwm"):
            return False
        return self.frischwassermodul(info["komponente"])

    def zeitprogramm_name(self, programm: str) -> str:
        """So heißt ein Zeitprogramm in der Karte: der Heizkreis oder die letzten zwei Stufen im Menübaum.

        Aus "Warmwasser-Zustand detailliert" (so heißt der Abschnitt im
        älteren Puffer) wird "Warmwasser". Zeigt die Karte dieselbe Art
        Programm auch aus einem anderen Funktionsblock - etwa Warmwasser aus
        Speicher und Kombi-Puffer -, steht der Funktionsblock davor.
        """
        info = self.zeitprogramm_namen.get(programm)
        if info is None:
            return self.funktionsblock(programm)

        def kurz(eintrag: dict) -> str:
            return " › ".join(
                teil.removesuffix("-Zustand detailliert") for teil in eintrag["pfad"][-2:]
            )

        name = kurz(info)
        art = self.zeitprogramm_art(programm)
        gleich = [
            anderes
            for schluessel, anderes in self.zeitprogramm_namen.items()
            if schluessel != programm
            and schluessel in self.zeitprogramm_defs
            and (
                kurz(anderes) == name
                or (
                    anderes["komponente"] != info["komponente"]
                    and self.zeitprogramm_art(schluessel) == art
                )
            )
        ]
        if gleich:
            return f"{self.funktionsblock(info['komponente'])} › {name}"
        return name

    async def _zeitprogramme_pruefen(self, nur: set[str] | None = None) -> None:
        """Prüft je Zeitprogramm, ob es sich beschreiben lässt.

        Das sind die Heizzeiten jedes Heizkreises und die Lade- und
        Bereitschaftszeiten von Puffer und Frischwassermodul. Nur, wenn alle
        Zeitfenster der Woche gefunden und als beschreibbar gemeldet sind -
        ein halb beschreibbares Programm bleibt besser unangetastet. Ob ein Fenster
        eine Temperatur trägt und in welchen Grenzen, sagt /user/varinfo.
        Bleibt eine Antwort aus, wird einmal nachgefragt. Die Fenster werden
        nicht mit abgefragt; gelesen werden sie erst, wenn jemand sie
        braucht. nur: bloß diese Programme prüfen.
        """
        programme = [
            (heizkreis, definition["praefix"])
            for heizkreis, definition in THERMOSTATE.items()
            if heizkreis in self.components
        ] + [
            (praefix, praefix)
            for praefix, info in self.zeitprogramm_namen.items()
            if info["komponente"] in self.components
        ]
        for heizkreis, praefix in programme:
            if nur is not None and heizkreis not in nur:
                continue
            self.zeitprogramm_pruefung.pop(heizkreis, None)
            uris = {
                (tag, nummer): self.discovered_uris.get(
                    zeitfenster_schluessel(praefix, tag, nummer)
                )
                for tag in WOCHENTAGE
                for nummer in range(1, ZEITFENSTER_JE_TAG + 1)
            }
            fehlend = [f"{WOCHENTAGE[t]} {n}" for (t, n), uri in uris.items() if not uri]
            if len(fehlend) == len(uris):
                continue
            if not await self._programm_eingerichtet(heizkreis):
                continue
            if fehlend:
                self.zeitprogramm_pruefung[heizkreis] = {
                    "grund": "nicht alle Zeitfenster im Menübaum",
                    "fehlend": fehlend,
                }
                continue
            infos = await self._varinfos(list(uris.values()))
            abweichend = {
                f"{WOCHENTAGE[t]} {n}": _zeitfenster_befund(info)
                for (t, n), info in zip(uris, infos)
                if not (info and info.get("writable") and info.get("zeitfenster"))
            }
            if abweichend:
                beispiel = next(
                    fenster for fenster in uris if f"{WOCHENTAGE[fenster[0]]} {fenster[1]}" in abweichend
                )
                self.zeitprogramm_pruefung[heizkreis] = {
                    "grund": "nicht als beschreibbares Zeitfenster gemeldet",
                    "fenster": abweichend,
                    "beispiel_fenster": f"{WOCHENTAGE[beispiel[0]]} {beispiel[1]}",
                    "beispiel_uri": uris[beispiel],
                }
                _LOGGER.info(
                    "ETA: Zeitprogramm von %s gefunden, aber nicht beschreibbar (%s)",
                    heizkreis,
                    ", ".join(f"{k}: {v}" for k, v in abweichend.items()),
                )
                continue
            grenzen = {}
            if self.zeitprogramm_art(heizkreis) == "warmwasser":
                kombi = self.zeitprogramm_namen[heizkreis]["komponente"].startswith("puffer")
                grenzen = {"grenzen": KOMBI_GRENZEN if kombi else WARMWASSER_GRENZEN}
            self.zeitprogramm_defs[heizkreis] = {
                fenster: {"uri": uri, "skala": info["scale"], **info["zeitfenster"], **grenzen}
                for (fenster, uri), info in zip(uris.items(), infos)
            }
            _LOGGER.info("ETA: Zeitprogramm von %s beschreibbar", heizkreis)
            if heizkreis in THERMOSTATE:
                await self._absenkwerte_pruefen(heizkreis, praefix)

    def zeitprogramme_im_hintergrund_pruefen(self) -> None:
        """Prüft die Zeitprogramme nach dem Laden, ohne den Start aufzuhalten.

        Danach startet bei_neuem_zeitprogramm den Zeitplan-Abgleich jedes
        Heizkreises, dessen Programm sich beschreiben lässt. Karte und
        Diagnose warten auf diese Prüfung, siehe zeitprogramme_bereit.
        """
        self._erstpruefung = self.config_entry.async_create_background_task(
            self.hass, self._zeitprogramme_erstpruefung(), "eta_heating_ws Zeitprogramme prüfen"
        )

    async def _zeitprogramme_erstpruefung(self) -> None:
        """Ein unerwarteter Fehler darf hier nur die Zeitprogramme kosten, nicht die Integration."""
        try:
            await self._zeitprogramme_pruefen()
        except Exception:
            _LOGGER.exception("ETA: Prüfung der Zeitprogramme fehlgeschlagen")
            return
        if self.bei_neuem_zeitprogramm is None:
            return
        for heizkreis in list(self.zeitprogramm_defs):
            if heizkreis in THERMOSTATE:
                self.bei_neuem_zeitprogramm(heizkreis)

    @property
    def zeitprogramme_geprueft(self) -> bool:
        """Ist die erste Prüfung der Zeitprogramme durch? Vorher fehlen sie noch."""
        return self._erstpruefung is None or self._erstpruefung.done()

    @callback
    def nach_erstpruefung(self, melden: Callable[[], None]) -> None:
        """Ruft melden auf, sobald die erste Prüfung der Zeitprogramme durch ist."""
        if self._erstpruefung is not None:
            self._erstpruefung.add_done_callback(lambda _: melden())

    def zeitprogramme_von(self, komponente: str) -> list[str]:
        """Die beschreibbaren Zeitprogramme eines Teils: Heizzeiten, Ladezeiten, Zirkulation.

        Die Heizzeiten heißen wie ihr Heizkreis. Lade- und
        Bereitschaftszeiten führt zeitprogramm_namen mit ihrer Komponente.
        """
        return [
            programm
            for programm in self.zeitprogramm_defs
            if self.zeitprogramm_namen.get(programm, {}).get("komponente", programm) == komponente
        ]

    async def zeitprogramme_bereit(self) -> None:
        """Wartet, bis die erste Prüfung der Zeitprogramme durch ist.

        Bricht der Wartende ab, läuft die Prüfung trotzdem weiter.
        """
        if self._erstpruefung is not None and not self._erstpruefung.done():
            await asyncio.wait({self._erstpruefung})

    async def _programm_eingerichtet(self, programm: str) -> bool:
        """Ist eingerichtet, wozu ein Lade- oder Zirkulationsprogramm gehört?

        Zwei Fälle führt der Menübaum auch ohne Einrichtung: den
        Warmwasserbereich eines PufferFlex ohne Kombispeicher - dann meldet
        seine Solltemperatur keine Einheit, siehe WARMWASSER_SOLL - und die
        Zirkulation eines Warmwasserspeichers ohne Zirkulation - dann meldet
        ihr Zustand "xxx", siehe ZIRKULATION. Solche Programme bleiben aus
        der Karte draußen, der Grund steht in der Diagnose. Ohne diese
        Objekte im Menübaum oder ohne Antwort der Anlage zählt das Programm
        wie bisher.
        """
        info = self.zeitprogramm_namen.get(programm, {})
        if uri := info.get("soll_uri"):
            [beschreibung] = await self._varinfos([uri])
            if beschreibung is not None and not beschreibung.get("unit"):
                return self._ausblenden(
                    programm,
                    uri,
                    "Warmwasserbereich nicht eingerichtet, seine Solltemperatur hat keine Einheit",
                )
        if uri := info.get("zirkulation_uri"):
            try:
                zustand = await self.client.async_get_value(uri)
            except ETAApiError:
                return True
            if zustand.text.strip().casefold() == "xxx":
                return self._ausblenden(
                    programm, uri, "Zirkulation nicht aktiviert, ihr Zustand ist xxx"
                )
        return True

    def _ausblenden(self, programm: str, uri: str, grund: str) -> bool:
        """Merkt sich, warum ein Programm nicht in die Karte kommt - für die Diagnose."""
        self.zeitprogramm_pruefung[programm] = {"grund": grund, "beispiel_uri": uri}
        _LOGGER.info("ETA: Zeitprogramm %s ausgeblendet: %s", programm, grund)
        return False

    async def _absenkwerte_pruefen(self, heizkreis: str, praefix: str) -> None:
        """Ob sich je Tag der Wert außerhalb der Zeitfenster beschreiben lässt.

        Das ist die Raumtemperatur in der Absenkzeit. Fehlt er an einem Tag
        oder ist er nicht beschreibbar, bleibt es beim Zeitprogramm ohne ihn.
        """
        self.absenkung_pruefung.pop(heizkreis, None)
        uris = {
            tag: self.discovered_uris.get(absenkwert_schluessel(praefix, tag))
            for tag in WOCHENTAGE
        }
        if not all(uris.values()):
            return
        infos = await self._varinfos(list(uris.values()))
        abweichend = {
            WOCHENTAGE[tag]: _zeitfenster_befund(info)
            for tag, info in zip(uris, infos)
            if not (info and info.get("writable") and info.get("zeitfenster") is None)
        }
        if abweichend:
            self.absenkung_pruefung[heizkreis] = {"tage": abweichend, "praefix": praefix}
            _LOGGER.info(
                "ETA: Wert außerhalb der Zeitfenster von %s nicht beschreibbar (%s)",
                heizkreis,
                ", ".join(f"{tag}: {befund}" for tag, befund in abweichend.items()),
            )
            return
        self.zeitprogramm_absenkung[heizkreis] = {
            tag: {
                "uri": uri,
                "skala": info["scale"],
                "min_roh": info["min_roh"],
                "max_roh": info["max_roh"],
            }
            for (tag, uri), info in zip(uris.items(), infos)
        }

    async def _varinfos(self, uris: list[str]) -> list[dict | None]:
        """Die Beschreibungen mehrerer Variablen; bleibt eine Antwort aus, wird einmal nachgefragt.

        Auch das Nachfragen läuft gleichzeitig, damit sich die Wartezeiten
        nicht aneinanderreihen.
        """
        infos = list(await asyncio.gather(*(self.client.async_get_varinfo(uri) for uri in uris)))
        offen = [i for i, info in enumerate(infos) if info is None]
        nachgefragt = await asyncio.gather(
            *(self.client.async_get_varinfo(uris[i]) for i in offen)
        )
        for i, info in zip(offen, nachgefragt):
            infos[i] = info
        return infos

    async def zeitprogramme_nachpruefen(self) -> None:
        """Prüft erneut, was beim Start nicht alle Antworten bekommen hat.

        Beim Start ist die Anlage mit vielen Abfragen beschäftigt; bleibt
        dann eine Antwort aus, wäre ein Zeitprogramm oder sein Wert
        außerhalb der Zeitfenster bis zum nächsten Neustart gesperrt. Die
        Dashboard-Karte ruft das beim Öffnen auf. Nur, wenn wirklich bloß
        Antworten fehlten, höchstens einmal je NACHPRUEFEN_ABSTAND und
        insgesamt NACHPRUEFEN_HOECHSTENS-mal. Öffnen zwei Karten zugleich,
        wartet die zweite auf die erste. Wird ein Heizkreis dabei
        beschreibbar, startet bei_neuem_zeitprogramm seinen Zeitplan-Abgleich.
        Läuft die erste Prüfung nach dem Start noch, wird zuerst sie abgewartet.
        """
        await self.zeitprogramme_bereit()
        async with self._nachpruef_sperre:
            offen = {
                heizkreis
                for heizkreis, befund in self.zeitprogramm_pruefung.items()
                if befund.get("fenster")
                and all(text == KEINE_ANTWORT for text in befund["fenster"].values())
            }
            absenkung_offen = {
                heizkreis: befund["praefix"]
                for heizkreis, befund in self.absenkung_pruefung.items()
                if all(text == KEINE_ANTWORT for text in befund["tage"].values())
            }
            jetzt = time.monotonic()
            if (
                not (offen or absenkung_offen)
                or jetzt - self._zuletzt_nachgeprueft < NACHPRUEFEN_ABSTAND
                or self._nachpruefungen >= NACHPRUEFEN_HOECHSTENS
            ):
                return
            self._zuletzt_nachgeprueft = jetzt
            self._nachpruefungen += 1
            if offen:
                await self._zeitprogramme_pruefen(offen)
            for heizkreis, praefix in absenkung_offen.items():
                await self._absenkwerte_pruefen(heizkreis, praefix)
            for heizkreis in offen:
                if (
                    heizkreis in THERMOSTATE
                    and heizkreis in self.zeitprogramm_defs
                    and self.bei_neuem_zeitprogramm is not None
                ):
                    self.bei_neuem_zeitprogramm(heizkreis)

    def betriebsart_gemeldet(self, key: str) -> str | None:
        """Die Betriebsart eines Heizkreises, wie die Anlage sie zuletzt gemeldet hat.

        Aus den drei Tasten: Steht eine auf "Ein", ist das die Betriebsart;
        stehen alle auf "Aus", ist der Heizkreis aus. Gilt das
        Zeitprogramm, kann es bis zur nächsten Schaltzeit übergangen sein,
        siehe BETRIEBSART_BIS. None, solange keine Taste gelesen wurde.
        """
        definition = self.select_defs.get(key)
        if definition is None:
            return None

        def gedrueckt(tasten: dict[str, dict]) -> dict[str, bool | None]:
            zustaende = {}
            for modus, taste in tasten.items():
                reading = (self.data or {}).get(f"{key}_{modus}")
                zustaende[modus] = (
                    None
                    if reading is None or not reading.text
                    else reading.text.strip().casefold() == taste["ein_text"].strip().casefold()
                )
            return zustaende

        zustaende = gedrueckt(definition["tasten"])
        if all(zustand is None for zustand in zustaende.values()):
            return None
        modus = next((modus for modus, zustand in zustaende.items() if zustand), BETRIEBSART_AUS)
        if modus != "automatik":
            return modus
        return next((bis for bis, zustand in gedrueckt(definition["bis"]).items() if zustand), modus)

    def zahl(self, key: str) -> float | None:
        """Ein gelesener Wert als Zahl, oder None ohne gültigen Messwert."""
        wert = (self.data or {}).get(key)
        if wert is None or wert.is_text:
            return None
        try:
            return float(wert.value)
        except (TypeError, ValueError):
            return None

    @property
    def lager_maximum_an_der_anlage(self) -> bool:
        """Schreibt das Zahlenfeld "Lager Fassungsvermögen" an die Anlage?

        Nur, wenn sie den Wert als beschreibbar meldet, siehe
        _zahlen_pruefen. Sonst merkt es sich seinen Wert in Home Assistant.
        """
        return "lager_maximum_stellen" in self.zahl_defs

    @property
    def lager_maximum_eigen(self) -> float | None:
        """Das Fassungsvermögen, das nur Home Assistant kennt, in kg - None, wenn keines gilt.

        Es gilt nicht, solange das Zahlenfeld an die Anlage schreibt: Dann
        zählt allein, was dort steht.
        """
        if self.lager_maximum_an_der_anlage or self.lager_maximum_eingetragen <= 0:
            return None
        return self.lager_maximum_eingetragen

    def lager_fassungsvermoegen(self) -> float | None:
        """Wie viel das Pelletlager fasst, in kg: der eigene Wert, sonst der der Anlage.

        Siehe lager_maximum_eigen. Ohne beides, oder mit 0 an der Anlage,
        ist das Fassungsvermögen unbekannt.
        """
        eigen = self.lager_maximum_eigen
        if eigen is not None:
            return eigen
        von_der_anlage = self.zahl("lager_maximum")
        return von_der_anlage if von_der_anlage and von_der_anlage > 0 else None

    def lager_fassungsvermoegen_quelle(self) -> str | None:
        """Woher das Fassungsvermögen stammt: "Home Assistant", "Anlage" oder None."""
        if self.lager_fassungsvermoegen() is None:
            return None
        return "Home Assistant" if self.lager_maximum_eigen is not None else "Anlage"

    @callback
    def lager_maximum_merken(self, kilogramm: float) -> None:
        """Merkt sich das Fassungsvermögen in Home Assistant, 0 verwirft es.

        Der Wert steht in den Optionen der Einrichtung und übersteht so
        Neustart und Sicherung. Neu geladen wird dafür nichts - Füllstand
        und Sensor rechnen sofort mit dem neuen Wert.
        """
        self.lager_maximum_eingetragen = max(0.0, float(kilogramm))
        optionen = dict(self.config_entry.options)
        if self.lager_maximum_eingetragen > 0:
            optionen[CONF_LAGER_MAXIMUM] = self.lager_maximum_eingetragen
        else:
            optionen.pop(CONF_LAGER_MAXIMUM, None)
        self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)
        self.async_update_listeners()

    def zahl_grenzen(self, key: str) -> tuple[float, float]:
        """Der Bereich einer Zahl aus ZAHLEN: der aus const, enger gefasst durch den der Anlage."""
        definition = self.zahl_defs[key]
        skala = definition["scale"] or 1.0
        untere, obere = definition["grenzen"]
        if definition.get("min_roh") is not None:
            untere = max(untere, definition["min_roh"] / skala)
        if definition.get("max_roh") is not None:
            obere = min(obere, definition["max_roh"] / skala)
        return untere, obere

    async def async_zahl_schreiben(self, key: str, wert: float) -> None:
        """Schreibt eine Zahl aus ZAHLEN auf die Anlage, im Rohwert mit ihrer Skalierung."""
        definition = self.zahl_defs[key]
        untere, obere = self.zahl_grenzen(key)
        if not untere <= wert <= obere:
            raise HomeAssistantError(
                f"Nur zwischen {untere:g} und {obere:g} {definition['einheit'] or ''}".strip()
            )
        skala = definition["scale"] or 1.0
        davor = self.zahl(definition["quelle"])
        try:
            await self.client.async_set_value(definition["uri"], str(round(wert * skala)))
        except ETAApiError as err:
            raise HomeAssistantError(f"Die Anlage hat den Wert nicht angenommen: {err}") from err
        if key == LAGER_VORRAT_ZAHL and davor is not None:
            self._vorrat_geschrieben = (float(wert), davor, time.monotonic())

    def _vorrat_fuer_lieferung(self) -> float | None:
        """Der Vorrat, auf den eine Lieferung aufgeschlagen wird - None, wenn die Anlage keinen meldet.

        Kurz nach dem eigenen Schreiben meldet die Anlage noch den alten
        Vorrat. Solange gilt der geschriebene - sonst ginge von zwei
        Lieferungen kurz hintereinander die erste verloren. Ein negativer
        Vorrat zählt als leeres Lager.
        """
        vorrat = self.zahl("lager_vorrat")
        if vorrat is None:
            return None
        if self._vorrat_geschrieben is not None:
            neu, davor, seit = self._vorrat_geschrieben
            frisch = time.monotonic() - seit < VORRAT_UEBERNAHME
            if frisch and abs(vorrat - davor) < abs(vorrat - neu):
                vorrat = neu
        return max(vorrat, 0.0)

    @callback
    def pellet_preis_merken(self, preis: float) -> None:
        """Übernimmt einen neuen Pelletpreis in Euro je Tonne, 0 schaltet die Kosten ab.

        Er kommt mit jeder Lieferung, die einen Preis nennt, oder aus dem
        Zahlenfeld "Pelletpreis" am Gerät. In den Formularen der
        Einrichtung und im Stift-Fenster der Karte steht er nicht. Die
        Kostensensoren
        rechnen sofort damit. Nur wenn sie neu entstehen oder wegfallen -
        der Preis also von oder auf 0 wechselt -, wird die Einrichtung neu
        geladen.
        """
        preis = max(0.0, float(preis))
        vorher = self.pellet_preis
        if preis == vorher:
            return
        self.pellet_preis = preis
        optionen = dict(self.config_entry.options)
        optionen[CONF_PELLET_PREIS] = preis
        self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)
        if (vorher > 0) != (preis > 0):
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
        else:
            self.async_update_listeners()

    @callback
    def hackgut_korrektur_merken(self, faktor: float) -> None:
        """Übernimmt einen neuen Korrekturfaktor für die gewählte Einheit, siehe verbrauch_faktor, und rechnet sofort damit."""
        if faktor == self.verbrauch_faktor:
            return
        if self.hackgut_in_m3:
            self.hackgut_korrektur_m3, schluessel = faktor, CONF_HACKGUT_KORREKTUR_M3
        else:
            self.hackgut_korrektur, schluessel = faktor, CONF_HACKGUT_KORREKTUR
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            options={**self.config_entry.options, schluessel: faktor},
        )
        self.async_update_listeners()
        for rechner in (self.saison, self.prognose):
            if rechner is not None:
                self.config_entry.async_create_task(self.hass, rechner.async_request_refresh())

    @callback
    def hackgut_einheit_merken(self, einheit: str) -> None:
        """Übernimmt die Einheit des Hackgutverbrauchs, siehe const.CONF_HACKGUT_EINHEIT.

        Danach lädt die Integration neu: Der Verbrauch in Kubikmetern hat
        eigene Entitäten.
        """
        if einheit not in HACKGUT_EINHEITEN or einheit == self.hackgut_einheit:
            return
        self.hackgut_einheit = einheit
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            options={**self.config_entry.options, CONF_HACKGUT_EINHEIT: einheit},
        )
        self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

    @property
    def lieferungen(self) -> list[dict]:
        """Die Pelletlieferungen, die zuletzt eingetragene am Ende, siehe CONF_LIEFERUNGEN."""
        return [dict(lieferung) for lieferung in self.config_entry.options.get(CONF_LIEFERUNGEN) or []]

    @property
    def vorrat_an_der_anlage(self) -> bool:
        """Lässt sich der Vorrat des Pelletlagers an die Anlage schreiben?"""
        return LAGER_VORRAT_ZAHL in self.zahl_defs

    async def async_lieferung_eintragen(
        self, datum, menge: float, preis: float | None = None, nachtrag: bool = False
    ) -> float | None:
        """Trägt eine Pelletlieferung ein und gibt den neuen Vorrat zurück.

        Meldet die Anlage den Vorrat als beschreibbar, wird er um die Menge
        erhöht - zuerst, damit bei einer Ablehnung nichts gemerkt ist.
        Danach wird die Lieferung gemerkt und ein angegebener Preis
        übernommen. Ohne beschreibbaren Vorrat kommt None zurück: Dann
        stellt man ihn wie bisher am Display ein.

        Mit nachtrag kommt eine frühere Lieferung nur in die Übersicht:
        Ihre Pellets sind längst verheizt oder im Vorrat enthalten, und ihr
        Preis gilt nicht mehr. Vorrat und Pelletpreis bleiben deshalb, wie
        sie sind, und None kommt zurück.
        """
        async with self._lieferung_schloss:
            bisher = self.lieferungen
            if (
                nachtrag
                and len(bisher) >= MAX_LIEFERUNGEN
                and all(lieferung["datum"] > datum.isoformat() for lieferung in bisher)
            ):
                raise HomeAssistantError(
                    f"Es sind bereits {MAX_LIEFERUNGEN} neuere Lieferungen eingetragen - mehr "
                    "merkt sich die Integration nicht. Eingetragen wurde nichts."
                )
            neu = None
            if self.vorrat_an_der_anlage and not nachtrag:
                vorrat = self._vorrat_fuer_lieferung()
                if vorrat is None:
                    raise HomeAssistantError(
                        "Die Anlage meldet gerade keinen Vorrat. Eingetragen wurde nichts."
                    )
                neu = vorrat + float(menge)
                _, obere = self.zahl_grenzen(LAGER_VORRAT_ZAHL)
                if neu > obere:
                    raise HomeAssistantError(
                        f"Mit dieser Lieferung läge der Vorrat bei {neu:g} kg - die Anlage "
                        f"nimmt höchstens {obere:g} kg an. Eingetragen wurde nichts."
                    )
                await self.async_zahl_schreiben(LAGER_VORRAT_ZAHL, neu)
            eintrag = {"datum": datum.isoformat(), "menge": float(menge)}
            if preis:
                eintrag["preis"] = float(preis)
                if not nachtrag:
                    eintrag["preis_davor"] = float(self.pellet_preis)
            eintrag["vorrat_geschrieben"] = neu is not None
            if nachtrag:
                eintrag["nachtrag"] = True
            while len(bisher) >= MAX_LIEFERUNGEN:
                bisher.remove(min(bisher, key=lambda lieferung: lieferung["datum"]))
            optionen = dict(self.config_entry.options)
            optionen[CONF_LIEFERUNGEN] = [*bisher, eintrag]
            self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)
            if preis and not nachtrag:
                self.pellet_preis_merken(preis)
            self.async_update_listeners()
            await self.async_request_refresh()
            return neu

    async def async_lieferung_zuruecknehmen(self) -> tuple[dict, float | None]:
        """Nimmt die zuletzt eingetragene Pelletlieferung zurück, etwa nach einem Tippfehler.

        Gibt die zurückgenommene Lieferung und den neuen Vorrat zurück.
        Hat die Lieferung den Vorrat an der Anlage nachweislich erhöht
        (vorrat_geschrieben true) und lässt er sich noch schreiben, wird
        ihre Menge wieder abgezogen - nie unter 0 und nie unter die
        untere Grenze der Anlage. Lieferungen aus Versionen bis 0.31.2
        tragen das Merkmal nicht: Ob sie den Vorrat erhöht haben, ist
        unbekannt, also wird nichts abgezogen. Dann kommt als Vorrat None
        zurück, und man stellt ihn am Display richtig. Brachte die
        Lieferung den Pelletpreis und gilt der noch, gilt wieder der
        Preis von davor (preis_davor) - bei älteren Einträgen der der
        letzten verbliebenen Lieferung mit Preis; gibt es keinen, bleibt
        er. Ein Nachtrag hat weder Vorrat noch Pelletpreis geändert, beide
        bleiben auch beim Zurücknehmen, wie sie sind.
        """
        async with self._lieferung_schloss:
            lieferungen = self.lieferungen
            if not lieferungen:
                raise HomeAssistantError("Es ist keine Lieferung eingetragen.")
            letzte = lieferungen[-1]
            neu = None
            if self.vorrat_an_der_anlage and letzte.get("vorrat_geschrieben") is True:
                vorrat = self._vorrat_fuer_lieferung()
                if vorrat is None:
                    raise HomeAssistantError(
                        "Die Anlage meldet gerade keinen Vorrat. Zurückgenommen wurde nichts."
                    )
                untere, _ = self.zahl_grenzen(LAGER_VORRAT_ZAHL)
                neu = max(vorrat - float(letzte["menge"]), untere, 0.0)
                await self.async_zahl_schreiben(LAGER_VORRAT_ZAHL, neu)
            optionen = dict(self.config_entry.options)
            optionen[CONF_LIEFERUNGEN] = lieferungen[:-1]
            self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)
            if (
                letzte.get("preis")
                and not letzte.get("nachtrag")
                and float(letzte["preis"]) == self.pellet_preis
            ):
                frueher = letzte.get("preis_davor")
                if frueher is None:
                    frueher = next(
                        (l["preis"] for l in reversed(lieferungen[:-1]) if l.get("preis")), None
                    )
                if frueher is not None:
                    self.pellet_preis_merken(frueher)
            self.async_update_listeners()
            await self.async_request_refresh()
            return letzte, neu

    @callback
    def fremderzeuger_schwelle_merken(self, grad: float) -> None:
        """Übernimmt die Sperrtemperatur des Fremderzeugers, siehe CONF_FREMDERZEUGER_SCHWELLE.

        Sie steht in den Optionen der Einrichtung. Neu geladen wird dafür
        nichts - der Fremderzeuger bewertet sofort mit dem neuen Wert.
        """
        optionen = dict(self.config_entry.options)
        optionen[CONF_FREMDERZEUGER_SCHWELLE] = float(grad)
        self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)
        if self.fremderzeuger is not None:
            self.fremderzeuger.schwelle_setzen(grad)

    @property
    def kessel_gesperrt(self) -> str | None:
        """Was sich die Sperre für die Taste des Kessels gemerkt hat, siehe CONF_KESSEL_GESPERRT."""
        return self.sperre_gemerkt(KESSEL_TASTE)

    def sperre_gemerkt(self, taste: str) -> str | None:
        """Was sich die Kesselsperre für eine Ein/Aus-Taste gemerkt hat."""
        gemerkt = self.config_entry.options.get(SPERRE_GEMERKT[taste])
        if gemerkt in (KESSEL_GESPERRT_AUSGESCHALTET, KESSEL_GESPERRT_WAR_AUS, KESSEL_GESPERRT_WARTET):
            return gemerkt
        return None

    @callback
    def sperre_merken(self, taste: str, gemerkt: str | None) -> None:
        """Hält fest, ob und wie Home Assistant diesen Brenner gesperrt hat - None hebt es auf.

        Wie das Fassungsvermögen des Lagers steht das in den Optionen der
        Einrichtung. Neu geladen wird dafür nichts; seinen Zustand schreibt
        der Schalter selbst.
        """
        if gemerkt == self.sperre_gemerkt(taste):
            return
        optionen = dict(self.config_entry.options)
        if gemerkt:
            optionen[SPERRE_GEMERKT[taste]] = gemerkt
        else:
            optionen.pop(SPERRE_GEMERKT[taste], None)
        self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)

    def zustand(self, key: str) -> str | None:
        """Ein Textwert als einer der festen Zustände seiner Sensordefinition.

        None ohne Wert oder bei einem Klartext, den die Definition nicht kennt.
        """
        zustaende = self.sensor_defs.get(key, {}).get("zustaende")
        wert = (self.data or {}).get(key)
        if not zustaende or wert is None or not wert.text:
            return None
        return zustaende.get(wert.text.strip().casefold())

    async def async_discover(
        self, fub_name_overrides: dict[str, str], fub_adressen: dict[str, str] | None = None
    ) -> None:
        """Ermittelt einmalig die URIs aller Messwerte dieser Anlage.

        Ohne Menübaum gibt es nichts abzufragen; Home Assistant bekommt
        dann ConfigEntryNotReady und versucht es später erneut. Die
        Zeitprogramme prüft erst zeitprogramme_im_hintergrund_pruefen, nach
        dem Laden - das allein sind rund 90 Anfragen, die den Start sonst um
        über zehn Sekunden verzögern.
        """
        self.von_hand.clear()
        self.merkmale.clear()
        self.ersatzwerte.clear()
        try:
            self.discovered_uris, indices = await async_discover_uris(
                self.client,
                fub_name_overrides,
                self.ueber_kennung,
                self.fub_namen,
                self.zeitprogramm_namen,
                zuordnungen=await self._zuordnungen_pruefen(),
                von_hand=self.von_hand,
                fub_adressen=fub_adressen,
                merkmale=self.merkmale,
                ersatzwerte=self.ersatzwerte,
            )
        except ETAApiError as err:
            raise ConfigEntryNotReady(
                f"Menübaum der Anlage nicht lesbar: {err}"
            ) from err

        await self._kombi_pruefen()
        await self._unbenutztes_entfernen()
        await self._pelletkessel_pruefen()
        self.sensor_defs = build_sensor_defs(
            self.discovered_uris,
            indices,
            self.components,
            fehlende_ausblenden=self.fehlende_ausblenden,
            raeume=self.raeume,
        )
        self.components_without_data = async_check_components(
            self.hass,
            self.config_entry.entry_id,
            self.components,
            set(self.discovered_uris),
        )
        self.api_version = await self.client.async_get_api_version()
        await self._schalter_pruefen()
        await self._entaschen_pruefen()
        await self._pelletteil_pruefen()
        self._hackgut_volumen_pruefen()
        await self._betriebsarten_pruefen()
        await self._thermostate_pruefen()
        await self._raeume_pruefen()
        await self._zahlen_pruefen()
        await self._varset_anlegen()

    async def _zuordnungen_pruefen(self) -> dict[str, str]:
        """Die Zuordnungen von Hand, deren Eintrag noch nach Art und Einheit zum Messwert passt.

        Geprüft hat das schon der Dialog, siehe config_flow.py - aber die
        Anlage kann seither umgebaut sein. Liefert ein Eintrag inzwischen
        etwas anderes, etwa einen Text statt einer Temperatur, gilt seine
        Zuordnung nicht mehr; sie steht dann in zuordnungen_verworfen und
        in der Diagnose. Antwortet die Anlage zu einem Eintrag gerade
        nicht, bleibt seine Zuordnung.
        """
        self.zuordnungen_verworfen = {}
        if not self.zuordnungen:
            return {}
        gelesen = await self.client.async_get_values(self.zuordnungen)
        for key, wert in gelesen.items():
            if not zuordnung.passt(key, wert):
                self.zuordnungen_verworfen[key] = self.zuordnungen[key]
                _LOGGER.warning(
                    "ETA: Die Zuordnung von Hand für %s gilt nicht mehr, der Eintrag %s "
                    "passt nach Art oder Einheit nicht zum Messwert",
                    key,
                    self.zuordnungen[key],
                )
        return {
            key: uri
            for key, uri in self.zuordnungen.items()
            if key not in self.zuordnungen_verworfen
        }

    async def _kombi_pruefen(self) -> None:
        """Nimmt das Warmwasser eines Puffers heraus, der kein Kombispeicher ist.

        Den Warmwasserbereich führt ein Puffer im Menübaum auch ohne
        Kombispeicher. Eingerichtet ist er, wenn seine Solltemperatur eine
        Einheit meldet - dasselbe Merkmal wie bei den Ladezeiten, siehe
        _programm_eingerichtet. Eine alte Regelung beantwortet diese Frage
        nicht. Dort zählt, ob ein Frischwassermodul das Warmwasser macht,
        denn dann braucht der Puffer kein eigenes. Ohne Solltemperatur im
        Menübaum oder ohne Antwort der Anlage bleiben die Werte stehen.
        Ebenso, was der Nutzer von Hand zugeordnet hat.
        """
        frischwasser = any(
            komponente in self.components and self.frischwassermodul(komponente) for komponente in WARMWASSER_SPEICHER
        )
        for komponente in PUFFER_SPEICHER:
            schluessel = [
                key
                for key in (f"{komponente}_warmwasser", f"{komponente}_warmwasser_zustand")
                if key in self.discovered_uris and key not in self.von_hand
            ]
            if frischwasser and f"{komponente}_warmwasser" in self.ersatzwerte:
                for key in schluessel:
                    del self.discovered_uris[key]
                continue
            soll = next(
                (
                    info["soll_uri"]
                    for info in self.zeitprogramm_namen.values()
                    if info.get("komponente") == komponente and info.get("soll_uri")
                ),
                None,
            )
            if not schluessel or komponente not in self.components or soll is None:
                continue
            [beschreibung] = await self._varinfos([soll])
            if beschreibung is not None and not beschreibung.get("unit"):
                for key in schluessel:
                    del self.discovered_uris[key]
                _LOGGER.info(
                    "ETA: %s ist kein Kombispeicher, die Solltemperatur seines "
                    "Warmwasserbereichs hat keine Einheit",
                    komponente,
                )

    async def _unbenutztes_entfernen(self) -> None:
        """Nimmt heraus, was die Heizung im Menü führt, aber nicht nutzt, siehe UNBENUTZT.

        Das betrifft externe Anforderungen, denn es gibt mehrere Arten: Eine
        fordert über einen Kontakt an, eine andere mit einer Temperatur oder
        einer Leistung, und nicht jede hat eine eigene Pumpe. Ebenso die
        Ersatzwerte einer alten Regelung, etwa eine Zirkulation, die nicht
        aktiviert ist, und Fühler, die nicht jede Anlage hat, siehe
        WAHLWEISE. Auch ein Raum einer Einzelraumregelung nutzt nicht alles,
        was er im Menü führt. Antwortet die Anlage zu einem Menüpunkt gerade nicht,
        bleibt er, ebenso, was der Nutzer von Hand zugeordnet hat.
        """
        vorhanden = {*(EXTERNE_ANFORDERUNGEN.keys() & set(self.components)), *self.raeume}
        gelesen = await self.client.async_get_values(
            {
                key: uri
                for key, uri in self.discovered_uris.items()
                if key not in self.von_hand
                and (
                    key in self.ersatzwerte
                    or key in WAHLWEISE
                    or key in WAHLWEISE["solar_kollektor_2"]
                    or SENSORS.get(key, {}).get("component") in vorhanden
                )
            }
        )
        for key, wert in gelesen.items():
            ohne_fuehler = key in WAHLWEISE and wert.value is None and not wert.unit
            if wert.text.strip() not in UNBENUTZT and not ohne_fuehler:
                continue
            for weg in (key, *WAHLWEISE.get(key, ())):
                if weg not in self.von_hand:
                    self.discovered_uris.pop(weg, None)

    async def _pelletkessel_pruefen(self) -> None:
        """Liest, ob ein Pelletkessel ein PU oder ein PC ist und ob er noch ganz grau ist.

        Beide haben denselben Funktionsblock. Es unterscheidet sie die
        Leistung, siehe const.PC_AB_KW. Nennt die Heizung sie nicht, zeigt
        es der Tagesbehälter, siehe _tagesbehaelter_pruefen.

        Seit 2016 sind sie vorn dunkelgrau und gelb, vorher waren sie rundum
        grau. Die Designvariante sagt dazu "seit Anfang" oder nennt ein
        Jahr, etwa "ab 2016". Schweigt die Heizung, bleibt es bei den
        heutigen Farben. Nur eine Regelung, die sich nicht mehr
        aktualisieren lässt, gehört im Normalfall zu einem grauen Kessel,
        siehe uri_discovery.ANGEFORDERTE_LEISTUNG.
        """
        self.kessel_ist_pc = None
        self.kessel_ganz_grau = not self.merkmale.keys() & {"ausgaenge", "angefordert"}
        if self.kesselart != "pellets":
            return
        gelesen = await self.client.async_get_values(
            {merkmal: self.merkmale[merkmal][0] for merkmal in ("leistung", "design") if merkmal in self.merkmale}
        )
        leistung, design = gelesen.get("leistung"), gelesen.get("design")
        if self._kesselblock[-1][:-1] in GROSSE_PELLETKESSEL:
            self.kessel_ist_pc = True
        elif leistung is not None and leistung.unit == "kW" and leistung.value:
            self.kessel_ist_pc = leistung.value >= PC_AB_KW
        elif self.config_entry.options.get(CONF_PC_ERKANNT):
            self.kessel_ist_pc = True
        if design is not None and design.is_text and design.text.strip(" -x"):
            self.kessel_ganz_grau = re.search(r"\b20\d\d\b", design.text) is None

    def _tagesbehaelter_pruefen(self, gelesen: dict[str, ETAValue]) -> None:
        """Erkennt einen PC daran, dass sein Tagesbehälter mehr fasst als der eines PU.

        Nötig ist das nur, wenn die Heizung die Leistung nicht nennt. Ein
        fast leerer Behälter beweist nichts, auch der des PC wird leer.
        Deshalb wird ein PC in den Optionen gemerkt, siehe CONF_PC_ERKANNT.
        """
        if self.kessel_ist_pc is not None or self.kesselart != "pellets":
            return
        inhalt = gelesen.get("pellet_tagesbehälter")
        if inhalt is None or inhalt.unit != "kg" or (inhalt.value or 0) <= PC_AB_KG:
            return
        self.kessel_ist_pc = True
        self.hass.config_entries.async_update_entry(
            self.config_entry, options={**self.config_entry.options, CONF_PC_ERKANNT: True}
        )
        async_dispatcher_send(self.hass, GEAENDERT)

    def _pumpen_umsetzen(self, werte: dict[str, ETAValue]) -> dict[str, ETAValue]:
        """Nennt jede Pumpe "Ein" oder "Aus", auch wenn die Heizung es nur über einen Ersatz sagt, siehe pumpen.py."""
        return {key: ein_oder_aus(self.discovered_uris.get(key, ""), wert) for key, wert in werte.items()}

    @staticmethod
    def _ohne_waermemessung(werte: dict[str, ETAValue]) -> None:
        """Lässt Leistung und Ertrag des Kessels weg, wenn er seine Wärme gar nicht misst.

        Dann zeigt die Heizung bei allen dreien "xxx", auch bei der Energie.
        Misst er, blendet sie Leistung und Ertrag manchmal nur aus, und die
        Zahl dahinter gilt, siehe api._ohne_messwert.
        """
        energie = werte.get("kessel_waermemenge")
        if energie is not None and energie.value is not None:
            return
        for key in ("kessel_waermeleistung", "kessel_ertrag_heute"):
            wert = werte.get(key)
            if wert is not None and wert.text.strip().casefold() == "xxx":
                werte[key] = ETAValue(None, wert.text, wert.unit, False, wert.dec_places)

    def funktionsblock(self, komponente: str) -> str:
        """Wie der Funktionsblock dieser Komponente an der Anlage heißt.

        So, wie er im Menübaum steht. Wurde er nicht gefunden oder hat die
        Komponente keinen, der Name der Komponente.
        """
        rollen = COMPONENTS[komponente]["roles"]
        return (self.fub_namen.get(rollen[0]) if rollen else None) or COMPONENTS[komponente]["name"]

    def name_am_display(self, komponente: str) -> str | None:
        """Wie jemand diesen Heizkreis oder diese externe Anforderung dort genannt hat, etwa "HK Bernd", sonst None.

        Ein Raum einer Einzelraumregelung heißt immer wie am Display.
        """
        if komponente in RAEUME:
            return (self.fub_namen.get(komponente) or "").strip() or None
        if komponente not in HEIZKREISE and komponente not in EXTERNE_ANFORDERUNGEN:
            return None
        name = self.fub_namen.get(COMPONENTS[komponente]["roles"][0])
        return name.strip() if eigener_name(name) else None

    def _volumen_der_anlage(self, komponente: str) -> float | None:
        """Das Gesamtvolumen, wie die Anlage es meldet, in Litern.

        Unplausible Werte - kein Puffer hat unter 50 oder über 100000
        Liter - gelten als unbekannt.
        """
        wert = (self.data or {}).get(f"{komponente}_volumen")
        try:
            liter = float(wert.value) if wert is not None else None
        except (TypeError, ValueError):
            return None
        return liter if liter is not None and 50 <= liter <= 100000 else None

    def puffer_volumen_an_der_anlage(self, komponente: str) -> bool:
        """Schreibt das Zahlenfeld "Puffervolumen" dieses Puffers an die Anlage?

        Nur, wenn sie das Gesamtvolumen als beschreibbar meldet, siehe
        _zahlen_pruefen. Sonst merkt es sich seinen Wert in Home Assistant.
        """
        return puffer_volumen_zahl(komponente) in self.zahl_defs

    def puffer_volumen_eigen(self, komponente: str) -> float | None:
        """Die Liter, die nur Home Assistant kennt - None, wenn keine gelten.

        Sie gelten nicht, solange das Zahlenfeld an die Anlage schreibt:
        Dann zählt allein, was dort steht.
        """
        eingetragen = self.puffer_volumen_eingetragen.get(komponente, 0.0)
        if self.puffer_volumen_an_der_anlage(komponente) or eingetragen <= 0:
            return None
        return eingetragen

    def _volumen_mit_quelle(self, komponente: str) -> tuple[float | None, str | None]:
        """Das Volumen eines Puffers in Litern und woher es stammt.

        "Home Assistant" sind die Liter, die der Nutzer eingetragen hat,
        siehe puffer_volumen_eigen. Sie gehen vor. "Anlage" ist das
        Gesamtvolumen, das ein PufferFlex meldet. Der ältere Funktionsblock
        "Puffer" führt keines - dort gibt es nur eingetragene Liter.
        """
        if komponente not in self.components:
            return None, None
        eigen = self.puffer_volumen_eigen(komponente)
        if eigen is not None:
            return eigen, "Home Assistant"
        von_der_anlage = self._volumen_der_anlage(komponente)
        if von_der_anlage is not None:
            return von_der_anlage, "Anlage"
        return None, None

    def volumen(self, komponente: str = "puffer") -> float | None:
        """Das Volumen eines Puffers in Litern, siehe _volumen_mit_quelle."""
        return self._volumen_mit_quelle(komponente)[0]

    def volumen_quelle(self, komponente: str = "puffer") -> str | None:
        """Woher das Volumen eines Puffers stammt: "Anlage" oder "Home Assistant"."""
        return self._volumen_mit_quelle(komponente)[1]

    @callback
    def puffer_volumen_merken(self, komponente: str, liter: float) -> None:
        """Merkt sich das Volumen eines Puffers in Home Assistant, 0 verwirft es.

        Der Wert steht in den Optionen der Einrichtung, unter demselben
        Schlüssel wie bei der Einrichtung, siehe puffer_volumen_schluessel.
        Auch die 0 wird gespeichert: Sonst gälte wieder ein Wert aus der
        Ersteinrichtung. Neu geladen wird dafür nichts - die Prognose
        rechnet beim nächsten Lauf mit dem neuen Wert.
        """
        self.puffer_volumen_eingetragen[komponente] = max(0.0, float(liter))
        optionen = dict(self.config_entry.options)
        optionen[puffer_volumen_schluessel(komponente)] = self.puffer_volumen_eingetragen[komponente]
        self.hass.config_entries.async_update_entry(self.config_entry, options=optionen)
        self.async_update_listeners()

    @callback
    def puffer_volumen_geschrieben(self, komponente: str, davor: float | None, liter: float) -> None:
        """Meldet, dass das Gesamtvolumen an der Anlage geändert wurde.

        Das Gesamtvolumen ist eine Einstellung der Anlage - eine Änderung
        soll niemand übersehen. Die Meldung nennt den Wert von vorher,
        damit er sich zurückstellen lässt. Ein in Home Assistant gemerkter
        Wert gilt daneben nicht mehr und wird verworfen.
        """
        if self.puffer_volumen_eingetragen.get(komponente, 0.0) > 0:
            self.puffer_volumen_merken(komponente, 0)
        vorher = "" if davor is None else f" Vorher standen dort {davor:g} l."
        persistent_notification.async_create(
            self.hass,
            f"Das Gesamtvolumen von „{self.funktionsblock(komponente)}“ steht an der Heizung "
            f"jetzt auf {liter:g} l.{vorher} Die Heizung rechnet nun mit diesem Wert.",
            title="Puffervolumen an der Heizung geändert",
            notification_id=f"{DOMAIN}_{self.config_entry.entry_id}_{puffer_volumen_zahl(komponente)}",
        )

    @property
    def puffer_volumen(self) -> float | None:
        """Das Volumen des ersten Puffers."""
        return self.volumen("puffer")

    @property
    def puffer_mit_volumen(self) -> set[str]:
        """Die angekreuzten Puffer mit Volumen - von der Anlage oder eingetragen."""
        return {
            k
            for k in PUFFER_SPEICHER
            if k in self.components
            and (
                self.sensor_defs.get(f"{k}_volumen", {}).get("uri")
                or self.puffer_volumen_eingetragen.get(k, 0.0) > 0
            )
        }

    @property
    def puffer_mit_berechnetem_ladezustand(self) -> list[str]:
        """Die angekreuzten Puffer, deren Ladezustand aus den Fühlern gerechnet wird.

        Das sind Puffer, für die die Anlage keinen Ladezustand führt, aber
        mindestens zwei Fühler: der ältere Funktionsblock "Puffer" mit
        seinen zwei Fühlern ab Werk. PufferFlex meldet seinen Ladezustand
        selbst, der ältere Puffer mit zusätzlichen Fühlern ebenfalls. Mit
        nur einem Fühler wäre es bloß dessen Temperatur in anderer Einheit.
        """
        return [
            k
            for k in PUFFER_SPEICHER
            if k in self.components
            and f"{k}_ladezustand" not in self.discovered_uris
            and len(puffer_fuehler_schluessel(self.discovered_uris, k)) >= 2
        ]

    async def _async_update_data(self) -> dict[str, ETAValue]:
        """Liest alle bekannten Messwerte und mischt sie in den Bestand.

        Werte einzeln fehlgeschlagener Abfragen bleiben erhalten, damit ein
        einzelner Timeout einen Sensor nicht kurzzeitig auf "Unbekannt"
        springen lässt.
        """
        uris = self.abfragbare_uris
        if not uris:
            raise UpdateFailed("Keine abfragbaren Messwerte bekannt")

        async with self._lese_sperre:
            values = self._pumpen_umsetzen(await self._werte_lesen(uris))

        if not values:
            raise UpdateFailed(
                f"ETA Heizung unter {self.client.base_url} nicht erreichbar "
                f"(0/{len(uris)} Werte gelesen)"
            )

        self._foerdern_merken(values)
        await self._fehler_lesen()

        for key in uris:
            if key in values:
                self.fehlzyklen.pop(key, None)
            else:
                self.fehlzyklen[key] = self.fehlzyklen.get(key, 0) + 1

        merged = dict(self.data or {})
        merged.update(values)
        self._ohne_waermemessung(merged)
        self._tagesbehaelter_pruefen(values)
        if self.data is None:
            merged.update(await self._weitere_portion())
        return merged

    def weitere_werte_setzen(
        self, eintraege: list[dict] | None, je_abfrage: Any = None, abstand: Any = None
    ) -> None:
        """Übernimmt die frei gewählten Werte und ihren Takt aus der Einrichtung, siehe weitere_werte.py."""
        self.weitere_werte = {
            weitere.schluessel(eintrag["uri"]): eintrag for eintrag in weitere.gewaehlte(eintraege)
        }
        self.weitere_je_abfrage = weitere.je_abfrage(je_abfrage)
        abfrageintervall = self.update_interval.total_seconds() if self.update_interval else 0
        self.weitere_intervall = float(weitere.intervall(abstand, abfrageintervall))
        self._weitere_portionen = weitere.portionen(
            {key: eintrag["uri"] for key, eintrag in self.weitere_werte.items()},
            self.weitere_je_abfrage,
        )
        self._weitere_dran = 0
        self._weitere_gelesen = set()

    @property
    def weitere_abfrage_alle(self) -> float:
        """Alle wie viele Sekunden ein weiterer Wert gelesen wird."""
        return weitere.abfrage_alle(
            len(self.weitere_werte), self.weitere_intervall, self.weitere_je_abfrage
        )

    def weiterer_wert_alle(self, key: str) -> float:
        """Alle wie viele Sekunden dieser eine weitere Wert gelesen wird.

        Ein schnell gelesener kommt im Takt der schnellen Abfrage, solange
        sie läuft - also kürzer eingestellt ist als das Abfrageintervall.
        """
        schnell = float(self.schnell_intervall or 0)
        voll = self.update_interval.total_seconds() if self.update_interval else 0
        if self.weitere_werte.get(key, {}).get("schnell") and 0 < schnell < voll:
            return schnell
        return self.weitere_abfrage_alle

    @property
    def weitere_abstand(self) -> float:
        """Sekunden bis zur nächsten Abfrage der weiteren Werte.

        Bis nach dem Start jede Portion einmal gelesen ist, kommen sie im
        Abstand von weitere_werte.ANLAUF - sonst bliebe ein Sensor der
        letzten Portion ein Vielfaches des eingestellten Abstands ohne Wert.
        """
        if len(self._weitere_gelesen) < len(self._weitere_portionen):
            return min(float(weitere.ANLAUF), self.weitere_intervall)
        return self.weitere_intervall

    def _weitere_name(self, nummer: int) -> str:
        """So heißt der Variablensatz einer Portion weiterer Werte auf der Anlage."""
        return f"hw{nummer}{self.config_entry.entry_id}"[:32]

    async def async_weitere_lesen(self) -> None:
        """Liest die nächste Portion der weiteren Werte und gibt sie an die Sensoren weiter.

        Im eigenen Takt, siehe weitere_abstand. Ist die Anlage gerade nicht
        erreichbar, ruht die Abfrage: Die volle Abfrage merkt, wenn sie
        wieder da ist.
        """
        if self.data is None or self._weitere_beendet or not self._weitere_portionen:
            return
        if not self.last_update_success:
            return
        gelesen = await self._weitere_portion()
        self.data = {**self.data, **gelesen}
        self.volle_abfrage = False
        try:
            self.async_update_listeners()
        finally:
            self.volle_abfrage = True

    async def _weitere_portion(self) -> dict[str, ETAValue]:
        """Liest die Portion, die reihum dran ist.

        Getrennt von den festen Werten: Scheitert eine Portion, bleiben
        die festen davon unberührt. Was ausbleibt, zählt wie bei ihnen -
        nach VERALTET_AB Malen in Folge gilt der Sensor als nicht
        erreichbar.
        """
        if not self._weitere_portionen:
            return {}
        nummer = self._weitere_dran % len(self._weitere_portionen)
        self._weitere_dran = nummer + 1
        portion = self._weitere_portionen[nummer]
        async with self._lese_sperre:
            gelesen = await self._portion_lesen(nummer, portion)
        self._weitere_gelesen.add(nummer)
        for key in portion:
            if key in gelesen:
                self.fehlzyklen.pop(key, None)
            else:
                self.fehlzyklen[key] = self.fehlzyklen.get(key, 0) + 1
        return gelesen

    async def _portion_lesen(self, nummer: int, portion: dict[str, str]) -> dict[str, ETAValue]:
        """Liest eine Portion mit einer Anfrage über ihren eigenen Variablensatz.

        Er wird beim ersten Mal angelegt und neu, wenn die Anlage ihn nicht
        mehr kennt - sie hält ihn nur im Arbeitsspeicher. Geht es über den
        Variablensatz nicht, wird die Portion einzeln gelesen und der Satz
        beim nächsten Mal neu versucht.
        """
        name = self._weitere_name(nummer)
        try:
            if nummer not in self._weitere_saetze:
                await self._satz_anlegen(name, list(portion.values()))
                self._weitere_saetze.add(nummer)
            try:
                nach_uri = await self.client.async_get_varset(name)
            except ETANotFoundError:
                await self._satz_anlegen(name, list(portion.values()))
                nach_uri = await self.client.async_get_varset(name)
        except ETAApiError as err:
            self._weitere_saetze.discard(nummer)
            _LOGGER.debug("ETA: weitere Werte, Portion %d einzeln gelesen (%s)", nummer + 1, err)
            return await self.client.async_get_values(portion)
        return {key: nach_uri[uri] for key, uri in portion.items() if uri in nach_uri}

    async def _satz_anlegen(self, name: str, uris: list[str]) -> None:
        """Legt einen Variablensatz an, wenn er nicht schon mit genau diesen Werten auf der Anlage steht."""
        try:
            vorhanden = set(await self.client.async_get_varset(name))
        except ETAApiError:
            vorhanden = set()
        if vorhanden != set(uris):
            await self.client.async_delete_varset(name)
            await self.client.async_create_varset(name, uris)

    async def _werte_lesen(self, uris: dict[str, str]) -> dict[str, ETAValue]:
        """Liest alle Messwerte, wenn möglich mit einer einzigen Anfrage.

        Ist ein Variablensatz, der schon Werte geliefert hat, verschwunden -
        etwa nach einem Neustart der Anlage -, wird er sofort neu angelegt
        und dieser Durchgang einzeln gelesen. Scheitert das Anlegen oder
        liefert ein frisch angelegter Satz nichts, folgt der nächste Versuch
        erst nach VARSET_WARTEZYKLEN Abfragen.
        """
        if not self._varset_bereit:
            if self._varset_wartezyklen > 0:
                self._varset_wartezyklen -= 1
            else:
                await self._varset_anlegen()

        if self._varset_bereit:
            try:
                nach_uri, self._varset_gelesen = self._varset_gelesen, None
                if nach_uri is None:
                    nach_uri = await self.client.async_get_varset(self._varset_name)
            except ETAApiError as err:
                self._varset_bereit = False
                if self._varset_bewaehrt:
                    _LOGGER.info("ETA: Variablensatz neu anlegen (%s)", err)
                    await self._varset_anlegen()
                    self._varset_gelesen = None
                else:
                    _LOGGER.info("ETA: Variablensatz nicht lesbar (%s)", err)
                    self._varset_wartezyklen = VARSET_WARTEZYKLEN
            else:
                werte = {
                    key: nach_uri[uri] for key, uri in uris.items() if uri in nach_uri
                }
                if werte:
                    self._varset_bewaehrt = True
                    return werte
                _LOGGER.info("ETA: Variablensatz lieferte nichts, lese einzeln")
                self._varset_bereit = False
                self._varset_wartezyklen = VARSET_WARTEZYKLEN

        return await self.client.async_get_values(uris)

    async def _fehler_lesen(self) -> None:
        """Holt die aktiven Fehler; ein Fehlschlag kippt den Zyklus nicht.

        Bei einem Abfrageintervall unter FEHLER_ABSTAND nicht in jedem Zyklus.
        """
        if not self.enable_errors:
            return
        jetzt = time.monotonic()
        kurz = self.update_interval is not None and (
            self.update_interval.total_seconds() < FEHLER_ABSTAND
        )
        if kurz and jetzt - self._fehler_gelesen < FEHLER_ABSTAND:
            return
        self._fehler_gelesen = jetzt
        try:
            neu = await self.client.async_get_errors()
        except ETAApiError as err:
            _LOGGER.debug("ETA: Fehlerliste nicht lesbar: %s", err)
            return
        stoerungen = [meldung for meldung in neu if meldung.ist_stoerung]
        if self._fehler_bekannt:
            logbuch.stoerungen_vergleichen(
                self.hass,
                self.config_entry.entry_id,
                [*self.errors, *self.quittiert],
                stoerungen,
            )
        self._fehler_bekannt = True
        await self.quittierungen.abgleichen(stoerungen)
        self.stoerungen_ordnen(stoerungen)
        self.hinweise = [meldung for meldung in neu if not meldung.ist_stoerung]

    def stoerungen_ordnen(self, stoerungen: list[ETAError]) -> None:
        """Trennt, was zählt, von dem, was in Home Assistant quittiert ist."""
        self.errors = [fehler for fehler in stoerungen if fehler not in self.quittierungen]
        self.quittiert = [fehler for fehler in stoerungen if fehler in self.quittierungen]
