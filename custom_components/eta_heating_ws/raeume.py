"""Die Räume einer Einzelraumregelung für die Karte "ETA Räume".

So eine Anlage regelt jeden Raum für sich, mit eigenem Fühler, eigenem
Sollwert und eigenem Ventil. In der Karte "ETA Übersicht" wären elf Räume
zu viel, deshalb haben sie eine eigene: eine Tabelle mit einer Zeile je
Raum, darüber der gemeinsame Heizkreis.

Verstellt wird der Sollwert über den Thermostat des Raums, siehe
climate.ETARaumThermostat. Einen eigenen Befehl dafür gibt es nicht.
"""

from __future__ import annotations

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN, HEIZKREIS_NAMEN, KARTE_RAEUME, URL_OBERFLAECHE, VERSION
from .uebersicht import _name_des_teils, entitaeten

WERTE = ("temperatur", "soll", "ventil", "zustand", "thermostat")
"""Was die Karte je Raum an Entitäten bekommt, soweit es sie gibt."""


def karte_adresse() -> str:
    """Die Adresse der Karte, mit der Version als Anhang - nach einem Update lädt der Browser sie neu."""
    return f"{URL_OBERFLAECHE}/{KARTE_RAEUME}?v={VERSION}"


@callback
def async_karte_anmelden(hass: HomeAssistant) -> None:
    """Meldet den Websocket-Befehl an und lässt jedes Dashboard die Karte laden."""
    websocket_api.async_register_command(hass, _ws_raeume)
    if "frontend" in hass.config.components:
        add_extra_js_url(hass, karte_adresse())


def anlage(hass: HomeAssistant, eintrag) -> dict | None:
    """Die Räume einer Anlage in der Reihenfolge am Display, oder None ohne Einzelraumregelung."""
    coordinator = eintrag.runtime_data
    if not coordinator.raeume:
        return None
    ids = entitaeten(hass, eintrag.entry_id)
    heizkreis = coordinator.raum_heizkreis()
    praefix = HEIZKREIS_NAMEN[heizkreis][0] if heizkreis else None
    return {
        "eintrag": eintrag.entry_id,
        "titel": eintrag.title,
        "raeume": [
            {
                "id": raum,
                "name": _name_des_teils(coordinator, raum) or raum,
                **{wert: ids[f"{raum}_{wert}"] for wert in WERTE if f"{raum}_{wert}" in ids},
            }
            for raum in coordinator.raeume
        ],
        "vorlauf": ids.get(f"{praefix}_vorlauf"),
        "pumpe": ids.get(f"{praefix}_anforderung"),
        "verbindung": ids.get("verbindung"),
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/raeume"})
@callback
def _ws_raeume(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Alle geladenen Anlagen mit Einzelraumregelung."""
    anlagen = (anlage(hass, eintrag) for eintrag in hass.config_entries.async_loaded_entries(DOMAIN))
    connection.send_result(msg["id"], {"anlagen": [eine for eine in anlagen if eine]})
