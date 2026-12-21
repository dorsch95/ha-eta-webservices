"""Die Aktionen "Dashboard-Karte erzeugen", "Pelletlieferung eintragen" und
"Letzte Lieferung zurücknehmen".

Die beiden zum Pelletlager stehen in async_aktionen_registrieren.

Zur ersten:

Liefert die Karte zugeschnitten auf die eingerichtete Anlage: nur die
angekreuzten Komponenten, genau so viele Pufferfühler wie vorhanden und
die Entitäts-IDs, die es in dieser Installation wirklich gibt - auch wenn
jemand eine umbenannt hat. Kein Python, kein Kopieren aus dem Repo, und
Werkzeuge wie Spook finden keine unbekannten Entitäten.

Aufruf unter Entwicklerwerkzeuge -> Aktionen. Die Antwort ist die fertige
Karte und lässt sich unverändert in eine manuelle Karte einfügen.
"""

from __future__ import annotations

import json
import re

import voluptuous as vol
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from homeassistant.util import dt as dt_util

from . import logbuch
from .const import DOMAIN, MAX_LAGER_MAXIMUM, MAX_PELLET_PREIS, PUFFER_SPEICHER
from .coordinator import puffer_fuehler_schluessel
from .entitaets_ids import feste_entity_id
from .karte import responsive_karte

AKTION_KARTE = "karte_erzeugen"
AKTION_LIEFERUNG = "lieferung_eintragen"
AKTION_RUECKNAHME = "lieferung_zuruecknehmen"
CONF_EINTRAG = "config_entry_id"
CONF_DATUM = "datum"
CONF_MENGE = "menge"
CONF_PREIS = "preis"

_ENTITAET = re.compile(
    r"\b(?:sensor|binary_sensor|switch|select|climate|button|datetime)\.eta_heizung_[a-z0-9_]+"
)
"""Die Entitäten der Integration, wie die Karte sie nennt - auch die Knöpfe und
die Uhrzeit des Aschebox-Plans, damit eine umbenannte nicht ins Leere zeigt."""


def async_aktionen_registrieren(hass: HomeAssistant) -> None:
    """Meldet die Aktionen der Integration bei Home Assistant an.

    "Pelletlieferung eintragen" nimmt Datum, Menge in kg und den Preis in
    Euro je Tonne. Sie merkt sich die Lieferung, übernimmt den Preis und
    erhöht den Vorrat an der Anlage um die Menge - das Letzte nur, wenn
    die Anlage ihn als beschreibbar meldet. Die Antwort nennt den neuen
    Vorrat oder sagt, dass er am Display einzustellen ist.

    "Letzte Lieferung zurücknehmen" macht die zuletzt eingetragene
    Lieferung rückgängig, etwa nach einem Tippfehler bei der Menge, siehe
    ETADataUpdateCoordinator.async_lieferung_zuruecknehmen. Die Antwort
    nennt die Lieferung und den neuen Vorrat.
    """

    async def lieferung_eintragen(call: ServiceCall) -> ServiceResponse:
        eintrag = _eintrag_waehlen(hass, call.data.get(CONF_EINTRAG))
        coordinator = eintrag.runtime_data
        datum = call.data.get(CONF_DATUM) or dt_util.now().date()
        vorrat = await coordinator.async_lieferung_eintragen(
            datum, call.data[CONF_MENGE], call.data.get(CONF_PREIS)
        )
        await logbuch.lieferung(
            hass, eintrag.entry_id, call.data[CONF_MENGE], False, getattr(call, "context", None)
        )
        return {"vorrat_geschrieben": vorrat is not None, "vorrat": vorrat}

    async def lieferung_zuruecknehmen(call: ServiceCall) -> ServiceResponse:
        eintrag = _eintrag_waehlen(hass, call.data.get(CONF_EINTRAG))
        lieferung, vorrat = await eintrag.runtime_data.async_lieferung_zuruecknehmen()
        await logbuch.lieferung(
            hass, eintrag.entry_id, lieferung["menge"], True, getattr(call, "context", None)
        )
        return {
            "lieferung": lieferung,
            "vorrat_geschrieben": vorrat is not None,
            "vorrat": vorrat,
        }

    hass.services.async_register(
        DOMAIN,
        AKTION_RUECKNAHME,
        lieferung_zuruecknehmen,
        schema=vol.Schema({vol.Optional(CONF_EINTRAG): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )

    hass.services.async_register(
        DOMAIN,
        AKTION_LIEFERUNG,
        lieferung_eintragen,
        schema=vol.Schema(
            {
                vol.Optional(CONF_EINTRAG): cv.string,
                vol.Optional(CONF_DATUM): cv.date,
                vol.Required(CONF_MENGE): vol.All(
                    vol.Coerce(float), vol.Range(min=1, max=MAX_LAGER_MAXIMUM)
                ),
                vol.Optional(CONF_PREIS): vol.All(
                    vol.Coerce(float), vol.Range(min=0, max=MAX_PELLET_PREIS)
                ),
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def karte_erzeugen(call: ServiceCall) -> ServiceResponse:
        eintrag = _eintrag_waehlen(hass, call.data.get(CONF_EINTRAG))
        return karte_fuer_eintrag(hass, eintrag)

    hass.services.async_register(
        DOMAIN,
        AKTION_KARTE,
        karte_erzeugen,
        schema=vol.Schema({vol.Optional(CONF_EINTRAG): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )


def _eintrag_waehlen(hass: HomeAssistant, eintrag_id: str | None):
    """Der gemeinte Eintrag - bei nur einer Anlage muss niemand wählen."""
    geladen = hass.config_entries.async_loaded_entries(DOMAIN)
    if eintrag_id:
        for eintrag in geladen:
            if eintrag.entry_id == eintrag_id:
                return eintrag
        raise ServiceValidationError(
            "Diese ETA-Heizung ist nicht eingerichtet oder gerade nicht geladen."
        )
    if len(geladen) == 1:
        return geladen[0]
    if not geladen:
        raise ServiceValidationError("Es ist keine ETA-Heizung geladen.")
    raise ServiceValidationError(
        "Es sind mehrere ETA-Heizungen eingerichtet - bitte eine auswählen."
    )


def karte_fuer_eintrag(hass: HomeAssistant, eintrag) -> dict:
    """Baut die Karte für diesen Eintrag mit seinen tatsächlichen Entitäten."""
    coordinator = eintrag.runtime_data
    fuehler = {
        komponente: len(puffer_fuehler_schluessel(coordinator.sensor_defs, komponente))
        for komponente in PUFFER_SPEICHER
    }
    karte = responsive_karte(coordinator.components, fuehler)

    registry = er.async_get(hass)
    tatsaechlich: dict[str, str] = {}
    for eintrag_reg in er.async_entries_for_config_entry(registry, eintrag.entry_id):
        vorgabe = feste_entity_id(
            coordinator.deutsche_namen, eintrag_reg.domain, eintrag_reg.translation_key
        )
        if vorgabe:
            tatsaechlich[vorgabe] = eintrag_reg.entity_id

    return karte_anpassen(karte, tatsaechlich)


def karte_anpassen(karte: dict, tatsaechlich: dict[str, str]) -> dict:
    """Setzt die echten IDs ein und lässt weg, was es nicht gibt.

    tatsaechlich ordnet jeder vorgesehenen ID die ID zu, unter der die
    Entität in dieser Installation geführt wird. Elemente, deren Entität
    fehlt - etwa der Kesselschalter ohne freigegebenen Schreibzugriff -,
    entfallen samt ihrer Bedingung.
    """
    text = _ENTITAET.sub(
        lambda treffer: tatsaechlich.get(treffer[0], treffer[0]), json.dumps(karte)
    )
    vorhanden = set(tatsaechlich.values())
    return _ohne_fehlende(json.loads(text), vorhanden)


def _genannt(element) -> set[str]:
    """Die Entitäten, an denen ein Element selbst hängt."""
    if not isinstance(element, dict):
        return set()
    namen = {element.get("entity")}
    for bedingung in element.get("conditions", []) or []:
        if isinstance(bedingung, dict):
            namen.add(bedingung.get("entity"))
    ziel = (element.get("tap_action") or {}).get("target") or {}
    namen.add(ziel.get("entity_id"))
    return {n for n in namen if isinstance(n, str) and _ENTITAET.fullmatch(n)}


def _ohne_fehlende(knoten, vorhanden: set[str]):
    if isinstance(knoten, dict):
        for liste in ("cards", "elements"):
            if isinstance(knoten.get(liste), list):
                knoten[liste] = [
                    _ohne_fehlende(kind, vorhanden)
                    for kind in knoten[liste]
                    if _genannt(kind) <= vorhanden
                ]
        if isinstance(knoten.get("card"), dict):
            knoten["card"] = _ohne_fehlende(knoten["card"], vorhanden)
        if "state_image" in knoten and knoten.get("entity") not in vorhanden:
            knoten.pop("state_image")
            knoten.pop("entity", None)
    return knoten
