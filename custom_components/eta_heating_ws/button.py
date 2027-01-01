"""Knöpfe am Kessel: Entaschen und den Aschebox-Plan abbrechen.

Beide entstehen nur, wenn die Anlage die Entaschentaste als beschreibbar
mit genau zwei Zuständen meldet.
"""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import logbuch
from .api import ETAApiError
from .const import STUECKHOLZ_ENTASCHEN
from .coordinator import ETAConfigEntry, ETADataUpdateCoordinator
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen
from .switch import KESSEL_ZUSTAENDE, Gegenkontrolle, vorwegnahme_pruefen


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = []
    for key, definition in (
        ("kessel_entaschen", coordinator.entaschen_def),
        (STUECKHOLZ_ENTASCHEN, coordinator.stueckholz_entaschen_def),
    ):
        if definition is not None:
            entities.append(ETAEntaschenKnopf(coordinator, key, definition))
    if coordinator.aschebox is not None:
        entities.append(ETAAscheboxAbbrechenKnopf(coordinator))
    ids_vorschlagen(coordinator.feste_ids, "button", entities)
    geraete_zuordnen(coordinator, entities)
    async_add_entities(entities)


class ETAEntaschenKnopf(Gegenkontrolle, ButtonEntity):
    """Drückt eine Entaschentaste - wie am Display.

    Der Kessel geht davon nicht aus. Die Taste merkt die Entaschung nur
    vor, sie folgt nach dem nächsten Glutabbrand. So lange steht die Taste
    auf "Ein", danach stellt die Anlage sie selbst zurück. Das Attribut
    vorgemerkt sagt, wie sie steht. Zurücknehmen lässt es sich mit der
    Aktion "Entaschung zurücknehmen", die Karte tut das beim zweiten Tippen.

    Drücken schreibt immer "Ein", nie abwechselnd: Eine Automatisierung,
    die regelmäßig entascht, nähme sonst eine Vormerkung zurück, die noch
    offen ist.
    """

    _attr_has_entity_name = True
    _attr_icon = "mdi:delete-sweep"

    def __init__(self, coordinator: ETADataUpdateCoordinator, key: str, definition: dict) -> None:
        super().__init__(coordinator)
        self._key = key
        self._definition = definition
        self._attr_translation_key = key
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info
        self._erwartet: bool | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0

    def _nachzulesen(self) -> dict[str, str]:
        return {self._key: self._definition["uri"]}

    def _dazu_lesen(self) -> tuple[str, ...]:
        return KESSEL_ZUSTAENDE

    def _gemeldet(self) -> bool:
        wert = (self.coordinator.data or {}).get(self._key)
        return wert is not None and (wert.text or "").strip() == self._definition["ein_text"]

    @property
    def vorgemerkt(self) -> bool:
        """Steht die Taste auf "Ein"? Nach dem Drücken schon, bevor die Anlage es bestätigt."""
        return self._gemeldet() if self._erwartet is None else self._erwartet

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"vorgemerkt": self.vorgemerkt}

    @callback
    def _handle_coordinator_update(self) -> None:
        """Gibt die Vorwegnahme auf, sobald die Anlage bestätigt hat, siehe switch.vorwegnahme_pruefen."""
        if self._erwartet is not None:
            vorbei = self._gemeldet() == self._erwartet
            if not vorbei:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self.coordinator, self._widerspruch, self._erwartet_seit
                )
            if vorbei:
                self._erwartet = None
        super()._handle_coordinator_update()

    async def _schreiben(self, ein: bool) -> None:
        self._kontrolle_beenden()
        try:
            await self.coordinator.client.async_set_value(
                self._definition["uri"], self._definition["ein_roh" if ein else "aus_roh"]
            )
        except ETAApiError as err:
            raise HomeAssistantError(f"Die Anlage hat die Entaschentaste nicht angenommen: {err}") from err
        self._erwartet = ein
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        self._kontrolle_starten()
        self.async_write_ha_state()

    async def async_press(self) -> None:
        kontext = self._context
        await self._schreiben(True)
        await logbuch.aenderung(self, None, logbuch.texte(self.hass)["gedrueckt"], kontext=kontext)
        await self.coordinator.async_request_refresh()

    async def async_zuruecknehmen(self) -> None:
        """Nimmt eine vorgemerkte Entaschung zurück, der Kessel entascht dann wieder nach Bedarf.

        Ist nichts vorgemerkt, geschieht nichts. Läuft die Entaschung
        schon, wird sie nicht unterbrochen. Und was der Aschebox-Plan
        gedrückt hat, stellt er selbst zurück.
        """
        if not self.vorgemerkt:
            return
        kontext = self._context
        daten = self.coordinator.data or {}
        zustaende = [daten[key].text for key in ("kessel_zustand", "twin_zustand") if daten.get(key) is not None]
        if any((text or "").strip().casefold() == "entaschen" for text in zustaende):
            raise HomeAssistantError("Der Kessel entascht gerade. Das lässt sich nicht mehr zurücknehmen.")
        plan = self.coordinator.aschebox
        if self._key == "kessel_entaschen" and plan is not None and plan.phase == "entaschen":
            raise HomeAssistantError("Der Aschebox-Plan entascht gerade. Brich dafür den Plan ab.")
        await self._schreiben(False)
        await logbuch.aenderung(
            self, logbuch.ein_aus(self.hass, True), logbuch.ein_aus(self.hass, False), kontext=kontext
        )
        await self.coordinator.async_request_refresh()


class _OhneEntaschen(ButtonEntity):
    """Ein Knopf, der keine Entaschentaste ist."""

    async def async_zuruecknehmen(self) -> None:
        """Die Aktion "Entaschung zurücknehmen" gilt nur für die Knöpfe zum Entaschen."""
        raise HomeAssistantError("Dieser Knopf ist keine Entaschentaste. Wähle einen Knopf zum Entaschen.")


class ETAAscheboxAbbrechenKnopf(_OhneEntaschen):
    """Bricht den Aschebox-Plan ab - nur verfügbar, solange einer läuft."""

    _attr_has_entity_name = True
    _attr_translation_key = "aschebox_plan_abbrechen"
    _attr_icon = "mdi:close-circle-outline"
    _attr_should_poll = False

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        self._plan = coordinator.aschebox
        self._attr_unique_id = f"eta_static_{coordinator.config_entry.entry_id}_aschebox_plan_abbrechen"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self._plan.phase != "aus"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._plan.zuhoeren(self._geaendert))

    @callback
    def _geaendert(self) -> None:
        self.async_write_ha_state()

    async def async_press(self) -> None:
        await self._plan.abbrechen()
