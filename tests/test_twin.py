"""SH TWIN - ein Stückholzkessel mit angebautem Pelletbrenner.

Beide Brenner führt die Heizung als eigenen Funktionsblock. Der
Stückholzteil ist der Menübaum eines SH30 (Issue 11), der Pelletteil steht
in fixtures/fub_twin.xml mit den Menüpunkten und Kennungen einer
gemeldeten Anlage.
"""

from __future__ import annotations

import pytest

import eta_heating_ws
from eta_heating_ws import button as button_platform
from eta_heating_ws.const import SENSORS
from eta_heating_ws.uebersicht import anlage

from .conftest import FIXTURES, FakeConfigEntry, load_menu, ohne_objekt
from .test_fehlende_werte import STUECKHOLZ, _eintraege, einrichtung
from .test_hackgut import einrichten

PELLETTEIL = (FIXTURES / "fub_twin.xml").read_text(encoding="utf-8")
BLOCK = "/40/10401"
STUECKHOLZTEIL = "/48/10391"
WERTE = {
    "twin_einschub": f"{BLOCK}/0/0/12007",
    "twin_temperatur": f"{BLOCK}/0/11109/0",
    "twin_abgas_temperatur": f"{BLOCK}/0/11110/0",
    "twin_restsauerstoff": f"{BLOCK}/0/0/12164",
    "twin_volllaststunden": f"{BLOCK}/0/0/12153",
}


@pytest.fixture
def twin(hass) -> FakeConfigEntry:
    hass.session.menu = STUECKHOLZ.replace("</menu>", f"{PELLETTEIL}</menu>")
    hass.session.werte |= {
        WERTE["twin_einschub"]: {"value": "450", "str_value": "45", "unit": "%", "scale": "10"},
        WERTE["twin_temperatur"]: {"value": "712", "str_value": "71,2", "unit": "°C", "scale": "10"},
        WERTE["twin_volllaststunden"]: {"value": "7200", "str_value": "2h 0m", "unit": "s"},
    }
    return einrichtung(("kessel", "puffer", "twin"), fub_names={"kessel": "Kessel", "twin": "Twin"})


async def test_der_pelletbrenner_hat_eigene_werte_neben_denen_des_stueckholzteils(hass, twin):
    coordinator, nach_schluessel = await einrichten(hass, twin)

    assert {key: coordinator.discovered_uris[key] for key in WERTE} == WERTE
    assert nach_schluessel["twin_einschub"].native_value == pytest.approx(45)
    assert nach_schluessel["twin_einschub"].native_unit_of_measurement == "%"
    assert nach_schluessel["twin_temperatur"].native_value == pytest.approx(71.2)
    assert nach_schluessel["twin_volllaststunden"].native_value == pytest.approx(7200)
    assert nach_schluessel["twin_einschub"].entity_id == "sensor.eta_heizung_pelletbrenner_einschub"
    for key in ("kessel_temperatur", "kessel_zustand", "restsauerstoff", "abgas_temperatur", "kessel_volllaststunden"):
        assert coordinator.discovered_uris[key].startswith(STUECKHOLZTEIL), key
    assert coordinator.discovered_uris["pellet_gesamtverbrauch"] == f"{BLOCK}/0/0/12016"


async def test_ohne_eigene_taste_am_pelletteil_gibt_es_keinen_aschebox_plan(hass, twin):
    """Der Plan könnte dann nur den Stückholzteil ausschalten, die Aschebox gehört aber zum Pelletteil.

    Die Entitäten eines Plans aus einer älteren Version verschwinden. Der
    Verbrauch seit dem Leeren und der Knopf zum Entaschen bleiben. Mit
    eigener Taste gibt es den Plan, siehe test_twin_aschebox.py.
    """
    hass.session.menu = ohne_objekt(hass.session.menu, f"{BLOCK}/0/0/12080")
    _eintraege(hass, twin, "aschebox_leeren_um", "aschebox_plan", "aschebox_plan_abbrechen", "aschebox_verbrauch")

    coordinator, nach_schluessel = await einrichten(hass, twin)

    assert coordinator.aschebox is None
    assert set(hass.entity_registry.eintraege) == {"sensor.eta_aschebox_verbrauch"}
    assert {"aschebox_verbrauch", "aschebox_schwelle", "aschebox_status"} <= set(nach_schluessel)
    knoepfe: list = []
    await button_platform.async_setup_entry(hass, twin, knoepfe.extend)
    assert [knopf.translation_key for knopf in knoepfe] == ["kessel_entaschen", "kessel_entaschen_stueckholz"]


async def test_entaschen_drueckt_die_taste_des_pelletteils(hass, twin):
    """Sie entascht ihn ganz und reinigt auch den Wärmetauscher des Stückholzkessels, dessen eigene Taste nur diesen."""
    coordinator, _ = await einrichten(hass, twin)
    knoepfe: list = []
    await button_platform.async_setup_entry(hass, twin, knoepfe.extend)

    knoepfe[0].async_write_ha_state = lambda: None
    await knoepfe[0].async_press()

    assert hass.session.gesetzte_werte == [(f"{BLOCK}/0/0/12112", coordinator.entaschen_def["ein_roh"])]


async def test_jeder_brenner_hat_seine_eigene_entaschentaste(hass, twin):
    coordinator, _ = await einrichten(hass, twin)
    knoepfe: list = []
    await button_platform.async_setup_entry(hass, twin, knoepfe.extend)
    pellets, stueckholz = knoepfe[:2]
    stueckholz.async_write_ha_state = lambda: None

    await stueckholz.async_press()

    assert hass.session.gesetzte_werte == [(f"{STUECKHOLZTEIL}/0/0/12112", "1803")]
    assert (stueckholz.vorgemerkt, pellets.vorgemerkt) == (True, False)
    assert stueckholz.entity_id == "button.eta_heizung_kessel_entaschen_stueckholz"
    await stueckholz.async_zuruecknehmen()
    assert hass.session.gesetzte_werte[1:] == [(f"{STUECKHOLZTEIL}/0/0/12112", "1802")]
    assert {key: eta_heating_ws.entitaet_vorgesehen("kessel_entaschen_stueckholz", key, True) for key in (("kessel",), ("kessel", "twin"))} == {
        ("kessel",): False,
        ("kessel", "twin"): True,
    }


async def test_ohne_eigene_taste_bleibt_es_bei_der_des_stueckholzkessels(hass, twin):
    hass.session.menu = ohne_objekt(hass.session.menu, f"{BLOCK}/0/0/12112")
    coordinator, _ = await einrichten(hass, twin)
    assert coordinator.entaschen_def["uri"] == f"{STUECKHOLZTEIL}/0/0/12112"
    assert coordinator.stueckholz_entaschen_def is None, "sonst gäbe es zwei Knöpfe für dieselbe Taste"


async def test_ein_aussetzer_beim_start_nimmt_am_twin_nichts_aus_dem_register(hass, twin):
    for block in (STUECKHOLZTEIL, BLOCK):
        hass.session.menu = ohne_objekt(hass.session.menu, f"{block}/0/0/12112")
    _eintraege(hass, twin, "aschebox_leeren_um", "aschebox_plan", "aschebox_plan_abbrechen")

    coordinator, _ = await einrichten(hass, twin)

    assert coordinator.aschebox is None
    assert len(hass.entity_registry.eintraege) == 3


async def test_am_pelletkessel_bleibt_der_aschebox_plan(hass, entry):
    coordinator, nach_schluessel = await einrichten(hass, entry)
    assert coordinator.aschebox is not None
    assert not [key for key in nach_schluessel if key.startswith("twin_")]


def kessel(hass, eintrag) -> dict:
    return next(teil for teil in anlage(hass, eintrag)["teile"] if teil["id"] == "kessel")


async def test_die_karte_erfaehrt_vom_pelletbrenner_am_kessel(hass, twin):
    await einrichten(hass, twin)
    assert kessel(hass, twin)["pelletbrenner"] is True
    assert "twin" not in [teil["id"] for teil in anlage(hass, twin)["teile"]], "kein eigenes Teil"


async def test_ohne_gewaehlten_twin_zeichnet_die_karte_nur_einen_brenner(hass, twin):
    twin.data = {**twin.data, "components": ["kessel", "puffer"]}
    await einrichten(hass, twin)
    assert "pelletbrenner" not in kessel(hass, twin)


async def test_ein_gewaehlter_twin_ohne_block_ist_kein_zweiter_brenner(hass, twin):
    """Die Pelletwerte kommen dann aus dem Kessel, und dessen Aschebox-Plan bleibt."""
    hass.session.menu = load_menu()
    coordinator, nach_schluessel = await einrichten(hass, twin)
    assert "pelletbrenner" not in kessel(hass, twin)
    assert not [key for key in nach_schluessel if key.startswith("twin_")], "auch keine Platzhalter"
    assert coordinator.aschebox is not None


def test_vom_pelletbrenner_gibt_es_nur_messwerte_und_die_ein_aus_taste():
    """Dazu seine Ein/Aus-Taste. Einstellen lässt sich an ihm nichts."""
    assert {key for key, info in SENSORS.items() if info["component"] == "twin"} == {*WERTE, "twin_zustand"}
    for tabelle, erlaubt in (("SWITCHES", ["twin_schalter"]), ("SELECTS", []), ("ZAHLEN", [])):
        definitionen = getattr(eta_heating_ws.const, tabelle)
        assert [key for key, angaben in definitionen.items() if angaben.get("component") == "twin"] == erlaubt, tabelle
