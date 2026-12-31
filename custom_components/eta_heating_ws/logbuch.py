"""Einträge im Logbuch von Home Assistant: Störungen und Änderungen an der Heizung.

Die Webservices nennen nur die Störungen, die gerade anstehen - keinen
Verlauf. Die Integration schreibt deshalb selbst mit: Beginn und Ende
jeder Störung und jede Änderung, die Home Assistant an die Heizung
schickt, mit Person, altem und neuem Wert. Das Logbuch hält die Einträge
so lange wie die übrige Geschichte von Home Assistant, ab Werk 10 Tage.

Nicht eingetragen wird die Raumtemperatur, die Home Assistant
regelmäßig an einen Heizkreis schickt, siehe raumfuehler.py - sie würde
das Logbuch füllen, ohne dass jemand etwas geändert hat.

Die Einträge gehen als Ereignis "logbook_entry" auf den Bus, genau wie
bei der Aktion "Logbuch: Eintrag erstellen". Läuft das Logbuch nicht,
verfällt das Ereignis folgenlos.
"""

from __future__ import annotations

import functools
import inspect
import logging
import re
from datetime import date
from typing import Any

from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

EREIGNIS = "logbook_entry"
"""Das Ereignis, aus dem das Logbuch von Home Assistant seine Einträge liest."""

TEXTE = {
    "de": {
        "stoerung": "Störung",
        "beginnt": "beginnt",
        "vorbei": "vorbei",
        "quittiert": "in Home Assistant quittiert, an der Heizung steht sie weiter an",
        "quittierung_zurueck": "Quittierung in Home Assistant zurückgenommen",
        "gestellt": "von {alt} auf {neu} gestellt",
        "gesetzt": "auf {neu} gestellt",
        "gedrueckt": "gedrückt",
        "nicht_uebernommen": "steht an der Heizung auf {stand}, der Befehl wurde nicht übernommen",
        "von": " – {wer}",
        "automation": "Automation oder Skript",
        "ein": "Ein",
        "aus": "Aus",
        "sperre": "Kessel sperren",
        "plan": "Aschebox-Plan",
        "kessel": "Kessel",
        "pelletbrenner": "Pelletbrenner",
        "entaschen": "Entaschen",
        "zeitprogramm": "Zeitprogramm",
        "tage_geaendert": "{tage} geändert",
        "lager": "Pelletlager",
        "geliefert": "Lieferung über {menge} eingetragen",
        "nachgetragen": "Lieferung vom {datum} über {menge} nachgetragen",
        "zurueckgenommen": "Lieferung über {menge} zurückgenommen",
    },
    "en": {
        "stoerung": "Fault",
        "beginnt": "started",
        "vorbei": "ended",
        "quittiert": "acknowledged in Home Assistant, still active on the heating system",
        "quittierung_zurueck": "acknowledgement in Home Assistant withdrawn",
        "gestellt": "changed from {alt} to {neu}",
        "gesetzt": "set to {neu}",
        "gedrueckt": "pressed",
        "nicht_uebernommen": "is {stand} on the heating system, the command was not accepted",
        "von": " – {wer}",
        "automation": "automation or script",
        "ein": "On",
        "aus": "Off",
        "sperre": "Boiler lock",
        "plan": "Ash box plan",
        "kessel": "Boiler",
        "pelletbrenner": "Pellet burner",
        "entaschen": "De-ashing",
        "zeitprogramm": "Time program",
        "tage_geaendert": "{tage} changed",
        "lager": "Pellet store",
        "geliefert": "delivery of {menge} entered",
        "nachgetragen": "earlier delivery of {menge} from {datum} added",
        "zurueckgenommen": "delivery of {menge} taken back",
    },
}


def texte(hass: HomeAssistant | None) -> dict[str, str]:
    """Die Texte in der Sprache von Home Assistant, Deutsch oder sonst Englisch."""
    sprache = (getattr(getattr(hass, "config", None), "language", None) or "de").split("-")[0]
    return TEXTE.get(sprache, TEXTE["en"])


def _nie_stoerend(funktion):
    """Ein Logbuch-Eintrag darf nie einen Befehl an die Heizung scheitern lassen.

    Geht beim Eintragen etwas schief, steht es nur im Debug-Protokoll.
    """
    if inspect.iscoroutinefunction(funktion):

        @functools.wraps(funktion)
        async def asynchron(*args, **kwargs):
            try:
                return await funktion(*args, **kwargs)
            except Exception:
                _LOGGER.debug("ETA: Logbuch-Eintrag nicht möglich", exc_info=True)
                return None

        return asynchron

    @functools.wraps(funktion)
    def synchron(*args, **kwargs):
        try:
            return funktion(*args, **kwargs)
        except Exception:
            _LOGGER.debug("ETA: Logbuch-Eintrag nicht möglich", exc_info=True)
            return None

    return synchron


def eintragen(
    hass: HomeAssistant,
    name: str,
    nachricht: str,
    entity_id: str | None = None,
    context: Context | None = None,
) -> None:
    """Schreibt einen Eintrag ins Logbuch, auf Wunsch bei einer Entität."""
    daten: dict[str, Any] = {"name": name, "message": nachricht, "domain": DOMAIN}
    if entity_id:
        daten["entity_id"] = entity_id
    hass.bus.async_fire(EREIGNIS, daten, context=context)


def _schluessel(fehler) -> tuple[str, str, str]:
    """Woran eine Störung wiedererkannt wird: Funktionsblock, Meldung und ihr Beginn laut Anlage.

    Zahlen in der Meldung zählen nicht mit: Manche nennen einen Messwert
    ("Wasserdruck zu niedrig 0,00 bar"). Ändert er sich, während die
    Störung ansteht, ist es dieselbe Störung - kein "vorbei" und neues
    "beginnt".
    """
    return (fehler.fub, re.sub(r"[0-9.,]+", "0", fehler.msg or ""), fehler.time)


def _stoerung_text(fehler, was: str) -> str:
    """Eine Störung mit dem, was mit ihr geschehen ist: "Kessel: Aschebox voll – beginnt"."""
    return " – ".join(filter(None, [f"{fehler.fub}: {fehler.msg}" if fehler.fub else fehler.msg, was]))


def _stoerungsmelder(hass: HomeAssistant, entry_id: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"eta_static_{entry_id}_stoerung"
    )


@_nie_stoerend
async def stoerung_quittiert(
    hass: HomeAssistant, entry_id: str, fehler, quittiert: bool, context: Context | None
) -> None:
    """Trägt ein, wer eine Störung nur in Home Assistant quittiert oder das zurückgenommen hat."""
    t = texte(hass)
    nachricht = _stoerung_text(fehler, t["quittiert" if quittiert else "quittierung_zurueck"])
    person = await wer(hass, context)
    if person:
        nachricht += t["von"].format(wer=person)
    eintragen(hass, t["stoerung"], nachricht, _stoerungsmelder(hass, entry_id), context)


@_nie_stoerend
def stoerungen_vergleichen(hass: HomeAssistant, entry_id: str, vorher: list, jetzt: list) -> None:
    """Trägt ein, welche Störungen seit der letzten Abfrage begonnen haben und welche vorbei sind.

    Die Einträge stehen beim Störungsmelder, damit man sie auch auf
    dessen Seite findet.
    """
    t = texte(hass)
    alt = {_schluessel(fehler): fehler for fehler in vorher}
    neu = {_schluessel(fehler): fehler for fehler in jetzt}
    melder = _stoerungsmelder(hass, entry_id)

    for schluessel, fehler in neu.items():
        if schluessel not in alt:
            eintragen(hass, t["stoerung"], _stoerung_text(fehler, t["beginnt"]), melder)
    for schluessel, fehler in alt.items():
        if schluessel not in neu:
            eintragen(hass, t["stoerung"], _stoerung_text(fehler, t["vorbei"]), melder)


async def wer(hass: HomeAssistant, context: Context | None) -> str:
    """Wer eine Änderung ausgelöst hat: der Name der Person oder "Automation oder Skript".

    Eine Person steht im Kontext, wenn sie selbst getippt hat - in der
    Karte, in einem Dashboard oder in der App. Ohne Person kam der
    Befehl aus einer Automation oder einem Skript. Ganz ohne Kontext
    bleibt es leer.
    """
    if context is None:
        return ""
    if context.user_id:
        try:
            person = await hass.auth.async_get_user(context.user_id)
        except Exception:
            _LOGGER.debug("ETA: Person zum Kontext nicht gefunden", exc_info=True)
            person = None
        if person is not None and person.name:
            return person.name
        return ""
    return texte(hass)["automation"]


def zahl_text(hass: HomeAssistant, wert: float | None, einheit: str | None = None) -> str:
    """Eine Zahl, wie man sie liest: mit Tausenderpunkt, ohne überflüssige Nullen, im Deutschen mit Komma."""
    if wert is None:
        return "-"
    text = format(float(wert), ",.2f").rstrip("0").rstrip(".")
    if texte(hass) is TEXTE["de"]:
        text = text.translate(str.maketrans({",": ".", ".": ","}))
    return f"{text} {einheit}".strip() if einheit else text


def ein_aus(hass: HomeAssistant, an: bool | None) -> str:
    """Ein oder Aus in der Sprache von Home Assistant."""
    if an is None:
        return "-"
    return texte(hass)["ein" if an else "aus"]


async def option_text(hass: HomeAssistant, translation_key: str | None, option: str | None) -> str:
    """Eine Auswahl, wie sie in Home Assistant heißt - etwa "Automatik" statt "automatik"."""
    if not option:
        return "-"
    try:
        uebersetzt = await async_get_translations(
            hass, hass.config.language or "de", "entity", {DOMAIN}
        )
    except Exception:
        _LOGGER.debug("ETA: Übersetzungen nicht lesbar", exc_info=True)
        uebersetzt = {}
    return uebersetzt.get(
        f"component.{DOMAIN}.entity.select.{translation_key}.state.{option}", option
    )


def _bei(hass: HomeAssistant, plattform: str, unique_id: str, ersatz: str) -> tuple[str | None, str]:
    """Entität und angezeigter Name zu einer unique_id - ohne Entität der Ersatzname."""
    entity_id = er.async_get(hass).async_get_entity_id(plattform, DOMAIN, unique_id)
    stand = hass.states.get(entity_id) if entity_id else None
    return entity_id, (getattr(stand, "name", None) or ersatz)


@_nie_stoerend
def nicht_uebernommen(entitaet, stand: str) -> None:
    """Trägt ein, dass die Anlage einen Schaltbefehl nicht übernommen hat, siehe switch.Gegenkontrolle."""
    hass = entitaet.hass
    if hass is None or getattr(hass, "bus", None) is None:
        return
    zustand = hass.states.get(entitaet.entity_id) if entitaet.entity_id else None
    name = getattr(zustand, "name", None) or _eigener_name(entitaet)
    eintragen(hass, name, texte(hass)["nicht_uebernommen"].format(stand=stand), entitaet.entity_id)


@_nie_stoerend
def kessel_geschaltet(hass: HomeAssistant, entry_id: str, ein: bool, durch: str) -> None:
    """Trägt ein, dass Home Assistant selbst den Kessel geschaltet hat.

    durch: "sperre" oder "plan" - die Kesselsperre oder der
    Aschebox-Plan, siehe switch.Kesselsperre und aschebox.py.
    """
    t = texte(hass)
    entity_id, name = _bei(hass, "switch", f"eta_switch_{entry_id}_kessel_schalter", t["kessel"])
    nachricht = t["gestellt"].format(alt=ein_aus(hass, not ein), neu=ein_aus(hass, ein))
    eintragen(hass, name, nachricht + t["von"].format(wer=t[durch]), entity_id)


@_nie_stoerend
def pelletbrenner_geschaltet(hass: HomeAssistant, entry_id: str, ein: bool, durch: str = "plan") -> None:
    """Trägt ein, dass Home Assistant selbst am SH TWIN den Pelletbrenner geschaltet hat.

    durch wie bei kessel_geschaltet. Der Eintrag steht beim Schalter des Pelletbrenners.
    """
    t = texte(hass)
    entity_id, _name = _bei(hass, "switch", f"eta_switch_{entry_id}_twin_schalter", t["pelletbrenner"])
    nachricht = t["gestellt"].format(alt=ein_aus(hass, not ein), neu=ein_aus(hass, ein))
    eintragen(hass, t["pelletbrenner"], nachricht + t["von"].format(wer=t[durch]), entity_id)


@_nie_stoerend
def entaschen_gedrueckt(hass: HomeAssistant, entry_id: str) -> None:
    """Trägt ein, dass der Aschebox-Plan die Entaschentaste gedrückt hat."""
    t = texte(hass)
    entity_id, name = _bei(hass, "button", f"eta_static_{entry_id}_kessel_entaschen", t["entaschen"])
    eintragen(hass, name, t["gedrueckt"] + t["von"].format(wer=t["plan"]), entity_id)


@_nie_stoerend
async def lieferung(
    hass: HomeAssistant,
    entry_id: str,
    menge: float,
    was: str,
    context: Context | None,
    datum: date | None = None,
) -> None:
    """Trägt eine Pelletlieferung ein - oder dass sie nachgetragen oder zurückgenommen wurde.

    was: "geliefert", "nachgetragen" oder "zurueckgenommen". Den Tag der
    Lieferung nennt nur der Nachtrag, er liegt in der Vergangenheit.
    Der Eintrag steht beim Pelletpreis, der die Lieferungen führt.
    """
    t = texte(hass)
    entity_id, _ = _bei(hass, "number", f"eta_static_{entry_id}_pellet_preis", t["lager"])
    nachricht = t[was].format(
        menge=zahl_text(hass, round(float(menge)), "kg"),
        datum=datum.strftime("%d.%m.%Y" if t is TEXTE["de"] else "%Y-%m-%d") if datum else "",
    )
    person = await wer(hass, context)
    if person:
        nachricht += t["von"].format(wer=person)
    eintragen(hass, t["lager"], nachricht, entity_id, context)


def programm_name(coordinator, programm: str) -> str:
    """Der Name eines Zeitprogramms wie in der Karte - notfalls sein Schlüssel, nie ein Fehler."""
    try:
        return coordinator.zeitprogramm_name(programm) or programm
    except Exception:
        return programm


@_nie_stoerend
async def zeitprogramm_geaendert(
    hass: HomeAssistant,
    name: str,
    tage: list[str],
    context: Context | None,
    durch: str | None = None,
) -> None:
    """Trägt ein, an welchen Tagen ein Zeitprogramm geändert wurde.

    Über die Karte steht die Person dabei, beim Abgleich mit einem
    Zeitplan-Helfer dessen Entität (durch).
    """
    t = texte(hass)
    nachricht = t["tage_geaendert"].format(tage=", ".join(tage))
    person = durch or await wer(hass, context)
    if person:
        nachricht += t["von"].format(wer=person)
    eintragen(hass, f"{t['zeitprogramm']} {name}".strip(), nachricht, None, context)


def _eigener_name(entitaet) -> str:
    """Der Name einer Entität, die noch keinen Zustand hat - notfalls ihre ID."""
    try:
        return str(entitaet.name or entitaet.entity_id)
    except Exception:
        return str(entitaet.entity_id)


@_nie_stoerend
async def aenderung(
    entitaet,
    alt: str | None,
    neu: str,
    name: str | None = None,
    kontext: Context | None = None,
) -> None:
    """Trägt bei einer Entität ein, dass Home Assistant etwas an der Heizung geändert hat.

    alt und neu sind fertige Texte. alt None heißt: Vorher ist nichts
    bekannt oder es gibt nichts davor, wie bei einem Knopf. Sind alt und
    neu gleich, hat sich nichts geändert - dann kein Eintrag. Wer es war,
    kommt aus dem Kontext des Befehls, den Home Assistant der Entität vor
    dem Aufruf mitgibt. Den hält der Aufrufer am Anfang fest und reicht
    ihn als kontext herein: Home Assistant vergisst ihn an der Entität
    nach fünf Sekunden, und das Schreiben an die Heizung kann länger
    dauern.
    """
    hass = entitaet.hass
    if hass is None or getattr(hass, "bus", None) is None:
        return
    t = texte(hass)
    if alt is not None and alt == neu:
        return
    if kontext is None:
        kontext = getattr(entitaet, "_context", None)
    stand = hass.states.get(entitaet.entity_id) if entitaet.entity_id else None
    if name is None:
        name = getattr(stand, "name", None) or _eigener_name(entitaet)
    if neu == t["gedrueckt"]:
        nachricht = neu
    elif alt is None or alt == "-":
        nachricht = t["gesetzt"].format(neu=neu)
    else:
        nachricht = t["gestellt"].format(alt=alt, neu=neu)
    person = await wer(hass, kontext)
    if person:
        nachricht += t["von"].format(wer=person)
    eintragen(hass, name, nachricht, entitaet.entity_id, kontext)
