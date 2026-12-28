"""Die Kesselsperre am Stückholzkessel und am SH TWIN.

Ein Stückholzkessel lässt sich nicht ausschalten, solange Holz brennt. Am
SH TWIN hat jeder Brenner seine eigene Taste, und der Nutzer wählt, welche
gesperrt werden.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import HomeAssistantError

from eta_heating_ws import switch as switch_platform
from eta_heating_ws.api import ETAApiError
from eta_heating_ws.const import (
    CONF_KESSEL_GESPERRT,
    CONF_KESSEL_SPERRE,
    CONF_KESSEL_SPERRE_BRENNER,
    CONF_TWIN_GESPERRT,
    gesperrte_tasten,
)

from .test_hackgut import einrichten
from .test_logbuch import eintraege
from .test_twin import STUECKHOLZTEIL, twin  # noqa: F401
from .test_twin_aschebox import SCHALTER as PELLETS
from .test_twin_aschebox import abschalten, aufbauen

HOLZ = f"{STUECKHOLZTEIL}/0/0/12080"
EIN, AUS = "950", "949"


async def sperre_von(hass, entry, zustand="Bereit", **einstellungen):
    entry.data[CONF_KESSEL_SPERRE] = True
    entry.data.update(einstellungen)
    hass.session.kessel_zustand = zustand
    coordinator, _ = await einrichten(hass, entry)
    return coordinator, await schalter(hass, entry)


async def schalter(hass, entry):
    alle: list = []
    await switch_platform.async_setup_entry(hass, entry, alle.extend)
    sperre = next(s for s in alle if s.translation_key == "kessel_sperre")
    sperre.hass = hass
    sperre.async_write_ha_state = lambda: None
    hass.session.gesetzte_werte.clear()
    return sperre


async def abfragen(hass, coordinator, zustand=None):
    if zustand:
        hass.session.kessel_zustand = zustand
    await coordinator.async_refresh()
    for _ in range(8):
        await asyncio.sleep(0)


def geschrieben(hass):
    return list(hass.session.gesetzte_werte)


@pytest.mark.parametrize(
    ("gewaehlt", "tasten"),
    [
        (None, ("kessel_schalter", "twin_schalter")),
        ("beide", ("kessel_schalter", "twin_schalter")),
        ("quatsch", ("kessel_schalter", "twin_schalter")),
        ("stueckholz", ("kessel_schalter",)),
        ("pellets", ("twin_schalter",)),
    ],
)
def test_vorgabe_sind_beide_brenner(gewaehlt, tasten):
    einstellungen = {} if gewaehlt is None else {CONF_KESSEL_SPERRE_BRENNER: gewaehlt}
    assert gesperrte_tasten(einstellungen, ["kessel", "twin"]) == tasten
    assert gesperrte_tasten(einstellungen, ["kessel"]) == ("kessel_schalter",), "ohne TWIN gibt es nichts zu wählen"


async def test_beide_werden_aus_und_wieder_eingeschaltet(hass, twin):  # noqa: F811
    _, sperre = await sperre_von(hass, twin)
    assert sperre.is_on is False
    await sperre.async_turn_on()
    assert geschrieben(hass) == [(HOLZ, AUS), (PELLETS, AUS)]
    assert sperre.is_on is True
    assert sperre.extra_state_attributes == {
        "schaltet_kessel_wieder_ein": True,
        "wartet_auf_abbrand": False,
        "gesperrt": ["kessel", "twin"],
    }
    zeilen = [f"{e['name']} {e['message']}" for e in eintraege(hass)]
    assert zeilen[-2:] == [
        "Kessel von Ein auf Aus gestellt – Kessel sperren",
        "Pelletbrenner von Ein auf Aus gestellt – Kessel sperren",
    ]
    await sperre.async_turn_off()
    assert geschrieben(hass)[2:] == [(HOLZ, EIN), (PELLETS, EIN)]
    assert sperre.is_on is False
    assert CONF_KESSEL_GESPERRT not in twin.options and CONF_TWIN_GESPERRT not in twin.options


@pytest.mark.parametrize(("gewaehlt", "taste", "name"), [("stueckholz", HOLZ, "kessel"), ("pellets", PELLETS, "twin")])
async def test_nur_der_gewaehlte_brenner(hass, twin, gewaehlt, taste, name):  # noqa: F811
    _, sperre = await sperre_von(hass, twin, **{CONF_KESSEL_SPERRE_BRENNER: gewaehlt})
    await sperre.async_turn_on()
    assert sperre.extra_state_attributes["gesperrt"] == [name]
    await sperre.async_turn_off()
    assert geschrieben(hass) == [(taste, AUS), (taste, EIN)]


async def test_was_schon_aus_war_bleibt_beim_freigeben_aus(hass, twin):  # noqa: F811
    hass.session.geschrieben[PELLETS] = AUS
    _, sperre = await sperre_von(hass, twin)
    await sperre.async_turn_on()
    await sperre.async_turn_off()
    assert geschrieben(hass) == [(HOLZ, AUS), (HOLZ, EIN)]


async def test_schaltet_jemand_einen_ein_bleibt_der_andere_gesperrt(hass, twin):  # noqa: F811
    coordinator, sperre = await sperre_von(hass, twin)
    await sperre.async_turn_on()
    await abfragen(hass, coordinator)
    hass.session.geschrieben[PELLETS] = EIN
    await abfragen(hass, coordinator)
    assert sperre.is_on is True
    assert sperre.extra_state_attributes["gesperrt"] == ["kessel"]
    await sperre.async_turn_off()
    assert geschrieben(hass)[2:] == [(HOLZ, EIN)]


async def test_scheitert_einer_wird_der_andere_trotzdem_gesperrt(hass, twin):  # noqa: F811
    """Der Fremderzeuger versucht es dann noch einmal."""
    coordinator, sperre = await sperre_von(hass, twin)
    schreiben = coordinator.client.async_set_value

    async def holz_klemmt(uri, wert):
        if uri == HOLZ:
            raise ETAApiError("abgelehnt")
        await schreiben(uri, wert)

    coordinator.client.async_set_value = holz_klemmt
    with pytest.raises(HomeAssistantError):
        await sperre.async_turn_on()
    assert geschrieben(hass) == [(PELLETS, AUS)]
    assert coordinator.kesselsperre.gesperrt and coordinator.kesselsperre.unvollstaendig
    coordinator.client.async_set_value = schreiben
    await sperre.async_turn_on()
    assert geschrieben(hass) == [(PELLETS, AUS), (HOLZ, AUS)]
    assert coordinator.kesselsperre.unvollstaendig is False


@pytest.fixture
def holz_haelt(hass, monkeypatch):
    """Die Anlage stellt die Taste des Stückholzkessels zurück auf "Ein", solange Holz brennt."""
    monkeypatch.setattr(switch_platform, "VERWERFEN_FRUEHESTENS", 0)

    def halten():
        if hass.session.kessel_zustand in ("Heizen", "Glutabbrand"):
            hass.session.geschrieben[HOLZ] = EIN

    return halten


async def test_brennt_holz_wartet_die_sperre_auf_den_abbrand(hass, twin, holz_haelt):  # noqa: F811
    """Sonst zündete der Stückholzkessel danach von selbst wieder."""
    coordinator, sperre = await sperre_von(hass, twin, "Heizen")
    await sperre.async_turn_on()
    for zustand in ("Heizen", "Heizen", "Glutabbrand", "Glutabbrand", "Glutabbrand"):
        holz_haelt()
        await abfragen(hass, coordinator, zustand)
        assert sperre.is_on is True
    assert sperre.extra_state_attributes["wartet_auf_abbrand"] is True
    assert twin.options[CONF_KESSEL_GESPERRT] == "wartet"
    assert geschrieben(hass) == [(HOLZ, AUS), (PELLETS, AUS)], "solange es brennt, kein weiterer Versuch"

    await abfragen(hass, coordinator, "Bereit")
    assert geschrieben(hass)[2:] == [(HOLZ, AUS)]
    await abfragen(hass, coordinator, "Bereit")
    assert sperre.extra_state_attributes == {
        "schaltet_kessel_wieder_ein": True,
        "wartet_auf_abbrand": False,
        "gesperrt": ["kessel", "twin"],
    }
    await sperre.async_turn_off()
    assert geschrieben(hass)[3:] == [(HOLZ, EIN), (PELLETS, EIN)]


async def test_endet_die_sperre_waehrend_holz_brennt_wird_dort_nichts_geschrieben(hass, twin, holz_haelt):  # noqa: F811
    coordinator, sperre = await sperre_von(hass, twin, "Heizen", **{CONF_KESSEL_SPERRE_BRENNER: "stueckholz"})
    await sperre.async_turn_on()
    holz_haelt()
    await abfragen(hass, coordinator)
    await sperre.async_turn_off()
    await abfragen(hass, coordinator, "Bereit")
    assert geschrieben(hass) == [(HOLZ, AUS)]
    assert sperre.is_on is False


async def test_nach_einem_neustart_wartet_sie_weiter(hass, twin, holz_haelt):  # noqa: F811
    twin.options = {CONF_KESSEL_GESPERRT: "wartet"}
    coordinator, sperre = await sperre_von(hass, twin, "Heizen", **{CONF_KESSEL_SPERRE_BRENNER: "stueckholz"})
    await abfragen(hass, coordinator)
    assert sperre.is_on is True and geschrieben(hass) == []
    await abfragen(hass, coordinator, "Bereit")
    assert geschrieben(hass) == [(HOLZ, AUS)]


async def test_ohne_feuer_hebt_einschalten_von_hand_die_sperre_auf(hass, twin):  # noqa: F811
    coordinator, sperre = await sperre_von(hass, twin, **{CONF_KESSEL_SPERRE_BRENNER: "stueckholz"})
    await sperre.async_turn_on()
    await abfragen(hass, coordinator)
    hass.session.geschrieben[HOLZ] = EIN
    await abfragen(hass, coordinator)
    assert sperre.is_on is False
    assert geschrieben(hass) == [(HOLZ, AUS)]


async def test_das_feuer_des_pelletbrenners_ist_kein_holz(hass, twin, monkeypatch):  # noqa: F811
    coordinator, _ = await sperre_von(hass, twin, "Pellet Betrieb")
    teil = coordinator.kesselsperre.teil("kessel_schalter")
    assert teil._holz_brennt() is False
    assert coordinator.kesselsperre.teil("twin_schalter")._holz_brennt() is False


async def test_waehlt_man_den_pelletbrenner_ab_geht_er_wieder_an(hass, twin, sperre_meldungen):  # noqa: F811
    twin.options = {CONF_TWIN_GESPERRT: "ausgeschaltet"}
    hass.session.geschrieben[PELLETS] = AUS
    twin.data[CONF_KESSEL_SPERRE] = True
    twin.data[CONF_KESSEL_SPERRE_BRENNER] = "stueckholz"
    hass.session.kessel_zustand = "Bereit"
    await einrichten(hass, twin)
    assert geschrieben(hass) == [(PELLETS, EIN)]
    assert CONF_TWIN_GESPERRT not in twin.options
    assert "Pelletbrenner ist wieder eingeschaltet" in sperre_meldungen[-1]


async def test_endet_die_sperre_im_plan_schaltet_erst_der_plan_wieder_ein(hass, twin, uhr, aschebox_ohne_hass):  # noqa: F811
    """Sonst ginge der Pelletbrenner an, während jemand die Aschebox herausnimmt."""
    twin.data[CONF_KESSEL_SPERRE] = True
    coordinator, plan = await aufbauen(hass, twin, uhr)
    sperre = await schalter(hass, twin)
    await sperre.async_turn_on()
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    assert geschrieben(hass) == [(HOLZ, AUS), (PELLETS, AUS)]
    assert plan.phase == "glutabbrand"
    await sperre.async_turn_off()
    assert (PELLETS, EIN) not in geschrieben(hass)
    assert (HOLZ, EIN) in geschrieben(hass)
    await plan.abbrechen()
    assert geschrieben(hass)[-1] == (PELLETS, EIN)


async def test_endet_der_plan_unter_der_sperre_bleibt_der_pelletbrenner_aus(hass, twin, uhr, aschebox_ohne_hass):  # noqa: F811
    twin.data[CONF_KESSEL_SPERRE] = True
    coordinator, plan = await aufbauen(hass, twin, uhr)
    sperre = await schalter(hass, twin)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await sperre.async_turn_on()
    await plan.abbrechen()
    assert geschrieben(hass) == [(PELLETS, AUS), (HOLZ, AUS)]
    assert "bis die Kesselsperre endet" in aschebox_ohne_hass.meldungen[-1]
    await sperre.async_turn_off()
    assert geschrieben(hass)[2:] == [(HOLZ, EIN), (PELLETS, EIN)]


@pytest.mark.parametrize("mit_twin", [True, False])
async def test_gefragt_wird_nur_am_twin(monkeypatch, mit_twin):
    from eta_heating_ws import config_flow as modul

    einrichtung = {"components": ["kessel", "puffer", *(["twin"] if mit_twin else [])]}
    monkeypatch.setattr(modul.ETAOptionsFlow, "_current", property(lambda self: einrichtung))
    monkeypatch.setattr(modul.ETAOptionsFlow, "async_show_form", lambda self, **angaben: angaben)
    monkeypatch.setattr(modul, "wetter_vorschlag", lambda hass, current: None)
    eintrag = SimpleNamespace(runtime_data=None)
    monkeypatch.setattr(modul.ETAOptionsFlow, "config_entry", property(lambda self: eintrag))
    flow = modul.ETAOptionsFlow()
    flow.hass = None
    schritt = await flow.async_step_schalten()
    felder = {str(feld): feld for feld in schritt["data_schema"].schema}
    assert (CONF_KESSEL_SPERRE_BRENNER in felder) is mit_twin
    if mit_twin:
        assert felder[CONF_KESSEL_SPERRE_BRENNER].default() == "beide"


async def test_beim_start_wird_ein_brennender_kessel_nicht_noch_einmal_ausgeschaltet(hass, twin):  # noqa: F811
    twin.options = {CONF_KESSEL_GESPERRT: "wartet"}
    coordinator, _ = await sperre_von(hass, twin, "Heizen", **{CONF_KESSEL_SPERRE_BRENNER: "stueckholz"})
    assert await coordinator.kesselsperre.async_bekraeftigen() is False
    assert geschrieben(hass) == []
