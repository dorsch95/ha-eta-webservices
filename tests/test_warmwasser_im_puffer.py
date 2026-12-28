"""Warmwasser im älteren Funktionsblock "Puffer", das nur sein Fühler zeigt.

Eine gemeldete Anlage ohne eigenen Warmwasserspeicher führt es unter
"Eingänge > Warmwasserspeicher", ohne den Anzeigewert, den andere Anlagen
beim Warmwasser nennen. Der Block hier stammt von einem Testaufbau
(fixtures/fub_puffer_2_fuehler.xml), dieser Anzeigewert ist entfernt.
"""

from __future__ import annotations

import pytest

from .test_puffer_zusatzfuehler import BLOCK, ZWEI_FUEHLER, als_einziger_puffer
from .test_sensors import setup_integration

FUEHLER, ZUSTAND, SOLL = f"{BLOCK}/0/11129/0", f"{BLOCK}/0/0/12129", f"{BLOCK}/0/0/12132"
ANZEIGE = f'<object name="Warmwasserspeicher" uri="{BLOCK}/0/0/12271"/>'


def nur_der_fuehler() -> str:
    assert ZWEI_FUEHLER.count(ANZEIGE) == 1
    return ZWEI_FUEHLER.replace(ANZEIGE, "")


def melden(hass, roh="523", text="52,3", einheit="°C") -> None:
    hass.session.werte[FUEHLER] = {"value": roh, "str_value": text, "unit": einheit, "scale": "10"}
    hass.session.texte[ZUSTAND] = "Geladen"


async def test_der_fuehler_unter_eingaenge_wird_gefunden(hass, entry):
    als_einziger_puffer(hass, entry, nur_der_fuehler())
    melden(hass)
    coordinator, by_name = await setup_integration(hass, entry)
    assert coordinator.discovered_uris["puffer_warmwasser"] == FUEHLER
    assert by_name["Puffer Warmwasser"].native_value == 52.3
    assert by_name["Puffer Warmwasser Zustand"].native_value == "Geladen"


async def test_auch_in_einer_anderen_sprache(hass, entry):
    """Dann zählt die Kennung."""
    block = nur_der_fuehler().replace("Eingänge", "Inputs").replace("Warmwasserspeicher", "Hot water tank").replace("Warmwasser-Zustand detailliert", "State")
    als_einziger_puffer(hass, entry, block)
    melden(hass)
    coordinator, _ = await setup_integration(hass, entry)
    assert coordinator.discovered_uris["puffer_warmwasser"] == FUEHLER
    assert coordinator.discovered_uris["puffer_warmwasser_zustand"] == ZUSTAND


@pytest.mark.parametrize(("roh", "text"), [("0", "---"), ("0", "xxx"), ("600", "---")])
async def test_ohne_fuehler_gibt_es_kein_warmwasser(hass, entry, roh, text):
    """Ein Puffer führt den Eingang auch dann, wenn nichts angeschlossen ist."""
    als_einziger_puffer(hass, entry, nur_der_fuehler())
    melden(hass, roh, text, "")
    coordinator, by_name = await setup_integration(hass, entry)
    assert not {"puffer_warmwasser", "puffer_warmwasser_zustand"} & coordinator.discovered_uris.keys()
    assert "Puffer Warmwasser" not in by_name


async def test_ohne_eingerichteten_warmwasserbereich_auch_nicht(hass, entry):
    """Die Solltemperatur meldet dann keine Einheit."""
    als_einziger_puffer(hass, entry, nur_der_fuehler())
    melden(hass)
    hass.session.ohne_einheit.add(SOLL)
    coordinator, _ = await setup_integration(hass, entry)
    assert "puffer_warmwasser" not in coordinator.discovered_uris


async def test_der_anzeigewert_geht_vor(hass, entry):
    """Wo eine Anlage beides führt, bleibt alles, wie es war."""
    als_einziger_puffer(hass, entry, ZWEI_FUEHLER)
    melden(hass)
    coordinator, _ = await setup_integration(hass, entry)
    assert coordinator.discovered_uris["puffer_warmwasser"] == f"{BLOCK}/0/0/12271"
