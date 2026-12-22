"""Welche Anlage eine Aktion meint, wenn sie keine nennt."""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from eta_heating_ws.aktionen import _eintrag_waehlen

from .test_sensors import setup_integration


async def test_bei_einer_anlage_muss_niemand_waehlen(hass, entry):
    await setup_integration(hass, entry)
    hass.config_entries.geladen = [entry]
    assert _eintrag_waehlen(hass, None) is entry
    assert _eintrag_waehlen(hass, entry.entry_id) is entry


def test_ohne_geladene_anlage_eine_verstaendliche_meldung(hass):
    with pytest.raises(ServiceValidationError):
        _eintrag_waehlen(hass, None)
    with pytest.raises(ServiceValidationError):
        _eintrag_waehlen(hass, "gibtesnicht")
