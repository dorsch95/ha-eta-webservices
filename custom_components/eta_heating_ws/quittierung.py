"""Störungen, die jemand nur in Home Assistant quittiert hat.

Manche Störung steht lange an, obwohl sie bekannt ist, etwa ein defekter
Fühler, der erst im Frühjahr getauscht wird. Quittiert zählt sie nicht
mehr mit, und der Störungsmelder ist wieder frei für die nächste.

An die Heizung geht dabei nichts: Dort steht die Störung weiter an. Die
Quittierung gilt für genau diese Meldung und übersteht einen Neustart von
Home Assistant. Nennt die Heizung die Meldung nicht mehr, verfällt sie.
Kommt die Meldung danach wieder, ist sie eine neue Störung.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from . import logbuch
from .const import DOMAIN

if TYPE_CHECKING:
    from .api import ETAError
    from .coordinator import ETADataUpdateCoordinator

_MESSWERT = re.compile(
    r"\d+[.,]\d+|\d+(?=\s*(?:°C|m?bar|%|l/min|l/h|kWh?|mV|kV|mA|U/min|Pa|kg|ppm)(?!\w))"
)
"""Ein Messwert mitten in einer Meldung, etwa "Wasserdruck zu niedrig 0,85 bar".

Er ändert sich, ohne dass es eine andere Störung ist. Eine ganze Zahl ohne
Einheit zählt dagegen mit: "Fühler 1" ist nicht "Fühler 2". Einheiten aus
einem einzelnen Buchstaben stehen deshalb nicht dabei: "Ausgang 1 A"
könnte auch ein Name sein, und eine neue Störung darf nie als bekannt
gelten. Dasselbe Muster steht im Blueprint "Störung melden".
"""


def _kennung(block: str | None, meldung: str | None) -> tuple[str, str]:
    text = _MESSWERT.sub("0", meldung or "")
    return (block or "").strip().casefold(), text.strip().casefold()


def kennung(fehler: ETAError) -> tuple[str, str]:
    """Woran eine quittierte Meldung wiedererkannt wird: Funktionsblock und Text, ohne ihre Uhrzeit."""
    return _kennung(fehler.fub, fehler.msg)


def speicher(hass: HomeAssistant, entry_id: str) -> Store:
    """Die Datei mit den quittierten Störungen einer Anlage."""
    return Store(hass, 1, f"{DOMAIN}.quittiert_{entry_id}")


class Quittierungen:
    """Welche Störungen einer Anlage in Home Assistant quittiert sind."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self._kennungen: set[tuple[str, str]] = set()

    def __contains__(self, fehler: ETAError) -> bool:
        return kennung(fehler) in self._kennungen

    async def laden(self) -> None:
        """Holt den Stand von vor dem Neustart, bevor die erste Störungsliste gelesen wird."""
        gespeichert = await speicher(self._hass, self._entry_id).async_load() or {}
        self._kennungen = {(block, text) for block, text in gespeichert.get("stoerungen", [])}

    async def _speichern(self) -> None:
        await speicher(self._hass, self._entry_id).async_save(
            {"stoerungen": sorted(map(list, self._kennungen))}
        )

    async def abgleichen(self, stoerungen: list[ETAError]) -> None:
        """Lässt verfallen, was die Heizung nicht mehr meldet."""
        bleiben = self._kennungen & set(map(kennung, stoerungen))
        if bleiben != self._kennungen:
            self._kennungen = bleiben
            await self._speichern()

    async def setzen(self, fehler: ETAError, quittiert: bool) -> None:
        """Quittiert diese Meldung oder nimmt es zurück."""
        if quittiert:
            self._kennungen.add(kennung(fehler))
        else:
            self._kennungen.discard(kennung(fehler))
        await self._speichern()


async def async_quittieren(
    coordinator: ETADataUpdateCoordinator,
    block: str,
    meldung: str,
    quittiert: bool,
    context: Context | None = None,
) -> bool:
    """Quittiert eine anstehende Störung in Home Assistant oder nimmt es zurück.

    An die Heizung geht nichts. False, wenn dort keine solche Meldung mehr
    ansteht oder sie schon so geführt wird. Gesucht wird wie beim
    Wiedererkennen: Hat sich seit der Anzeige nur ein Messwert in der
    Meldung geändert, ist es dieselbe.
    """
    gesucht = _kennung(block, meldung)
    bisher = coordinator.errors if quittiert else coordinator.quittiert
    fehler = next((f for f in bisher if kennung(f) == gesucht), None)
    if fehler is None:
        return False
    await coordinator.quittierungen.setzen(fehler, quittiert)
    coordinator.stoerungen_ordnen([*coordinator.errors, *coordinator.quittiert])
    coordinator.async_update_listeners()
    await logbuch.stoerung_quittiert(
        coordinator.hass, coordinator.config_entry.entry_id, fehler, quittiert, context
    )
    return True


@callback
def async_quittierung_anmelden(hass: HomeAssistant) -> None:
    """Meldet den Befehl an, mit dem die Karte quittiert."""
    websocket_api.async_register_command(hass, _ws_quittieren)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/stoerung_quittieren",
        vol.Required("eintrag"): str,
        vol.Required("block"): str,
        vol.Required("meldung"): str,
        vol.Required("quittiert"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_quittieren(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Quittiert eine Störung in Home Assistant. Nur Administratoren: Danach sieht sie niemand mehr."""
    eintrag = next(
        (e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id == msg["eintrag"]),
        None,
    )
    if eintrag is None:
        connection.send_error(msg["id"], "nicht_gefunden", "Diese Anlage ist gerade nicht geladen")
        return
    erledigt = await async_quittieren(
        eintrag.runtime_data, msg["block"], msg["meldung"], msg["quittiert"], connection.context(msg)
    )
    connection.send_result(msg["id"], {"erledigt": erledigt})
