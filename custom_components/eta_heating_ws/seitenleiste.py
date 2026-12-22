"""Der Eintrag "ETA" in der Seitenleiste von Home Assistant.

Er öffnet eine eigene Seite mit der Karte "ETA Übersicht", je Heizung
eine. Die Seite ist zusätzlich da: An den Dashboards des Nutzers ändert
sich nichts. Sie steckt in derselben Datei wie die Karte, siehe EtaSeite
in eta-uebersicht-karte.js.

Wer den Eintrag sieht, steht je Heizung unter Konfigurieren, siehe
CONF_SEITENLEISTE. Mit mehreren Heizungen gibt es trotzdem nur einen
Eintrag: Es gibt ihn, solange ihn eine davon zeigen will, und für alle
Personen, sobald eine für alle freigegeben ist. Die Seite selbst lässt für
Personen ohne Verwaltungsrechte die übrigen Heizungen weg.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.frontend import (
    DATA_PANELS,
    async_register_built_in_panel,
    async_remove_panel,
)
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import (
    CONF_SEITENLEISTE,
    DEFAULT_SEITENLEISTE,
    DOMAIN,
    SEITENLEISTE_ALLE,
    SEITENLEISTE_AUS,
    SEITENLEISTE_WAHL,
)
from .uebersicht import karte_adresse

_LOGGER = logging.getLogger(__name__)

SEITE_PFAD = "eta_heizung"
"""Die Adresse der Seite.

Mit Unterstrich: Dashboards des Nutzers tragen immer einen Bindestrich in
der Adresse, die beiden kommen sich so nie in die Quere.
"""
SEITE_ELEMENT = "eta-seite"
SEITE_TITEL = "ETA"
SEITE_SYMBOL = "mdi:fire"

ANGEMELDET = f"{DOMAIN}_seitenleiste"
"""Unter diesem Schlüssel merkt sich Home Assistant, was zuletzt angemeldet wurde."""


def seitenleiste_gewaehlt(einstellungen) -> str:
    """Wer den Eintrag für diese Heizung sieht, einer der Werte aus SEITENLEISTE_WAHL."""
    gewaehlt = einstellungen.get(CONF_SEITENLEISTE)
    return gewaehlt if gewaehlt in SEITENLEISTE_WAHL else DEFAULT_SEITENLEISTE


def _anlagen(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Die Heizungen, die auf der Seite stehen sollen - deaktivierte nicht."""
    anlagen = []
    for eintrag in hass.config_entries.async_entries(DOMAIN):
        if getattr(eintrag, "disabled_by", None):
            continue
        gewaehlt = seitenleiste_gewaehlt({**eintrag.data, **eintrag.options})
        if gewaehlt != SEITENLEISTE_AUS:
            anlagen.append(
                {"eintrag": eintrag.entry_id, "nur_admin": gewaehlt != SEITENLEISTE_ALLE}
            )
    return anlagen


@callback
def async_seitenleiste_anmelden(hass: HomeAssistant) -> None:
    """Hält den Eintrag auf dem Stand der Einrichtung, siehe seitenleiste_abgleichen.

    Home Assistant meldet jede Änderung an einer Einrichtung: angelegt,
    gespeichert, geladen, deaktiviert, entfernt. Auf das Laden und
    Entladen allein ist kein Verlass: Antwortet die Heizung gerade nicht
    und wird sie dann deaktiviert, ruft Home Assistant die Integration
    nicht mehr auf, und der Eintrag bliebe stehen.
    """

    @callback
    def geaendert(_aenderung, eintrag) -> None:
        if eintrag.domain == DOMAIN:
            seitenleiste_abgleichen(hass)

    async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, geaendert)
    seitenleiste_abgleichen(hass)


@callback
def seitenleiste_abgleichen(hass: HomeAssistant) -> None:
    """Meldet den Eintrag an, passt ihn an oder nimmt ihn weg - je nachdem, was eingestellt ist.

    Es zählt nur, was eingestellt ist, nicht ob die Heizung antwortet: Der
    Eintrag steht auch da, solange sie es nicht tut, und die Seite sagt es
    dann. Beim Neuladen nach dem Speichern bleibt er ebenfalls stehen -
    sonst flöge jeder von der offenen Seite.

    Ohne Oberfläche gibt es keine Seitenleiste. Belegt schon etwas anderes
    die Adresse, bleibt es unberührt.
    """
    if "frontend" not in hass.config.components:
        return
    anlagen = _anlagen(hass)
    bisher = hass.data.get(ANGEMELDET)
    if anlagen == (bisher or []):
        return
    if not anlagen:
        hass.data.pop(ANGEMELDET)
        async_remove_panel(hass, SEITE_PFAD, warn_if_unknown=False)
        return
    if bisher is None and SEITE_PFAD in hass.data.get(DATA_PANELS, {}):
        _LOGGER.warning(
            "Die Adresse /%s ist in Home Assistant schon belegt. Der Eintrag \"%s\" in der "
            "Seitenleiste entfällt deshalb.",
            SEITE_PFAD,
            SEITE_TITEL,
        )
        return
    async_register_built_in_panel(
        hass,
        component_name="custom",
        sidebar_title=SEITE_TITEL,
        sidebar_icon=SEITE_SYMBOL,
        frontend_url_path=SEITE_PFAD,
        config={
            "anlagen": anlagen,
            "_panel_custom": {
                "name": SEITE_ELEMENT,
                "module_url": karte_adresse(),
                "embed_iframe": False,
                "trust_external": False,
                "handle_safe_area": True,
            },
        },
        require_admin=all(anlage["nur_admin"] for anlage in anlagen),
        update=True,
    )
    hass.data[ANGEMELDET] = anlagen
