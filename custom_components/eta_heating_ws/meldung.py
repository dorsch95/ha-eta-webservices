"""Meldet eine Anlage direkt an den Entwickler der Integration.

Der zweite Weg neben dem öffentlichen Formular auf GitHub: ohne Konto und
ohne Datei. Er führt ins Internet, deshalb gelten enge Regeln:

- Gesendet wird nur, wenn ein Administrator es im Fenster der Karte
  selbst auslöst. Nichts geschieht von allein, auch kein zweiter Versuch.
- Vorher zeigt die Karte den vollständigen Inhalt. Gesendet wird genau
  diese Fassung, siehe async_vorschau.
- Die Meldung enthält, was die Heizung über ihr Menü hergibt, siehe
  auslesen.py, und aus Home Assistant nur die Einrichtung dieser Anlage,
  siehe meldung_bauen. Fehlt etwas davon, geht sie nur hinaus, wenn der
  Nutzer das ausdrücklich so will.
- Sie lässt sich jederzeit zurückziehen. Dafür behält die Integration je
  Anlage eine zufällige Kennung. Eine neue Meldung mit derselben Kennung
  ersetzt die alte. Die Kennung steht nicht in der Diagnose-Datei.
- Darauf hingewiesen wird je Anlage höchstens einmal, siehe
  hinweis_offen.

Was der Entwickler dazu zurückschreibt, steht in nachrichten.py.
"""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
from datetime import timedelta
from typing import Any, Callable, NamedTuple

import aiohttp
import voluptuous as vol
from homeassistant.components import persistent_notification, websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import ETAApiError
from .auslesen import Lesestand, async_alles_lesen
from .const import DOMAIN, GEAENDERT, VERSION
from .diagnostics import async_get_config_entry_diagnostics

_LOGGER = logging.getLogger(__name__)

ADRESSE = "https://eta-meldungen.eta-berichte.workers.dev"
"""Wohin Meldungen gehen. Im Browser geöffnet zeigt die Adresse den Datenschutzhinweis."""

KESSELTYPEN = ("Pellets", "Hackgut", "Stückholz", "SH-TWIN", "kein Kessel", "anderer")
"""Die Kesseltypen zur Auswahl, wörtlich so in der Meldung. Die Karte übersetzt sie nur für die Anzeige."""

HOECHSTENS_BYTES = 1_000_000
"""Größer darf eine Meldung nicht sein. Der Menübaum einer großen Anlage braucht etwa ein Drittel davon."""

MENUE_MINDESTENS = 5
"""Kürzer ist kein Menübaum - dann hat die Anlage beim Lesen nicht geantwortet."""

FRIST = 30
"""So viele Sekunden darf das Senden dauern."""

ANGABEN = vol.Schema(
    {
        vol.Required("kessel"): vol.In(KESSELTYPEN),
        vol.Optional("modell"): vol.All(str, vol.Length(max=40)),
        vol.Optional("software"): vol.All(str, vol.Length(max=20)),
        vol.Optional("fehlt"): vol.All(str, vol.Length(max=500)),
    }
)
"""Was der Nutzer selbst angibt."""

VORSCHAU = f"{DOMAIN}_meldung_vorschau"
"""Unter diesem Schlüssel liegt je Anlage die zuletzt gezeigte Fassung."""

GEMERKT = f"{DOMAIN}_meldung_gemerkt"
"""Unter diesem Schlüssel liegt je eingerichteter Anlage, was zu ihrer Meldung gespeichert ist, siehe gemerkt."""

HINWEIS_NACH = timedelta(days=3)
"""So lange nach dem Einrichten bleibt die Karte ohne Hinweis - erst soll die Anlage laufen."""

LESEN = f"{DOMAIN}_meldung_lesen"
"""Unter diesem Schlüssel steht je Anlage die laufende Aufgabe, die alle Werte liest, und wer davon hört."""

FORTSCHRITT_ALLE = 0.4
"""So viele Sekunden liegen mindestens zwischen zwei Meldungen über den Fortschritt."""

RIEGEL = f"{DOMAIN}_meldung_riegel"
"""Unter diesem Schlüssel liegt das Schloss, damit sich zwei Vorgänge nicht überholen."""


NICHT_AUSGELESEN = {
    "de": "Die Heizung ist noch nicht vollständig ausgelesen. Bitte lade diese Seite neu und öffne „Anlage melden“ noch einmal.",
    "en": "The heating system has not been read out completely yet. Please reload this page and open “Report your system” again.",
}
"""Was eine Karte aus einer älteren Version anzeigt, die nach der Vorschau sofort senden will.

Sie kennt das vollständige Auslesen nicht und übersetzt den Grund auch
nicht. Die Karte von heute hat dafür ihren eigenen Text.
"""


class Vorschau(NamedTuple):
    """Die zuletzt gezeigte Fassung einer Meldung und was ein weiteres Auslesen braucht.

    menue ist das Menü der Heizung, wie es in der Vorschau steht: Geholt
    wird es nur einmal. stand sagt, was davon schon gelesen ist. Ohne
    Antwort der Heizung sind alle vier leer.
    """

    nummer: str | None = None
    inhalt: dict[str, Any] | None = None
    menue: Any = None
    stand: Lesestand | None = None


class MeldungFehler(Exception):
    """Warum eine Meldung nicht ging. Die Karte übersetzt den Grund, siehe melden_grund_ in ihren Texten."""

    def __init__(self, grund: str, text: str) -> None:
        super().__init__(text)
        self.grund = grund


ABGELEHNT = {
    413: ("zu_gross", "Die Meldung ist zu groß"),
    422: ("unvollstaendig", "Die Meldung ist unvollständig"),
    429: ("zu_oft", "Zu viele Versuche, bitte morgen erneut senden"),
    503: ("geschlossen", "Zurzeit werden keine Meldungen angenommen"),
}


def speicher(hass: HomeAssistant) -> Store:
    """Wo die Kennungen liegen und wann zuletzt gesendet wurde - alle Anlagen in einer Datei."""
    return Store(hass, 1, f"{DOMAIN}.meldung")


def _riegel(hass: HomeAssistant) -> asyncio.Lock:
    return hass.data.setdefault(RIEGEL, asyncio.Lock())


def _stand(alle: dict[str, dict], hass: HomeAssistant, eintrag) -> dict[str, Any]:
    """Was zu dieser Anlage gemerkt ist.

    Wurde die Integration entfernt und für dieselbe Anlage neu
    eingerichtet, übernimmt sie den Stand von damals. Sonst ließe sich die
    alte Meldung nicht mehr zurückziehen.
    """
    if eintrag.entry_id in alle:
        return alle[eintrag.entry_id]
    vorhanden = {e.entry_id for e in hass.config_entries.async_entries(DOMAIN)}
    for entry_id, stand in list(alle.items()):
        if entry_id not in vorhanden and stand.get("anlage") == eintrag.unique_id:
            alle[eintrag.entry_id] = alle.pop(entry_id)
            return stand
    return {}


async def async_gemerktes_laden(hass: HomeAssistant, eintrag) -> None:
    """Liest beim Einrichten, was zur Meldung dieser Anlage gespeichert ist."""
    alle = await speicher(hass).async_load() or {}
    hass.data.setdefault(GEMERKT, {})[eintrag.entry_id] = _stand(alle, hass, eintrag)


def gemerkt(hass: HomeAssistant, eintrag) -> dict[str, Any] | None:
    """Was zur Meldung dieser Anlage gespeichert ist, ohne auf die Datei zu warten. None vor dem Einrichten.

    anlage: ihre Adresse als Kennzeichen. kennung: die zufällige Kennung
    der Meldung. gesendet: wann zuletzt. ungewiss: ob offen ist, dass die
    letzte ankam. rueckfragen, nachgesehen und nachrichten: siehe
    nachrichten.py.
    """
    return hass.data.get(GEMERKT, {}).get(eintrag.entry_id)


async def merken(hass: HomeAssistant, eintrag, alle: dict[str, dict]) -> None:
    """Speichert den Stand aller Anlagen.

    Ändert sich damit, was die Karte zeigt, erfahren es die offenen. Ist
    keine Nachricht mehr ungelesen, verschwindet auch die Benachrichtigung.
    """
    vorher = karte_zeigt(hass, eintrag)
    await speicher(hass).async_save(alle)
    hass.data.setdefault(GEMERKT, {})[eintrag.entry_id] = dict(alle[eintrag.entry_id])
    if karte_zeigt(hass, eintrag) != vorher:
        async_dispatcher_send(hass, GEAENDERT)
    if not alle[eintrag.entry_id].get("nachrichten"):
        persistent_notification.async_dismiss(hass, benachrichtigung(eintrag))


def benachrichtigung(eintrag) -> str:
    """Die Kennung der Benachrichtigung über ungelesene Nachrichten, siehe nachrichten.py."""
    return f"{DOMAIN}_nachricht_{eintrag.entry_id}"


def karte_zeigt(hass: HomeAssistant, eintrag) -> dict[str, Any]:
    """Was die Karte zur Meldung von sich aus zeigt, nur Administratoren.

    melden_hinweis: siehe hinweis_offen. nachrichten: wie viele ungelesen
    sind. rueckfragen_offen: ob sie einmal fragt, ob Rückfragen erlaubt
    sind - nach einer Meldung aus einer Version, die das noch nicht fragte.
    """
    stand = gemerkt(hass, eintrag) or {}
    return {
        "melden_hinweis": hinweis_offen(hass, eintrag),
        "nachrichten": len(stand.get("nachrichten") or []),
        "rueckfragen_offen": bool(stand.get("gesendet")) and "rueckfragen" not in stand,
    }


def hinweis_offen(hass: HomeAssistant, eintrag) -> bool:
    """Ob die Karte einmal darauf hinweisen soll, dass sich die Anlage melden lässt.

    Erledigt ist der Hinweis, sobald zu ihr irgendetwas gespeichert ist:
    eine Meldung, der Versuch dazu oder dass jemand ihn weggetippt hat. Er
    öffnet nur das Fenster, gesendet wird dadurch nichts.
    """
    return gemerkt(hass, eintrag) == {} and dt_util.utcnow() - eintrag.created_at >= HINWEIS_NACH


async def async_hinweis_wegnehmen(hass: HomeAssistant, eintrag) -> dict[str, Any]:
    """Merkt sich dauerhaft, dass der Hinweis für diese Anlage nicht mehr erscheinen soll."""
    async with _riegel(hass):
        alle = await speicher(hass).async_load() or {}
        if not _stand(alle, hass, eintrag):
            alle[eintrag.entry_id] = {"anlage": eintrag.unique_id}
            await merken(hass, eintrag, alle)
    return {}


def meldung_bauen(diagnose: dict[str, Any]) -> dict[str, Any]:
    """Wählt aus der Diagnose aus, was gesendet wird - alles andere bleibt in Home Assistant.

    Die Adresse der Heizung ist dort schon geschwärzt. Weg bleiben die
    Verbrauchsprognose und die übrigen Angaben zum Schreibzugriff. Von den
    Zeitprogrammen fehlt nur, mit welchem Zeitplan aus Home Assistant sie
    verknüpft sind.

    Die Fühler nicht eingerichteter Teile stehen bei den weiteren Werten,
    erkennbar an "nicht_verwendet".
    """

    def teil(name: str, *felder: str) -> dict[str, Any]:
        quelle = diagnose.get(name) or {}
        return {feld: quelle[feld] for feld in felder if feld in quelle}

    weitere = (diagnose.get("weitere_werte") or {}).get("werte") or []
    nicht_verwendet = [
        {
            "name": f"{wert['block']} › {wert['messwert']}",
            **{feld: wert[feld] for feld in ("adresse", "wert", "einheit")},
            "nicht_verwendet": True,
        }
        for wert in diagnose.get("nicht_verwendet") or []
    ]
    zeiten = teil(
        "schreibzugriff",
        "zeitprogramme",
        "zeitprogramm_nicht_beschreibbar",
        "ausserhalb_der_zeitfenster_nicht_beschreibbar",
    )
    zeiten["zeitprogramme"] = {
        name: {feld: wert for feld, wert in programm.items() if feld != "zeitplan"}
        for name, programm in (zeiten.get("zeitprogramme") or {}).items()
    }
    return {
        "integration_version": VERSION,
        "data": {
            "menuebaum": diagnose.get("menuebaum") or [],
            "messwerte": diagnose.get("messwerte") or {},
            "zustandstexte": diagnose.get("zustandstexte") or {},
            "konfiguration": teil("konfiguration", "components", "fub_names", "fub_adressen", "puffer_volumen"),
            "erkennung": teil("erkennung", "webservice_version", "von_hand_zugeordnet"),
            "weitere_werte": {"werte": [*weitere, *nicht_verwendet]},
            "schreibzugriff": zeiten,
        },
    }


def _angaben(roh: dict[str, str]) -> dict[str, str]:
    """Die Angaben des Nutzers ohne leere Felder."""
    return {name: text for name, wert in roh.items() if (text := wert.strip())}


def _fuer_karte(stand: dict[str, Any]) -> dict[str, Any]:
    """Der Stand für die Karte - ohne die Kennung, die gehört nicht in den Browser."""
    return {
        "gesendet": stand.get("gesendet"),
        "ungewiss": bool(stand.get("ungewiss")),
        "rueckfragen": bool(stand.get("rueckfragen")),
    }


async def async_vorschau(hass: HomeAssistant, eintrag) -> dict[str, Any]:
    """Stellt die Meldung zusammen und merkt sie sich unter einer Nummer.

    Die Karte zeigt sie vollständig und schickt beim Senden nur die Nummer
    zurück. So geht genau das hinaus, was zu sehen war, auch wenn sich
    seitdem ein Messwert geändert hat. Hinzu kommen nur die Angaben aus
    dem Formular.

    Antwortet die Heizung gerade nicht, sind nummer und inhalt None. Der
    Stand kommt trotzdem mit: Zurückziehen geht auch dann.
    """
    gezeigt = Vorschau()
    try:
        menue = await eintrag.runtime_data.client.async_get_menu()
    except ETAApiError as err:
        _LOGGER.debug("ETA: Menü für die Meldung nicht lesbar: %s", err)
    else:
        inhalt = meldung_bauen(await async_get_config_entry_diagnostics(hass, eintrag, menue))
        if len(inhalt["data"]["menuebaum"]) >= MENUE_MINDESTENS:
            gezeigt = Vorschau(secrets.token_hex(8), inhalt, menue, Lesestand())
    hass.data.setdefault(VORSCHAU, {})[eintrag.entry_id] = gezeigt
    async with _riegel(hass):
        stand = _stand(await speicher(hass).async_load() or {}, hass, eintrag)
    return {"nummer": gezeigt.nummer, "inhalt": gezeigt.inhalt, "adresse": ADRESSE, **_fuer_karte(stand)}


def _gezeigt(hass: HomeAssistant, eintrag, nummer: str) -> Vorschau:
    """Die Fassung mit dieser Nummer, solange sie noch die zuletzt gezeigte ist."""
    gezeigt = hass.data.get(VORSCHAU, {}).get(eintrag.entry_id)
    if gezeigt is None or gezeigt.nummer != nummer:
        raise MeldungFehler("veraltet", "Die Vorschau ist nicht mehr aktuell")
    return gezeigt


async def async_alles_ergaenzen(
    hass: HomeAssistant, eintrag, nummer: str, fortschritt: Callable[[int, int, str], None]
) -> dict[str, Any]:
    """Liest alle Werte der Heizung und ergänzt damit die gezeigte Vorschau.

    Die ergänzte Fassung bekommt eine neue Nummer und ersetzt die alte.
    Bleiben Antworten aus, enthält sie, was bis dahin gelesen ist, und
    warum der Rest fehlt. Ein weiterer Aufruf mit der neuen Nummer liest
    nur noch diesen Rest. Das gilt auch, wenn die Verbindung zur Karte
    mitten im Lesen abreißt, etwa weil das Handy schläft.
    """
    gezeigt = _gezeigt(hass, eintrag, nummer)
    coordinator = eintrag.runtime_data
    alles = await async_alles_lesen(
        coordinator.client,
        gezeigt.menue,
        coordinator.api_version not in ("1.0", "1.1"),
        fortschritt,
        gezeigt.stand,
    )
    _gezeigt(hass, eintrag, nummer)
    inhalt = {**gezeigt.inhalt, "data": {**gezeigt.inhalt["data"], "alle_werte": alles}}
    neu = gezeigt._replace(nummer=secrets.token_hex(8), inhalt=inhalt)
    hass.data[VORSCHAU][eintrag.entry_id] = neu
    return {"nummer": neu.nummer, "inhalt": inhalt}


async def schicken(
    hass: HomeAssistant, methode: str, pfad: str, kennung: str, koerper: bytes | None = None
) -> tuple[int, Any]:
    """Eine Anfrage, ein Versuch. Gibt den Status der Antwort zurück und bei GET, was darin steht.

    Nur wenn gar keine Verbindung zustande kam, ist sicher, dass nichts
    angekommen ist. Reißt sie später ab, bleibt es offen.
    """
    kopf = {"X-ETA-Kennung": kennung, "User-Agent": f"eta-heating-ws/{VERSION}"}
    if koerper is not None:
        kopf["Content-Type"] = "application/json"
    try:
        async with async_get_clientsession(hass).request(
            methode,
            f"{ADRESSE}{pfad}",
            data=koerper,
            headers=kopf,
            timeout=aiohttp.ClientTimeout(total=FRIST),
            allow_redirects=False,
        ) as antwort:
            lesen = methode == "GET" and antwort.status == 200
            return antwort.status, await antwort.json() if lesen else None
    except aiohttp.ClientConnectorError as err:
        raise MeldungFehler("keine_verbindung", "Keine Verbindung ins Internet") from err
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise MeldungFehler("ungewiss", "Die Verbindung ist abgebrochen") from err


def _ablehnung(status: int) -> MeldungFehler:
    grund, text = ABGELEHNT.get(status, ("unerwartet", f"Unerwartete Antwort ({status})"))
    return MeldungFehler(grund, text)


async def async_senden(
    hass: HomeAssistant,
    eintrag,
    nummer: str,
    angaben: dict[str, str],
    rueckfragen: bool | None = None,
    unvollstaendig: bool = False,
) -> dict[str, Any]:
    """Schickt die gezeigte Fassung mit den Angaben des Nutzers, ein einziges Mal.

    rueckfragen sagt, ob er Rückfragen dazu erlaubt. Eine ältere Karte
    fragt nicht danach, dann bleibt es bei dem, was gespeichert ist.

    Ist die Heizung nicht vollständig ausgelesen, geht nur etwas hinaus,
    wenn unvollstaendig gesetzt ist: Das hat der Nutzer dann in der Karte
    ausdrücklich so gewählt. Eine ältere Karte sendet ohne diese Angabe und
    bekommt die Bitte, die Seite neu zu laden.

    Die Kennung wird vor dem ersten Senden gespeichert. Bricht danach
    etwas ab, lässt sich die Meldung trotzdem zurückziehen: Ob sie
    angekommen ist, steht dann als ungewiss da.
    """
    async with _riegel(hass):
        gezeigt = _gezeigt(hass, eintrag, nummer)
        alles = gezeigt.inhalt["data"].get("alle_werte") or {}
        if not alles.get("vollstaendig") and not unvollstaendig:
            sprache = (hass.config.language or "de").split("-")[0]
            raise MeldungFehler("nicht_ausgelesen", NICHT_AUSGELESEN.get(sprache, NICHT_AUSGELESEN["en"]))
        alle = await speicher(hass).async_load() or {}
        vorher = _stand(alle, hass, eintrag)
        erlaubt = bool(vorher.get("rueckfragen")) if rueckfragen is None else rueckfragen
        koerper = json.dumps(
            {"angaben": _angaben(angaben), "rueckfragen": erlaubt, **gezeigt.inhalt}, ensure_ascii=False
        ).encode()
        if len(koerper) > HOECHSTENS_BYTES:
            raise _ablehnung(413)

        stand = {
            **vorher,
            "kennung": vorher.get("kennung") or secrets.token_hex(16),
            "anlage": eintrag.unique_id,
            "gesendet": vorher.get("gesendet"),
            "ungewiss": True,
        }
        alle[eintrag.entry_id] = stand
        await merken(hass, eintrag, alle)

        try:
            status, _ = await schicken(hass, "POST", "/meldung", stand["kennung"], koerper)
            if status != 201:
                raise _ablehnung(status)
        except MeldungFehler as fehler:
            if fehler.grund != "ungewiss":
                stand["ungewiss"] = bool(vorher.get("ungewiss"))
                await merken(hass, eintrag, alle)
            raise
        stand.update(gesendet=dt_util.utcnow().isoformat(), ungewiss=False, rueckfragen=erlaubt)
        await merken(hass, eintrag, alle)
        hass.data[VORSCHAU].pop(eintrag.entry_id, None)
        return _fuer_karte(stand)


async def async_zurueckziehen(hass: HomeAssistant, eintrag) -> dict[str, Any]:
    """Lässt die eigene Meldung samt Nachrichten löschen. Nur die Kennung bleibt, für eine spätere Meldung."""
    async with _riegel(hass):
        alle = await speicher(hass).async_load() or {}
        stand = _stand(alle, hass, eintrag)
        if not stand.get("gesendet") and not stand.get("ungewiss"):
            raise MeldungFehler("nichts_gesendet", "Es ist keine Meldung gesendet")
        status, _ = await schicken(hass, "DELETE", "/meldung", stand["kennung"])
        if status != 200:
            raise _ablehnung(status)
        alle[eintrag.entry_id] = stand = {
            "kennung": stand["kennung"], "anlage": eintrag.unique_id, "gesendet": None, "ungewiss": False
        }
        await merken(hass, eintrag, alle)
        return _fuer_karte(stand)


async def async_entfernt(hass: HomeAssistant, eintrag) -> None:
    """Räumt nach dem Entfernen einer Anlage auf.

    Liegt noch eine Meldung vor, bleibt die Kennung gespeichert: Wird die
    Anlage neu eingerichtet, lässt sie sich damit zurückziehen, siehe _stand.
    """
    hass.data.get(VORSCHAU, {}).pop(eintrag.entry_id, None)
    hass.data.get(GEMERKT, {}).pop(eintrag.entry_id, None)
    async with _riegel(hass):
        ablage = speicher(hass)
        alle = await ablage.async_load() or {}
        stand = alle.get(eintrag.entry_id)
        if stand is None or stand.get("gesendet") or stand.get("ungewiss"):
            return
        del alle[eintrag.entry_id]
        if alle:
            await ablage.async_save(alle)
        else:
            await ablage.async_remove()


@callback
def async_meldung_anmelden(hass: HomeAssistant) -> None:
    """Meldet die Websocket-Befehle an, alle nur für Administratoren."""
    websocket_api.async_register_command(hass, _ws_vorschau)
    websocket_api.async_register_command(hass, _ws_lesen)
    websocket_api.async_register_command(hass, _ws_senden)
    websocket_api.async_register_command(hass, _ws_zurueckziehen)
    websocket_api.async_register_command(hass, _ws_hinweis)


def _geladen(hass: HomeAssistant, entry_id: str):
    """Die geladene Anlage mit dieser Kennung oder None."""
    return next(
        (e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id == entry_id), None
    )


async def _beantworten(hass: HomeAssistant, connection, msg: dict, arbeit) -> None:
    """Führt arbeit für die geladene Anlage aus und schickt Ergebnis oder Grund."""
    eintrag = _geladen(hass, msg["eintrag"])
    if eintrag is None:
        connection.send_error(msg["id"], "nicht_gefunden", "Diese Anlage ist gerade nicht geladen")
        return
    try:
        connection.send_result(msg["id"], await arbeit(eintrag))
    except MeldungFehler as fehler:
        connection.send_error(msg["id"], fehler.grund, str(fehler))


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/meldung", vol.Required("eintrag"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_vorschau(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Der Inhalt der Meldung und ob schon eine gesendet ist. Sendet nichts.

    Alle Werte der Heizung kommen erst mit _ws_lesen dazu, das dauert.
    """
    await _beantworten(hass, connection, msg, lambda eintrag: async_vorschau(hass, eintrag))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meldung_lesen",
        vol.Required("eintrag"): str,
        vol.Required("nummer"): str,
    }
)
@websocket_api.require_admin
@callback
def _ws_lesen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Liest alle Werte für die gezeigte Vorschau und meldet den Fortschritt. Sendet nichts.

    Ereignisse: gelesen und gesamt, mit angaben, sobald es um mögliche
    Zustände und Grenzen geht, und mit wartet, solange die Heizung nicht
    antwortet, am Ende nummer und inhalt der ergänzten Fassung oder
    fehler. Schließt jemand das Fenster, endet das Lesen. Je Anlage läuft
    höchstens eines: Ein neues beendet das alte, und dessen Fenster
    erfährt, dass seine Vorschau nicht mehr gilt.
    """
    eintrag = _geladen(hass, msg["eintrag"])
    if eintrag is None:
        connection.send_error(msg["id"], "nicht_gefunden", "Diese Anlage ist gerade nicht geladen")
        return
    laufend = hass.data.setdefault(LESEN, {})
    zuletzt = 0.0

    def ereignis(**inhalt: Any) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], inhalt))

    def fortschritt(gelesen: int, gesamt: int, art: str) -> None:
        nonlocal zuletzt
        if art == "wartet" or gelesen == gesamt or time.monotonic() - zuletzt >= FORTSCHRITT_ALLE:
            zuletzt = time.monotonic()
            ereignis(gelesen=gelesen, gesamt=gesamt, **({art: True} if art else {}))

    async def lesen() -> None:
        try:
            ereignis(**await async_alles_ergaenzen(hass, eintrag, msg["nummer"], fortschritt))
        except MeldungFehler as fehler:
            ereignis(fehler=fehler.grund)
        except Exception:
            _LOGGER.exception("ETA: Das Auslesen für die Meldung ist gescheitert")
            ereignis(fehler="unerwartet")
        finally:
            if laufend.get(eintrag.entry_id) == (aufgabe, ereignis):
                del laufend[eintrag.entry_id]

    if (altes := laufend.get(eintrag.entry_id)) is not None:
        alte_aufgabe, altes_ereignis = altes
        alte_aufgabe.cancel()
        altes_ereignis(fehler="veraltet")
    connection.send_result(msg["id"])
    aufgabe = eintrag.async_create_background_task(
        hass, lesen(), f"{DOMAIN} alles lesen", eager_start=False
    )
    laufend[eintrag.entry_id] = (aufgabe, ereignis)
    connection.subscriptions[msg["id"]] = aufgabe.cancel


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meldung_senden",
        vol.Required("eintrag"): str,
        vol.Required("nummer"): str,
        vol.Required("angaben"): ANGABEN,
        vol.Optional("rueckfragen"): bool,
        vol.Optional("unvollstaendig"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_senden(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Sendet die gezeigte Fassung. Die Karte ruft das erst nach ausdrücklicher Zustimmung auf."""
    await _beantworten(
        hass, connection, msg,
        lambda eintrag: async_senden(
            hass,
            eintrag,
            msg["nummer"],
            msg["angaben"],
            msg.get("rueckfragen"),
            msg.get("unvollstaendig", False),
        ),
    )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/meldung_zurueckziehen", vol.Required("eintrag"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_zurueckziehen(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Zieht die eigene Meldung zurück."""
    await _beantworten(hass, connection, msg, lambda eintrag: async_zurueckziehen(hass, eintrag))


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/meldung_hinweis", vol.Required("eintrag"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_hinweis(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Blendet den Hinweis der Karte für diese Anlage dauerhaft aus."""
    await _beantworten(hass, connection, msg, lambda eintrag: async_hinweis_wegnehmen(hass, eintrag))
