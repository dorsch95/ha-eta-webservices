"""Was die Karte "ETA Übersicht" über die Anlage wissen muss.

Die Karte (oberflaeche/eta-uebersicht-karte.js) zeigt die Anlage als
Kacheln, als Anlagenbild mit Leitungen oder kompakt als Liste. Die
Messwerte liest sie aus den Entitäten in Home Assistant. Was sie von dort
nicht erfährt, liefert der Websocket-Befehl hier: welche Teile die Anlage
hat, welche Entität zu welchem Messwert gehört, wer woran hängt und ob
geschaltet werden darf.

Die Entitäten stehen unter ihrem Schlüssel aus const.py, nicht unter ihrer
ID - die kann der Nutzer umbenennen, und bei zwei Anlagen wären die IDs
der zweiten ohnehin andere.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_RESTORED
from homeassistant.core import Event, HomeAssistant, callback, valid_entity_id
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send

from .bloecke import eigener_name
from .const import (
    COMPONENTS,
    CONF_BEIM_TIPPEN,
    CONF_EIGENE_ANTIPPEN,
    CONF_EIGENE_KURVE,
    CONF_EIGENE_WERTE,
    CONF_FREMDERZEUGER_ENTITAET,
    CONF_FREMDERZEUGER_FUEHLER,
    CONF_FREMDERZEUGER_NAME,
    CONF_VERBINDUNGEN,
    DEFAULT_FREMDERZEUGER_NAME,
    DOMAIN,
    EIGENE_WERTE_HOECHSTENS,
    EXTERNE_ANFORDERUNGEN,
    FERNLEITUNGEN,
    GEAENDERT,
    HEIZKREISE,
    HEIZKREIS_NAMEN,
    KARTE_UEBERSICHT,
    PUFFER_SPEICHER,
    URL_OBERFLAECHE,
    VERSION,
    WARMWASSER_SPEICHER,
    fremderzeuger_sperrt,
)
from .meldung import karte_zeigt
from .uri_discovery import HEIZKURVE_TEILE
from .verbindungen import ZIELE_MIT_WARMWASSER, verbindungen, ziele

OHNE_KACHEL = ("twin", "brennwert")
"""Komponenten, die kein eigenes Teil der Anlage sind: Der TWIN gehört zum Kessel, und den Brennwert-Wärmetauscher zeigt die Karte klein an ihm."""

BEIM_KESSEL = ("partikelabscheider",)
"""Teile, die am Kessel sitzen: Die Karte zeigt sie gleich hinter ihm, nicht an ihrer Stelle in COMPONENTS."""


HACKGUTLAGER = "hackgutlager"
"""Das Hackgutlager in der Karte. Es ist keine Komponente: Seine Austragung führt der Block des Kessels."""


def karte_adresse() -> str:
    """Die Adresse der Karte, mit der Version als Anhang - nach einem Update lädt der Browser sie neu."""
    return f"{URL_OBERFLAECHE}/{KARTE_UEBERSICHT}?v={VERSION}"


@callback
def async_uebersicht_anmelden(hass: HomeAssistant) -> None:
    """Meldet die Websocket-Befehle an und lässt jedes Dashboard die Karte laden."""
    websocket_api.async_register_command(hass, _ws_uebersicht)
    websocket_api.async_register_command(hass, _ws_eigene_werte)
    websocket_api.async_register_command(hass, _ws_saison)
    websocket_api.async_register_command(hass, _ws_aenderungen)
    if "frontend" in hass.config.components:
        add_extra_js_url(hass, karte_adresse())


BENANNT = ("heizkreis", "externe_anforderung")
"""Diese Teile heißen in Home Assistant und in der Karte wie am Display, siehe _name_des_teils."""


@callback
def aenderungen_melden(hass: HomeAssistant, eintrag, coordinator) -> None:
    """Sagt den offenen Karten Bescheid, sobald diese Anlage fertig geladen ist.

    Gespeichertes unter Konfigurieren lädt die Einrichtung neu. Ohne
    dieses Zeichen zeigte die Karte die alte Einrichtung, bis sie nach
    einigen Minuten von selbst nachfragt. Ein zweites Mal kommt es, wenn
    die Zeitprogramme geprüft sind: Erst dann steht fest, welche Teile
    den Knopf für ihre Zeiten bekommen. Und jedes Mal, wenn jemand einen
    Heizkreis oder eine externe Anforderung in Home Assistant umbenennt,
    siehe _name_des_teils.
    """

    @callback
    def geladen() -> None:
        if eintrag.state is ConfigEntryState.LOADED:
            async_dispatcher_send(hass, GEAENDERT)

    eintrag.async_on_unload(eintrag.async_on_state_change(geladen))
    coordinator.nach_erstpruefung(geladen)

    @callback
    def geraet_geaendert(ereignis: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        daten = ereignis.data
        if daten["action"] != "update" or "name_by_user" not in daten["changes"]:
            return
        benannte = [*(k for k in coordinator.components if art(k) in BENANNT), *coordinator.raeume]
        geraete = (_untergeraet(coordinator, teil) for teil in benannte)
        if daten["device_id"] in {geraet.id for geraet in geraete if geraet}:
            geladen()

    eintrag.async_on_unload(
        hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, geraet_geaendert)
    )


def art(komponente: str) -> str:
    """Wie die Karte dieses Teil zeichnet, bei mehreren gleichen für alle dasselbe, etwa puffer oder heizkreis."""
    if komponente in PUFFER_SPEICHER:
        return "puffer"
    if komponente in WARMWASSER_SPEICHER:
        return "warmwasser"
    if komponente in HEIZKREISE:
        return "heizkreis"
    if komponente in FERNLEITUNGEN:
        return "fernleitung"
    if komponente in EXTERNE_ANFORDERUNGEN:
        return "externe_anforderung"
    return komponente


def _nummer(komponente: str) -> int:
    """Der wievielte seiner Art: puffer ist 1, puffer2 ist 2, hk3 ist 3."""
    ziffern = "".join(zeichen for zeichen in komponente if zeichen.isdigit())
    return int(ziffern) if ziffern else 1


def _stoerbloecke(coordinator, komponente: str) -> list[str]:
    """Die Funktionsblöcke, deren Meldungen zu diesem Teil gehören.

    Beim Kessel zählen auch TWIN und Brennwert-Wärmetauscher dazu, die
    kein eigenes Teil haben. Der Block "Sys" bleibt außen vor: Was er
    meldet, betrifft die ganze Anlage und steht nur oben in der Karte.
    Ebenso ein Teil ohne Funktionsblock, der Fremderzeuger.
    """
    komponenten = [komponente]
    if komponente == "kessel":
        komponenten += [k for k in OHNE_KACHEL if k in coordinator.components]
    namen = [coordinator.funktionsblock(k) for k in komponenten if COMPONENTS[k]["roles"]]
    return list(dict.fromkeys(namen))


def _untergeraet(coordinator, komponente: str) -> dr.ChildDeviceEntry | None:
    """Das Gerät dieses Teils in Home Assistant oder None, solange es keines gibt."""
    entry_id = coordinator.config_entry.entry_id
    return dr.async_get(coordinator.hass).async_get_child_device_by_identifier(
        (DOMAIN, f"{entry_id}_{komponente}"), entry_id
    )


def _name_des_teils(coordinator, komponente: str) -> str | None:
    """Wie ein Heizkreis, eine externe Anforderung oder ein Raum in der Karte heißt, oder None für "Heizkreis 1".

    Zuerst gilt der Name, den der Nutzer seinem Gerät in Home Assistant
    gegeben hat, dann der vom Display der Heizung.
    """
    geraet = _untergeraet(coordinator, komponente)
    return (geraet.name_by_user if geraet else None) or coordinator.name_am_display(komponente)


def _teil(coordinator, komponente: str, quelle: str | None, lade: list[str] | None = None) -> dict:
    """Ein Teil der Anlage, wie die Karte es braucht.

    von: woher das Teil seine Wärme bekommt, bei einem Erzeuger, wohin er
    lädt. ziele: nur bei Solar - alle Speicher, die sie lädt, mit
    Umschaltventil mehrere; von ist dann der erste.

    block: wie der Funktionsblock an der Anlage heißt. bloecke: alle
    Funktionsblöcke, deren Störungen die Karte an diesem Teil zeigt, siehe
    _stoerbloecke. bauart: nur beim
    Warmwasser - das Frischwassermodul bekommt ein anderes Bild als der
    Warmwasserspeicher, weil seine Temperatur ohne Zapfen sinkt und ein
    Speicher mit kalten Farben nach "kein Warmwasser" aussähe. Welches von
    beiden es ist, sagt ETADataUpdateCoordinator.frischwassermodul.
    programme: die beschreibbaren Zeitprogramme dieses Teils - für sie
    zeigt die Karte einen Knopf, der die Zeiten zum Einstellen öffnet.
    bauform: nur beim Partikelabscheider - lang am Hackgutkessel, sonst
    kurz, solange der Nutzer am Gerät nichts anderes wählt. saison: nur
    beim Kessel und nur, wenn es den Heizsaison-Rückblick gibt - dann zeigt
    die Karte den Knopf zum Diagramm, siehe _ws_saison. bauart: nur beim
    Kessel - nach welchem Vorbild die Karte ihn zeichnet, solange der
    Nutzer am Gerät nichts anderes wählt, siehe
    ETADataUpdateCoordinator.kesselbauart. hebel: nur beim SH, den man von
    Hand reinigt, siehe ETADataUpdateCoordinator.reinigungshebel. Am SH
    TWIN reinigt der Pelletteil ihn mit. pelletbrenner: nur
    beim Kessel und nur am SH TWIN - dann zeichnet die Karte den
    Pelletbrenner seitlich an den Stückholzkessel und zeigt beide
    getrennt, siehe _pelletbrenner. heizkurve: nur
    beim Heizkreis, soweit die Anlage sie führt - Vorlauf bei -10 °C und
    +10 °C und die Heizgrenzen, wie gerade gelesen. Die Karte zeigt damit
    die Kurve; stellen lässt sie sich über die Zahlenfelder, siehe
    const.HEIZKURVE_ZAHLEN. bezeichnung: der eigene Name eines Heizkreises
    oder einer externen Anforderung, siehe _name_des_teils, oder der einer
    am Display umbenannten Fernleitung.

    Der Fremderzeuger steht nicht im Menübaum: Statt Messwerten bekommt
    die Karte seinen Namen, die Entität, die sagt, ob er heizt, seinen
    Temperaturfühler, falls er einen hat, und welche Kessel er sperrt.
    """
    block = coordinator.funktionsblock(komponente)
    teil = {
        "id": komponente,
        "art": art(komponente),
        "nummer": _nummer(komponente),
        "block": block,
        "bloecke": _stoerbloecke(coordinator, komponente),
        "von": quelle,
        "programme": coordinator.zeitprogramme_von(komponente),
    }
    if lade is not None:
        teil["ziele"] = lade
    if komponente in WARMWASSER_SPEICHER:
        teil["bauart"] = "fwm" if coordinator.frischwassermodul(komponente) else "speicher"
    if komponente == "partikelabscheider":
        teil["bauform"] = "lang" if coordinator.hackgut else "kurz"
    if komponente == "kessel" and coordinator.saison is not None:
        teil["saison"] = True
    if komponente == "kessel":
        teil["bauart"] = coordinator.kesselbauart
        if _pelletbrenner(coordinator):
            teil["pelletbrenner"] = True
        elif coordinator.reinigungshebel:
            teil["hebel"] = True
    if komponente in FERNLEITUNGEN and eigener_name(block):
        teil["bezeichnung"] = block
    if art(komponente) in BENANNT and (name := _name_des_teils(coordinator, komponente)):
        teil["bezeichnung"] = name
    if komponente in HEIZKREIS_NAMEN:
        praefix = HEIZKREIS_NAMEN[komponente][0]
        kurve = {
            stueck: coordinator.zahl(f"{praefix}_{stueck}")
            for stueck in HEIZKURVE_TEILE
            if f"{praefix}_{stueck}" in coordinator.sensor_defs
        }
        if kurve:
            teil["heizkurve"] = kurve
    if komponente == "fremderzeuger":
        einstellungen = {**coordinator.config_entry.data, **coordinator.config_entry.options}
        teil["bezeichnung"] = (
            einstellungen.get(CONF_FREMDERZEUGER_NAME) or DEFAULT_FREMDERZEUGER_NAME
        )
        teil["entitaet"] = einstellungen.get(CONF_FREMDERZEUGER_ENTITAET)
        teil["fuehler"] = einstellungen.get(CONF_FREMDERZEUGER_FUEHLER) or None
        teil["sperrt"] = (
            fremderzeuger_sperrt(einstellungen, coordinator.components)
            if coordinator.kesselsperre is not None
            else []
        )
    return teil


def _pelletbrenner(coordinator) -> bool:
    """Hat der Stückholzkessel einen angebauten Pelletbrenner, von dem es eigene Werte gibt?

    Es genügt nicht, dass der TWIN gewählt ist: Zeigt er auf keinen
    Funktionsblock, kommen die Pelletwerte aus dem Kessel, und einen
    zweiten Brenner gibt es nicht.
    """
    return "twin" in coordinator.components and any(
        key.startswith("twin_") for key in coordinator.discovered_uris
    )


def _hackgutlager(coordinator) -> dict | None:
    """Das Hackgutlager neben dem Kessel oder None, wo es keines zu zeigen gibt.

    Einen Vorrat misst die Heizung nicht, die Karte zeigt nur, ob der
    Kessel gerade Hackgut holt. Störungen meldet der Block des
    Kessels, sie stehen deshalb dort.
    """
    if not coordinator.hackgut or "lager" in coordinator.components:
        return None
    if not {"hackgut_austragung", "hackgut_stoker"} & set(coordinator.sensor_defs):
        return None
    return {
        "id": HACKGUTLAGER,
        "art": HACKGUTLAGER,
        "nummer": 1,
        "block": coordinator.funktionsblock("kessel"),
        "bloecke": [],
        "von": None,
        "programme": [],
    }


def _teil_mit_wegen(
    coordinator, komponente: str, wege: dict, lade: dict, gezeigt: list[str]
) -> dict:
    """Das Teil mit seinen Verbindungen - nur zu Teilen, die die Karte auch zeigt."""
    if komponente in ZIELE_MIT_WARMWASSER:
        da = [ziel for ziel in lade.get(komponente, []) if ziel in gezeigt]
        return _teil(coordinator, komponente, da[0] if da else None, da)
    quelle = wege.get(komponente)
    return _teil(coordinator, komponente, quelle if quelle in gezeigt else None)


def _vorhanden(coordinator, komponente: str) -> bool:
    """Führt die Anlage dieses Teil? Ohne einen einzigen Wert im Menübaum bleibt es aus der Karte.

    Der Kessel ist als Komponente nicht abwählbar, aber nicht jede Anlage
    hat einen: An einer Unterstation kommt die Wärme über die Fernleitung.
    Die Außentemperatur allein macht noch keinen Kessel.
    """
    if komponente in coordinator.components_without_data:
        return False
    if komponente == "kessel":
        return any(key.startswith("kessel_") for key in coordinator.discovered_uris)
    return True


def _bereitgestellt(hass: HomeAssistant, entity_id: str) -> bool:
    """Bringt die Einrichtung diese Entität gerade hervor?

    Eine Entität, die nur noch im Register steht, führt Home Assistant als
    "nicht verfügbar" weiter und kennzeichnet ihren Zustand mit restored.
    Das trifft etwa das Warmwasser im Puffer, wenn die Anlage beim ersten
    Start nicht sagen konnte, ob er ein Kombispeicher ist, und es beim
    nächsten verneint. Die Karte zeichnete sonst einen Warmwasserbereich,
    den es nicht gibt.
    """
    stand = hass.states.get(entity_id)
    return stand is not None and not stand.attributes.get(ATTR_RESTORED)


def entitaeten(hass: HomeAssistant, entry_id: str) -> dict[str, str]:
    """Die Entitäten einer Anlage: Schlüssel aus const.py und ihre heutige ID.

    Nur, was es gerade gibt: Deaktivierte fehlen, ebenso solche, die die
    Einrichtung nicht mehr hervorbringt, siehe _bereitgestellt.
    """
    praefixe = (f"eta_static_{entry_id}_", f"eta_switch_{entry_id}_")
    gefunden = {}
    for eintrag in er.async_entries_for_config_entry(er.async_get(hass), entry_id):
        if eintrag.disabled_by is not None or not _bereitgestellt(hass, eintrag.entity_id):
            continue
        for praefix in praefixe:
            if eintrag.unique_id.startswith(praefix):
                gefunden[eintrag.unique_id.removeprefix(praefix)] = eintrag.entity_id
    return gefunden


def eigene_werte(gespeichert: Any) -> dict[str, list[str]]:
    """Die eigenen Werte der Karte je Teil, bereinigt, siehe CONF_EIGENE_WERTE.

    Je Teil höchstens EIGENE_WERTE_HOECHSTENS Entitäten, keine doppelt.
    Ein Teil ohne Werte bleibt mit leerer Liste stehen: Das heißt
    ausdrücklich keine - und nicht, was eine Karte aus der Zeit der Betas
    noch in ihren eigenen Einstellungen trägt. Was kein Teil einer Anlage
    sein kann oder keine Entität ist, fällt weg.
    """
    if not isinstance(gespeichert, dict):
        return {}
    sauber: dict[str, list[str]] = {}
    for teil, ids in gespeichert.items():
        if (teil not in COMPONENTS and teil != HACKGUTLAGER) or not isinstance(ids, list):
            continue
        gueltig = [id_ for id_ in ids if isinstance(id_, str) and valid_entity_id(id_)]
        sauber[teil] = list(dict.fromkeys(gueltig))[:EIGENE_WERTE_HOECHSTENS]
    return sauber


def eigene_antippen(gespeichert: Any, werte: dict[str, list[str]]) -> dict[str, list[str]]:
    """Welche eigenen Werte je Teil erst beim Antippen erscheinen, siehe CONF_EIGENE_ANTIPPEN.

    werte: die bereinigten eigenen Werte, siehe eigene_werte. Es bleibt
    nur, was bei dem Teil auch als eigener Wert gewählt ist, in dessen
    Reihenfolge. Ein Teil, bei dem alles immer dasteht, fehlt.
    """
    if not isinstance(gespeichert, dict):
        return {}
    sauber: dict[str, list[str]] = {}
    for teil, ids in werte.items():
        zurueckgehalten = gespeichert.get(teil)
        if not isinstance(zurueckgehalten, list):
            continue
        bleibt = [id_ for id_ in ids if id_ in zurueckgehalten]
        if bleibt:
            sauber[teil] = bleibt
    return sauber


def eigene_kurve(gespeichert: Any, werte: dict[str, list[str]]) -> dict[str, list[str]]:
    """Welche eigenen Werte je Teil als Kurve erscheinen, siehe CONF_EIGENE_KURVE.

    Bereinigt wie eigene_antippen.
    """
    return eigene_antippen(gespeichert, werte)


def ohne_kurve(antippen: dict[str, list[str]], kurve: dict[str, list[str]]) -> dict[str, list[str]]:
    """Beim Antippen ohne die Werte, die als Kurve erscheinen - jeder Wert hat genau eine Wahl."""
    bleibt = {
        teil: [id_ for id_ in ids if id_ not in kurve.get(teil, [])] for teil, ids in antippen.items()
    }
    return {teil: ids for teil, ids in bleibt.items() if ids}


def beim_tippen(gespeichert: Any) -> dict[str, str]:
    """Was ein Tipp auf das Bild eines Teils öffnet, bereinigt, siehe CONF_BEIM_TIPPEN.

    Was kein Teil einer Anlage sein kann oder keine Entität ist, fällt weg.
    Gibt es die Entität nicht mehr, öffnet die Karte wieder den Messwert.
    """
    if not isinstance(gespeichert, dict):
        return {}
    return {
        teil: entitaet
        for teil, entitaet in gespeichert.items()
        if (teil in COMPONENTS or teil == HACKGUTLAGER)
        and isinstance(entitaet, str)
        and valid_entity_id(entitaet)
    }


def anlage(hass: HomeAssistant, eintrag) -> dict:
    """Eine Anlage für die Karte: Teile, Verbindungen, Entitäten, eigene Werte.

    eigene_antippen: welche der eigenen Werte erst beim Antippen des
    Teils erscheinen, siehe CONF_EIGENE_ANTIPPEN. eigene_kurve: welche
    beim Antippen als Kurve erscheinen, siehe CONF_EIGENE_KURVE.
    beim_tippen: was ein Tipp auf das Bild eines Teils öffnet, siehe
    CONF_BEIM_TIPPEN.

    vorrat_schreibbar: ob "Lieferung eintragen" den Vorrat an der Anlage
    erhöht - danach richtet sich der Hinweis vor dem OK. nachtragen: dass
    sich frühere Lieferungen nur für die Übersicht eintragen lassen. Nach
    einem Update ohne Neustart fehlt es, die Karte bietet es dann nicht an.

    version: die Version der Integration - "Anlage melden" trägt sie ins
    Formular auf GitHub ein. direkt_melden: dass sich die Anlage auch ohne
    GitHub melden lässt, siehe meldung.py. alles_lesen: dass die Meldung
    dafür alle Werte der Heizung liest, mit 2 auch, dass sie unvollständig
    nur auf ausdrücklichen Wunsch hinausgeht. Auch das fehlt nach einem
    Update ohne Neustart, ebenso nachrichten. Dazu kommt, was die Karte von
    sich aus zur Meldung zeigt, siehe meldung.karte_zeigt.

    Ein Teil, das die Anlage nicht führt, fehlt - und mit ihm die Leitung
    zu allem, was laut Auswahl an ihm hängt.
    """
    coordinator = eintrag.runtime_data
    komponenten = [k for k in coordinator.components if k in COMPONENTS]
    optionen = {**eintrag.data, **eintrag.options}
    speicher = [
        k for k in komponenten if k in WARMWASSER_SPEICHER and not coordinator.frischwassermodul(k)
    ]
    wege = verbindungen(komponenten, optionen.get(CONF_VERBINDUNGEN), speicher)
    lade = ziele(komponenten, optionen.get(CONF_VERBINDUNGEN), speicher)
    eigene = eigene_werte(optionen.get(CONF_EIGENE_WERTE))
    vorhanden = [
        komponente
        for komponente in komponenten
        if komponente not in OHNE_KACHEL and _vorhanden(coordinator, komponente)
    ]
    am_kessel = [komponente for komponente in vorhanden if komponente in BEIM_KESSEL]
    gezeigt = []
    for komponente in vorhanden:
        if komponente in BEIM_KESSEL:
            continue
        gezeigt.append(komponente)
        if komponente == "kessel":
            gezeigt.extend(am_kessel)
    gezeigt.extend(komponente for komponente in am_kessel if komponente not in gezeigt)
    teile = [
        _teil_mit_wegen(coordinator, komponente, wege, lade, gezeigt) for komponente in gezeigt
    ]
    hackgut = _hackgutlager(coordinator) if "kessel" in gezeigt else None
    if hackgut:
        teile.insert(gezeigt.index("kessel") + 1 + len(am_kessel), hackgut)
    return {
        "eintrag": eintrag.entry_id,
        "titel": eintrag.title,
        "zeitprogramme_bereit": coordinator.zeitprogramme_geprueft,
        "vorrat_schreibbar": coordinator.vorrat_an_der_anlage,
        "nachtragen": True,
        "version": VERSION,
        "direkt_melden": True,
        "alles_lesen": 2,
        **karte_zeigt(hass, eintrag),
        "teile": teile,
        "entitaeten": entitaeten(hass, eintrag.entry_id),
        "eigene": eigene,
        "eigene_antippen": ohne_kurve(
            eigene_antippen(optionen.get(CONF_EIGENE_ANTIPPEN), eigene),
            eigene_kurve(optionen.get(CONF_EIGENE_KURVE), eigene),
        ),
        "eigene_kurve": eigene_kurve(optionen.get(CONF_EIGENE_KURVE), eigene),
        "beim_tippen": beim_tippen(optionen.get(CONF_BEIM_TIPPEN)),
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/uebersicht"})
@callback
def _ws_uebersicht(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Alle geladenen Anlagen für die Karte "ETA Übersicht".

    wartend: Anlagen, die eingerichtet sind, aber beim Laden nicht
    geantwortet haben - etwa nach einem Stromausfall, wenn Home Assistant
    vor der Heizung wieder läuft. Home Assistant versucht es dann von
    selbst weiter; die Karte sagt so lange, dass die Heizung nicht
    antwortet, statt "keine Anlage eingerichtet".
    """
    connection.send_result(
        msg["id"],
        {
            "anlagen": [
                anlage(hass, eintrag)
                for eintrag in hass.config_entries.async_loaded_entries(DOMAIN)
            ],
            "wartend": [
                {"eintrag": eintrag.entry_id, "titel": eintrag.title}
                for eintrag in hass.config_entries.async_entries(DOMAIN)
                if eintrag.state is ConfigEntryState.SETUP_RETRY
            ],
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/aenderungen"})
@callback
def _ws_aenderungen(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Meldet einer offenen Karte, dass sich die Einrichtung einer Anlage geändert hat.

    Das Ereignis selbst trägt nichts - die Karte fragt daraufhin mit
    "uebersicht" neu nach, siehe aenderungen_melden.
    """

    @callback
    def weitergeben() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, GEAENDERT, weitergeben)
    connection.send_result(msg["id"])


def _geladen(hass: HomeAssistant, entry_id: str):
    """Die geladene Anlage mit dieser Kennung oder None."""
    return next(
        (
            eintrag
            for eintrag in hass.config_entries.async_loaded_entries(DOMAIN)
            if eintrag.entry_id == entry_id
        ),
        None,
    )


def saison(coordinator) -> dict:
    """Der Heizsaison-Rückblick für das Diagramm der Karte, siehe saison.Rueckblick.

    bereit ist False, solange nach dem Start noch nichts gerechnet ist.
    monate ist leer, wenn die Langzeitstatistik nichts hergibt. preis: der
    heutige Pelletpreis je Tonne, None ohne Preis und am Hackgutkessel -
    die Karte rechnet damit die Kosten wie die Sensoren. brennstoff: was
    der Kessel verbrennt, danach richten sich die Texte. einheit: worin
    die Mengen stehen, am Hackgutkessel nach Wahl auch Kubikmeter.
    """
    ergebnis = coordinator.saison.data if coordinator.saison is not None else None
    if ergebnis is None:
        return {"bereit": False, "monate": []}
    return {
        "bereit": True,
        "saison": ergebnis.saison,
        "vorsaison": ergebnis.vorsaison,
        "verbrauch": ergebnis.verbrauch,
        "verbrauch_vorsaison": ergebnis.verbrauch_vorsaison,
        "vorsaison_vollstaendig": ergebnis.vorsaison_vollstaendig,
        "vergleich_ab": ergebnis.vergleich_ab.isoformat() if ergebnis.vergleich_ab else None,
        "verbrauch_vergleich": ergebnis.verbrauch_vergleich,
        "vorjahr_bis_heute": ergebnis.verbrauch_vorjahr_bis_heute,
        "vergleich": ergebnis.vergleich,
        "daten_ab": ergebnis.daten_ab.isoformat() if ergebnis.daten_ab else None,
        "preis": coordinator.pellet_preis if coordinator.pellet_preis > 0 and not coordinator.hackgut else None,
        "brennstoff": "hackgut" if coordinator.hackgut else "pellet",
        "einheit": "m³" if coordinator.hackgut_in_m3 else "kg",
        "monate": ergebnis.monate,
    }


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/saison", vol.Required("eintrag"): str}
)
@callback
def _ws_saison(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Der Heizsaison-Rückblick einer Anlage, erst wenn jemand das Diagramm öffnet.

    Über diesen Befehl statt über Attribute der Sensoren: Die Monatswerte
    landeten sonst mit jeder Änderung in der Datenbank von Home Assistant.
    """
    eintrag = _geladen(hass, msg["eintrag"])
    if eintrag is None:
        connection.send_error(msg["id"], "nicht_gefunden", "Diese Anlage ist gerade nicht geladen")
        return
    connection.send_result(msg["id"], saison(eintrag.runtime_data))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/eigene_werte",
        vol.Required("eintrag"): str,
        vol.Required("werte"): {str: [str]},
        vol.Optional("antippen"): {str: [str]},
        vol.Optional("kurve"): {str: [str]},
        vol.Optional("tippen"): {str: str},
    }
)
@websocket_api.require_admin
@callback
def _ws_eigene_werte(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Speichert, was die Karte bei welchem Teil zusätzlich zeigt und was ein Tipp auf sein Bild öffnet.

    Das Zahnrad an der Karte schickt die Auswahl aller Teile auf einmal;
    sie ersetzt die bisherige. Gespeichert wird in den Optionen der
    Einrichtung, neu geladen wird dafür nichts - die Karte zeichnet mit
    der Antwort neu, und auf den übrigen Geräten fragen die offenen Karten
    neu nach. Nur Administratoren: Wer die Karte bloß ansieht,
    ändert nicht, was alle sehen.

    "antippen" nennt je Teil die Werte, die erst beim Antippen
    erscheinen, siehe CONF_EIGENE_ANTIPPEN, "kurve" die, die dann als
    Kurve erscheinen, siehe CONF_EIGENE_KURVE. "tippen" nennt je Teil die
    Entität hinter seinem Bild, siehe CONF_BEIM_TIPPEN. Fehlt eines davon,
    bleibt dort die bisherige Wahl für alle Werte, die weiter gewählt
    sind: So löscht eine Karte, die der Browser noch in einer älteren
    Fassung hält, nichts davon. Ein Wert steht nie in beiden, die Kurve
    geht vor.
    """
    eintrag = _geladen(hass, msg["eintrag"])
    if eintrag is None:
        connection.send_error(msg["id"], "nicht_gefunden", "Diese Anlage ist gerade nicht geladen")
        return
    sauber = eigene_werte(msg["werte"])
    kurve = eigene_kurve(msg.get("kurve", eintrag.options.get(CONF_EIGENE_KURVE)), sauber)
    antippen = ohne_kurve(
        eigene_antippen(msg.get("antippen", eintrag.options.get(CONF_EIGENE_ANTIPPEN)), sauber),
        kurve,
    )
    tippen = beim_tippen(msg.get("tippen", eintrag.options.get(CONF_BEIM_TIPPEN)))
    hass.config_entries.async_update_entry(
        eintrag,
        options={
            **eintrag.options,
            CONF_EIGENE_WERTE: sauber,
            CONF_EIGENE_ANTIPPEN: antippen,
            CONF_EIGENE_KURVE: kurve,
            CONF_BEIM_TIPPEN: tippen,
        },
    )
    connection.send_result(
        msg["id"], {"eigene": sauber, "antippen": antippen, "kurve": kurve, "tippen": tippen}
    )
    async_dispatcher_send(hass, GEAENDERT)
