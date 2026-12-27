"""Nachrichten des Entwicklers zu einer gemeldeten Anlage, siehe meldung.py.

Wer seine Anlage gemeldet hat, kann eine Rückfrage bekommen oder erfahren,
dass etwas behoben ist. Auch das führt ins Internet, deshalb gilt:

- Nachgesehen wird nur für eine Anlage, zu der eine eigene Meldung
  vorliegt, und nicht mehr, wenn sie zurückgezogen ist.
- Von allein geschieht das höchstens einmal am Tag und nur, wenn der
  Nutzer Rückfragen erlaubt hat. Sonst nur, wenn ein Administrator das
  Fenster "Anlage melden" öffnet.
- Eine Antwort geht nur hinaus, wenn er sie selbst abschickt.
- Beim Ablegen löscht der Server den Text. Deshalb geschieht das erst, wenn
  der Nutzer die Nachricht gelesen oder beantwortet hat.
- Der Text ist fremder Text. Die Karte zeigt ihn als solchen, nie als HTML
  oder Markdown, und die Benachrichtigung nennt ihn nicht.
"""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from typing import Any, Callable

import voluptuous as vol
from homeassistant.components import persistent_notification, websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .meldung import (
    ABGELEHNT,
    MeldungFehler,
    _beantworten,
    _riegel,
    _stand,
    benachrichtigung,
    gemerkt,
    merken,
    schicken,
    speicher,
)
from .seitenleiste import ANGEMELDET, SEITE_PFAD

_LOGGER = logging.getLogger(__name__)

PFAD = "/nachricht"

HOECHSTENS_ZEICHEN = 2000
"""Länger darf eine Antwort nicht sein."""

HOECHSTENS_ALLE = timedelta(days=1)
"""So viel Zeit liegt mindestens zwischen zwei Blicken, die niemand ausgelöst hat."""

TAKT = timedelta(hours=1)
"""So oft prüft Home Assistant, ob ein Blick fällig ist. Dafür fragt es noch niemanden."""

TEXTE = {
    "de": {
        "titel": "Antwort zu deiner Meldung",
        "text": "Zu deiner gemeldeten Anlage gibt es eine Nachricht. Du liest sie oben in der Karte „ETA Übersicht“.",
        "seite": "Nachricht lesen",
    },
    "en": {
        "titel": "Reply to your report",
        "text": "There is a message about the system you reported. You can read it at the top of the “ETA overview” card.",
        "seite": "Read the message",
    },
}


def fuer_fenster(hass: HomeAssistant, eintrag) -> dict[str, Any]:
    """Die ungelesenen Nachrichten und ob Rückfragen erlaubt sind."""
    stand = gemerkt(hass, eintrag) or {}
    return {
        "nachrichten": stand.get("nachrichten") or [],
        "rueckfragen": bool(stand.get("rueckfragen")),
    }


def _aus_antwort(inhalt: Any) -> list[dict[str, Any]]:
    """Die Nachrichten aus der Antwort des Servers, nur was dem vereinbarten Aufbau entspricht."""
    liste = inhalt.get("nachrichten") if isinstance(inhalt, dict) else None
    return [
        {"id": n["id"], "text": n["text"][:HOECHSTENS_ZEICHEN], "frage": n.get("frage") is True}
        for n in (liste if isinstance(liste, list) else [])
        if isinstance(n, dict) and isinstance(n.get("id"), int) and isinstance(n.get("text"), str)
    ]


def _ablehnung(status: int) -> MeldungFehler:
    if status == 404:
        return MeldungFehler("zurueckgenommen", "Diese Nachricht gibt es nicht mehr")
    grund, text = ABGELEHNT.get(status, ("unerwartet", f"Unerwartete Antwort ({status})"))
    return MeldungFehler(grund, text)


async def async_nachsehen(hass: HomeAssistant, eintrag) -> None:
    """Fragt den Server nach ungelesenen Nachrichten, falls eine eigene Meldung vorliegt.

    Der Zeitpunkt wird vorher gespeichert: Auch ein gescheiterter Versuch
    zählt, sonst fragte Home Assistant ohne Internet jede Stunde.
    """
    async with _riegel(hass):
        alle = await speicher(hass).async_load() or {}
        stand = _stand(alle, hass, eintrag)
        if not stand.get("gesendet"):
            return
        stand["nachgesehen"] = dt_util.utcnow().isoformat()
        await merken(hass, eintrag, alle)
        status, inhalt = await schicken(hass, "GET", PFAD, stand["kennung"])
        if status != 200:
            raise _ablehnung(status)
        stand["nachrichten"] = _aus_antwort(inhalt)
        await merken(hass, eintrag, alle)


async def async_erledigen(hass: HomeAssistant, eintrag, nachricht: int, text: str | None = None) -> dict[str, Any]:
    """Beantwortet eine Nachricht mit text oder legt sie ohne Antwort als gelesen ab.

    Hat der Entwickler sie inzwischen zurückgenommen, verschwindet sie
    auch hier, und der Nutzer erfährt, dass seine Antwort nicht ankam.
    """
    async with _riegel(hass):
        alle = await speicher(hass).async_load() or {}
        stand = _stand(alle, hass, eintrag)
        uebrige = [n for n in stand.get("nachrichten") or [] if n["id"] != nachricht]
        if len(uebrige) == len(stand.get("nachrichten") or []):
            raise _ablehnung(404)
        pfad = f"{PFAD}/{nachricht}"
        if text is None:
            status, _ = await schicken(hass, "DELETE", pfad, stand["kennung"])
        else:
            koerper = json.dumps({"text": text}, ensure_ascii=False).encode()
            status, _ = await schicken(hass, "POST", pfad, stand["kennung"], koerper)
        if status not in (200, 201, 404):
            raise _ablehnung(status)
        stand["nachrichten"] = uebrige
        await merken(hass, eintrag, alle)
    if status == 404:
        raise _ablehnung(404)
    return fuer_fenster(hass, eintrag)


async def async_erlauben(hass: HomeAssistant, eintrag, erlaubt: bool) -> dict[str, Any]:
    """Merkt sich, ob Rückfragen zur eigenen Meldung erlaubt sind, und sieht dann gleich einmal nach."""
    async with _riegel(hass):
        alle = await speicher(hass).async_load() or {}
        stand = _stand(alle, hass, eintrag)
        if not stand.get("gesendet"):
            raise MeldungFehler("nichts_gesendet", "Es ist keine Meldung gesendet")
        stand["rueckfragen"] = erlaubt
        await merken(hass, eintrag, alle)
    return await async_ansehen(hass, eintrag, erlaubt)


async def async_ansehen(hass: HomeAssistant, eintrag, nachsehen: bool) -> dict[str, Any]:
    """Was das Fenster zeigt. Scheitert das Nachsehen, bleibt es bei dem, was schon da ist."""
    if nachsehen:
        try:
            await async_nachsehen(hass, eintrag)
        except MeldungFehler as fehler:
            _LOGGER.debug("ETA: Nach Nachrichten zur Meldung ließ sich nicht sehen: %s", fehler)
    return fuer_fenster(hass, eintrag)


def faellig(stand: dict[str, Any] | None) -> bool:
    """Darf Home Assistant jetzt von allein nachsehen?"""
    if not stand or not stand.get("gesendet") or not stand.get("rueckfragen"):
        return False
    zuletzt = dt_util.parse_datetime(stand.get("nachgesehen") or "")
    return zuletzt is None or dt_util.utcnow() - zuletzt >= HOECHSTENS_ALLE


@callback
def async_taeglich_nachsehen(hass: HomeAssistant, eintrag) -> Callable[[], None]:
    """Sieht einmal am Tag nach, sofern erlaubt, siehe faellig. Gibt zurück, womit es aufhört.

    Kommt etwas Neues, erscheint eine Benachrichtigung in Home Assistant.
    Zu einer schon bekannten Nachricht kommt keine zweite.
    """

    async def takt(_jetzt) -> None:
        if not faellig(gemerkt(hass, eintrag)):
            return
        bekannt = {n["id"] for n in fuer_fenster(hass, eintrag)["nachrichten"]}
        da = (await async_ansehen(hass, eintrag, True))["nachrichten"]
        if {n["id"] for n in da} - bekannt:
            _benachrichtigen(hass, eintrag)

    return async_track_time_interval(hass, takt, TAKT)


def _benachrichtigen(hass: HomeAssistant, eintrag) -> None:
    """Sagt, dass eine Nachricht da ist, mit einem Verweis auf die Seite "ETA", wenn die Anlage dort steht."""
    texte = TEXTE.get(hass.config.language.split("-")[0], TEXTE["en"])
    auf_der_seite = any(a["eintrag"] == eintrag.entry_id for a in hass.data.get(ANGEMELDET) or [])
    verweis = f"\n\n[{texte['seite']}](/{SEITE_PFAD})" if auf_der_seite else ""
    persistent_notification.async_create(
        hass, f"{texte['text']}{verweis}", title=texte["titel"], notification_id=benachrichtigung(eintrag)
    )


@callback
def async_nachrichten_anmelden(hass: HomeAssistant) -> None:
    """Meldet die Websocket-Befehle an, alle nur für Administratoren."""
    websocket_api.async_register_command(hass, _ws_nachrichten)
    websocket_api.async_register_command(hass, _ws_erledigen)
    websocket_api.async_register_command(hass, _ws_rueckfragen)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/nachrichten",
        vol.Required("eintrag"): str,
        vol.Optional("nachsehen", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_nachrichten(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Die ungelesenen Nachrichten. Mit nachsehen fragt Home Assistant vorher den Server."""
    await _beantworten(hass, connection, msg, lambda eintrag: async_ansehen(hass, eintrag, msg["nachsehen"]))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/nachricht_erledigen",
        vol.Required("eintrag"): str,
        vol.Required("nachricht"): int,
        vol.Optional("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=HOECHSTENS_ZEICHEN)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_erledigen(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Schickt die Antwort text oder legt die Nachricht ohne sie als gelesen ab."""
    await _beantworten(
        hass, connection, msg,
        lambda eintrag: async_erledigen(hass, eintrag, msg["nachricht"], msg.get("text")),
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/rueckfragen",
        vol.Required("eintrag"): str,
        vol.Required("erlaubt"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_rueckfragen(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Erlaubt Rückfragen zu einer schon gesendeten Meldung oder nimmt die Erlaubnis zurück."""
    await _beantworten(hass, connection, msg, lambda eintrag: async_erlauben(hass, eintrag, msg["erlaubt"]))
