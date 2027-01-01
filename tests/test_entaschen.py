"""Der Knopf "Entaschen": vormerken, anzeigen und zurücknehmen, wie an der Taste am Display."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from homeassistant.exceptions import HomeAssistantError

from eta_heating_ws import button as button_platform

from .test_logbuch import eintraege
from .test_sensors import setup_integration

TASTE = "/264/10891/0/0/12112"
AUS, EIN = "1802", "1803"


@pytest.fixture
async def knopf(hass, entry):
    hass.session.kessel_zustand = "Heizen"
    await setup_integration(hass, entry)
    knoepfe: list = []
    await button_platform.async_setup_entry(hass, entry, knoepfe.extend)
    knopf = next(k for k in knoepfe if k.translation_key == "kessel_entaschen")
    knopf.hass = hass
    knopf.geschrieben = []
    knopf.async_write_ha_state = lambda: knopf.geschrieben.append(knopf.vorgemerkt)
    hass.session.gesetzte_werte.clear()
    return knopf


async def lesen(knopf) -> None:
    await knopf.coordinator.async_refresh()
    knopf._handle_coordinator_update()


async def test_druecken_merkt_vor_und_nach_dem_entaschen_ist_es_vorbei(hass, knopf):
    assert knopf.extra_state_attributes == {"vorgemerkt": False}
    await knopf.async_press()
    assert hass.session.gesetzte_werte == [(TASTE, EIN)], "der Kessel wird nicht ausgeschaltet"
    assert knopf.extra_state_attributes == {"vorgemerkt": True}
    assert knopf.geschrieben == [True], "die Karte erfährt es sofort"
    await lesen(knopf)
    assert knopf._erwartet is None, "die Anlage hat es bestätigt"
    assert knopf.vorgemerkt is True
    hass.session.geschrieben[TASTE] = AUS
    await lesen(knopf)
    assert knopf.vorgemerkt is False


async def test_zuruecknehmen_stellt_die_taste_auf_aus(hass, knopf):
    await knopf.async_press()
    await lesen(knopf)
    await knopf.async_zuruecknehmen()
    assert hass.session.gesetzte_werte == [(TASTE, EIN), (TASTE, AUS)]
    assert knopf.vorgemerkt is False
    assert eintraege(hass)[-1]["message"].startswith("von Ein auf Aus gestellt")


async def test_ohne_vormerkung_wird_beim_zuruecknehmen_nichts_geschrieben(hass, knopf):
    await knopf.async_zuruecknehmen()
    assert hass.session.gesetzte_werte == []


async def test_noch_einmal_druecken_nimmt_nichts_zurueck(hass, knopf):
    """Eine Automatisierung, die jeden Abend entascht, soll ihre eigene Vormerkung nicht aufheben."""
    await knopf.async_press()
    await knopf.async_press()
    assert hass.session.gesetzte_werte == [(TASTE, EIN), (TASTE, EIN)]


async def test_eine_laufende_entaschung_wird_nicht_unterbrochen(hass, knopf):
    await knopf.async_press()
    hass.session.kessel_zustand = "Entaschen"
    await lesen(knopf)
    with pytest.raises(HomeAssistantError, match="entascht gerade"):
        await knopf.async_zuruecknehmen()
    assert hass.session.gesetzte_werte == [(TASTE, EIN)]


async def test_was_der_aschebox_plan_gedrueckt_hat_nimmt_nur_er_zurueck(hass, knopf):
    await knopf.async_press()
    knopf.coordinator.aschebox = SimpleNamespace(phase="entaschen")
    with pytest.raises(HomeAssistantError, match="Aschebox-Plan"):
        await knopf.async_zuruecknehmen()
    knopf.coordinator.aschebox = SimpleNamespace(phase="geplant")
    await knopf.async_zuruecknehmen()
    assert hass.session.gesetzte_werte[-1] == (TASTE, AUS)


async def test_nimmt_die_anlage_es_nicht_an_ist_nichts_vorgemerkt(hass, knopf, monkeypatch):
    from eta_heating_ws.api import ETAApiError

    async def abgelehnt(uri, roh):
        raise ETAApiError("nein")

    monkeypatch.setattr(knopf.coordinator.client, "async_set_value", abgelehnt)
    with pytest.raises(HomeAssistantError, match="nicht angenommen"):
        await knopf.async_press()
    assert knopf.vorgemerkt is False


async def test_bestaetigt_die_anlage_nie_endet_die_anzeige(hass, knopf, monkeypatch):
    from eta_heating_ws import switch

    await knopf.async_press()
    hass.session.geschrieben[TASTE] = AUS
    await lesen(knopf)
    assert knopf.vorgemerkt is True, "die Anlage bekommt etwas Zeit"
    monkeypatch.setattr(switch, "VERWERFEN_FRUEHESTENS", 0)
    knopf.coordinator.volle_abfrage = True
    for _ in range(5):
        knopf._handle_coordinator_update()
    assert knopf.vorgemerkt is False


async def test_die_aktion_an_einem_anderen_knopf_sagt_warum_es_nicht_geht():
    from eta_heating_ws.button import ETAAscheboxAbbrechenKnopf

    with pytest.raises(HomeAssistantError, match="keine Entaschentaste"):
        await object.__new__(ETAAscheboxAbbrechenKnopf).async_zuruecknehmen()
