"""Die Aktionen "Pelletlieferung eintragen", "Letzte Lieferung zurücknehmen" und "Entaschung zurücknehmen".

Alle stehen in async_aktionen_registrieren.
"""

from __future__ import annotations

import voluptuous as vol
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service
from homeassistant.util import dt as dt_util

from . import logbuch
from .const import DOMAIN, MAX_LAGER_MAXIMUM, MAX_PELLET_PREIS

AKTION_LIEFERUNG = "lieferung_eintragen"
AKTION_RUECKNAHME = "lieferung_zuruecknehmen"
AKTION_ENTASCHUNG = "entaschung_zuruecknehmen"
CONF_EINTRAG = "config_entry_id"
CONF_DATUM = "datum"
CONF_MENGE = "menge"
CONF_PREIS = "preis"
CONF_NACHTRAGEN = "nachtragen"


def async_aktionen_registrieren(hass: HomeAssistant) -> None:
    """Meldet die Aktionen der Integration bei Home Assistant an.

    "Pelletlieferung eintragen" nimmt Datum, Menge in kg und den Preis in
    Euro je Tonne. Sie merkt sich die Lieferung, übernimmt den Preis und
    erhöht den Vorrat an der Anlage um die Menge - das Letzte nur, wenn
    die Anlage ihn als beschreibbar meldet. Die Antwort nennt den neuen
    Vorrat oder sagt, dass er am Display einzustellen ist. Mit
    "nachtragen" kommt eine frühere Lieferung nur in die Übersicht, Vorrat
    und Pelletpreis bleiben, wie sie sind.

    "Letzte Lieferung zurücknehmen" macht die zuletzt eingetragene
    Lieferung rückgängig, etwa nach einem Tippfehler bei der Menge, siehe
    ETADataUpdateCoordinator.async_lieferung_zuruecknehmen. Die Antwort
    nennt die Lieferung und den neuen Vorrat.

    "Entaschung zurücknehmen" stellt eine Entaschentaste wieder auf "Aus",
    siehe button.ETAEntaschenKnopf.async_zuruecknehmen.
    """

    async def lieferung_eintragen(call: ServiceCall) -> ServiceResponse:
        eintrag = _eintrag_waehlen(hass, call.data.get(CONF_EINTRAG))
        coordinator = eintrag.runtime_data
        datum = call.data.get(CONF_DATUM) or dt_util.now().date()
        nachtrag = call.data.get(CONF_NACHTRAGEN, False)
        vorrat = await coordinator.async_lieferung_eintragen(
            datum, call.data[CONF_MENGE], call.data.get(CONF_PREIS), nachtrag
        )
        await logbuch.lieferung(
            hass,
            eintrag.entry_id,
            call.data[CONF_MENGE],
            "nachgetragen" if nachtrag else "geliefert",
            getattr(call, "context", None),
            datum,
        )
        return {"vorrat_geschrieben": vorrat is not None, "vorrat": vorrat}

    async def lieferung_zuruecknehmen(call: ServiceCall) -> ServiceResponse:
        eintrag = _eintrag_waehlen(hass, call.data.get(CONF_EINTRAG))
        lieferung, vorrat = await eintrag.runtime_data.async_lieferung_zuruecknehmen()
        await logbuch.lieferung(
            hass,
            eintrag.entry_id,
            lieferung["menge"],
            "zurueckgenommen",
            getattr(call, "context", None),
        )
        return {
            "lieferung": lieferung,
            "vorrat_geschrieben": vorrat is not None,
            "vorrat": vorrat,
        }

    async_register_platform_entity_service(
        hass,
        DOMAIN,
        AKTION_ENTASCHUNG,
        entity_domain="button",
        schema=None,
        func="async_zuruecknehmen",
    )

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
                vol.Optional(CONF_NACHTRAGEN, default=False): cv.boolean,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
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
