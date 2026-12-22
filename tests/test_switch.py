"""Tests für die Schalter von Kessel und Heizkreisen.

Ein Schalter schreibt in eine Heizungssteuerung. Deshalb liegt der
Schwerpunkt hier nicht darauf, dass er entsteht, sondern darauf, dass er
in allen unklaren Fällen **nicht** entsteht - und dass nie ein geratener
Rohwert geschrieben wird.
"""

from __future__ import annotations

import pytest

from eta_heating_ws import switch as switch_platform

from .test_sensors import setup_integration


def entity_name_switch(entity) -> str:
    """Der volle Name bis 0.32, eindeutig je Anlage - siehe conftest.entity_name."""
    import json

    from .conftest import FIXTURES

    namen = json.loads((FIXTURES / "namen_bis_0_32.json").read_text(encoding="utf-8"))
    return namen["switch"][entity.translation_key]


async def schalter_von(hass, entry):
    """Richtet die Integration ein und gibt die Schalter nach Namen zurück.

    async_write_ha_state wird stillgelegt: Es schreibt in die
    Zustandsmaschine von Home Assistant, die es hier ohne laufende
    Instanz nicht gibt. Für die Tests zählt, welchen Zustand die Entität
    meldet, nicht wie sie ihn veröffentlicht.
    """
    coordinator, _ = await setup_integration(hass, entry)
    gesammelt: list = []
    await switch_platform.async_setup_entry(hass, entry, gesammelt.extend)
    for eintrag in gesammelt:
        eintrag.async_write_ha_state = lambda: None
    return coordinator, {entity_name_switch(s): s for s in gesammelt}


async def test_schalter_uebernimmt_die_rohwerte_der_anlage(hass, entry):
    """Die Rohwerte stammen aus varinfo, nicht aus einer Annahme."""
    coordinator, _ = await schalter_von(hass, entry)
    if not coordinator.switch_defs:
        pytest.skip("im Fixture ist kein Schalter enthalten")

    for definition in coordinator.switch_defs.values():
        assert definition["ein_roh"] == "950"
        assert definition["aus_roh"] == "949"
        assert definition["ein_text"] == "Heizbetrieb"


async def test_kein_schalter_wenn_die_anlage_nicht_schreiben_laesst(hass, entry):
    hass.session.schreibbar = False
    coordinator, schalter = await schalter_von(hass, entry)
    assert coordinator.switch_defs == {}
    assert set(schalter) == {"Animationen"}, "nur der Anzeige-Schalter"


async def test_kein_schalter_ohne_varinfo(hass, entry):
    """Ältere Anlagen kennen varinfo nicht - dann lieber gar kein Schalter."""
    hass.session.varinfo_unterstuetzt = False
    coordinator, schalter = await schalter_von(hass, entry)
    assert coordinator.switch_defs == {}
    assert set(schalter) == {"Animationen"}, "nur der Anzeige-Schalter"


async def test_kein_schalter_bei_mehr_als_zwei_zustaenden(hass, entry, monkeypatch):
    async def drei_zustaende(uri):
        return {
            "writable": True,
            "raw_values": {"Aus": "1", "Heizen": "2", "Absenken": "3"},
            "valid_values": ["Aus", "Heizen", "Absenken"],
            "type": "TEXT",
        }

    from eta_heating_ws.api import ETAApiClient

    monkeypatch.setattr(ETAApiClient, "async_get_varinfo", lambda self, uri: drei_zustaende(uri))
    coordinator, _ = await schalter_von(hass, entry)
    assert coordinator.switch_defs == {}


async def test_kein_schalter_wenn_unklar_ist_was_aus_bedeutet(hass, entry, monkeypatch):
    async def unklar(uri):
        return {
            "writable": True,
            "raw_values": {"Modus A": "1", "Modus B": "2"},
            "valid_values": ["Modus A", "Modus B"],
            "type": "TEXT",
        }

    from eta_heating_ws.api import ETAApiClient

    monkeypatch.setattr(ETAApiClient, "async_get_varinfo", lambda self, uri: unklar(uri))
    coordinator, _ = await schalter_von(hass, entry)
    assert coordinator.switch_defs == {}


async def test_schalter_erzeugt_keinen_doppelten_sensor(hass, entry):
    coordinator, _ = await setup_integration(hass, entry)
    from eta_heating_ws import sensor as sensor_platform

    sensoren: list = []
    await sensor_platform.async_setup_entry(hass, entry, sensoren.extend)
    schluessel = {s._key for s in sensoren}
    assert not (schluessel & set(coordinator.switch_defs))


async def test_einschalten_schreibt_den_rohwert_der_anlage(hass, entry):
    coordinator, schalter = await schalter_von(hass, entry)
    if not schalter:
        pytest.skip("im Fixture ist kein Schalter enthalten")

    einer = next(iter(schalter.values()))
    await einer.async_turn_on()

    assert hass.session.gesetzte_werte
    uri, wert = hass.session.gesetzte_werte[-1]
    assert wert == "950"
    assert uri == einer._uri


async def test_ausschalten_schreibt_den_aus_rohwert(hass, entry):
    _, schalter = await schalter_von(hass, entry)
    if not schalter:
        pytest.skip("im Fixture ist kein Schalter enthalten")

    einer = next(iter(schalter.values()))
    await einer.async_turn_off()
    assert hass.session.gesetzte_werte[-1][1] == "949"


async def test_abgelehnter_schaltbefehl_meldet_sich(hass, entry):
    from homeassistant.exceptions import HomeAssistantError

    _, schalter = await schalter_von(hass, entry)
    if not schalter:
        pytest.skip("im Fixture ist kein Schalter enthalten")

    hass.session.schreiben_erlaubt = False
    einer = next(iter(schalter.values()))
    with pytest.raises(HomeAssistantError):
        await einer.async_turn_on()


async def test_schalter_liest_seinen_zustand_von_der_anlage(hass, entry):
    coordinator, schalter = await schalter_von(hass, entry)
    if not schalter:
        pytest.skip("im Fixture ist kein Schalter enthalten")

    einer = next(iter(schalter.values()))
    assert einer.is_on is True


async def test_switch_plattform_ist_eingetragen():
    from eta_heating_ws.const import PLATFORMS

    assert "switch" in [str(p) for p in PLATFORMS]


async def test_schalter_meldet_sofort_zurueck(hass, entry):
    """Ohne Vorwegnahme springt der Schalter im Dashboard zurück.

    Home Assistant fragt die Anlage nach einem Schaltbefehl erst
    verzögert erneut ab. Solange muss der Schalter den erwarteten Zustand
    zeigen, sonst wirkt die Bedienung kaputt.
    """
    _, schalter = await schalter_von(hass, entry)
    if not schalter:
        pytest.skip("im Fixture ist kein Schalter enthalten")

    einer = next(iter(schalter.values()))
    assert einer.is_on is True

    await einer.async_turn_off()
    assert einer.is_on is False, "Schalter zeigt nicht sofort den neuen Zustand"


async def test_traege_anlage_laesst_den_schalter_nicht_zurueckspringen(hass, entry):
    """Der Fehler aus dem Betrieb: Schalter musste zweimal gedrückt werden.

    Die Anlage übernimmt einen Schaltbefehl nicht sofort in ihre Antworten.
    Wurde die Vorwegnahme schon bei der ersten Abfrage verworfen, sprang der
    Schalter auf den alten Zustand zurück - obwohl der Befehl angekommen war
    und die Heizung tatsächlich abgeschaltet hatte.
    """
    _, schalter = await schalter_von(hass, entry)
    einer = next(iter(schalter.values()))

    hass.session.traege = True
    await einer.async_turn_off()
    assert einer.is_on is False

    einer._handle_coordinator_update()
    assert einer.is_on is False, "Schalter springt zurück, obwohl geschaltet wurde"


async def test_bestaetigung_der_anlage_beendet_die_vorwegnahme(hass, entry):
    """Sobald die Anlage nachzieht, zählt wieder sie."""
    _, schalter = await schalter_von(hass, entry)
    einer = next(iter(schalter.values()))

    await einer.async_turn_off()
    einer._handle_coordinator_update()

    assert einer._erwartet is None, "Vorwegnahme haftet, obwohl bestätigt"
    assert einer.is_on is False


async def test_dauerhafter_widerspruch_entscheidet_zugunsten_der_anlage(hass, entry, monkeypatch):
    """Ein Befehl, den die Anlage nie ausführt, darf nicht ewig gezeigt werden.

    Sonst zeigte der Schalter dauerhaft einen Zustand, den die Heizung nie
    eingenommen hat.
    """
    from eta_heating_ws import switch as modul
    from eta_heating_ws.switch import VERWERFEN_NACH

    monkeypatch.setattr(modul, "VERWERFEN_FRUEHESTENS", 0)
    _, schalter = await schalter_von(hass, entry)
    einer = next(iter(schalter.values()))

    hass.session.traege = True
    await einer.async_turn_off()

    for _ in range(VERWERFEN_NACH):
        assert einer.is_on is False
        einer._handle_coordinator_update()

    assert einer.is_on is True, "Anlagenzustand setzt sich nicht wieder durch"


async def test_nur_der_kessel_bekommt_einen_schalter(hass, entry):
    """Am Heizkreis gibt es stattdessen die Betriebsart-Auswahl.

    Die Ein/Aus-Taste des Heizkreises wird trotzdem gesucht und geprüft -
    die Auswahl schaltet damit auf "Aus". Sie ergibt nur keine eigene
    Entität, sonst gäbe es zwei Bedienwege für dieselbe Sache.
    """
    coordinator, schalter = await schalter_von(hass, entry)

    assert "kessel_schalter" in coordinator.switch_defs
    assert "heizkreis_schalter" in coordinator.switch_defs

    assert set(schalter) == {"Kessel", "Animationen"}


async def test_die_auswahl_kann_weiterhin_auf_aus_schalten(hass, entry):
    """Ohne die Ein/Aus-Taste wäre "Aus" nicht erreichbar."""
    from eta_heating_ws import select as select_platform

    coordinator, _ = await schalter_von(hass, entry)
    auswahlen: list = []
    await select_platform.async_setup_entry(hass, entry, auswahlen.extend)
    betriebsart = auswahlen[0]
    betriebsart.async_write_ha_state = lambda: None

    taste = coordinator.switch_defs["heizkreis_schalter"]
    hass.session.gesetzte_werte.clear()
    await betriebsart.async_select_option("aus")

    assert hass.session.gesetzte_werte == [(taste["uri"], taste["aus_roh"])]


async def test_ohne_freigabe_entsteht_kein_schalter(hass, entry):
    """Schalter sind standardmäßig aus - Schreibzugriff will gewollt sein."""
    entry.data["enable_switches"] = False
    coordinator, schalter = await schalter_von(hass, entry)
    assert coordinator.switch_defs == {}
    assert set(schalter) == {"Animationen"}, "nur der Anzeige-Schalter"


async def test_standard_ist_ohne_schalter(hass, entry):
    """Ein Eintrag ohne die Option bekommt keine Schalter untergeschoben."""
    entry.data.pop("enable_switches")
    coordinator, schalter = await schalter_von(hass, entry)
    assert coordinator.switch_defs == {}
    assert set(schalter) == {"Animationen"}, "nur der Anzeige-Schalter"


async def test_ohne_freigabe_wird_gar_nicht_erst_nachgefragt(hass, entry):
    """Ist der Schreibzugriff aus, spart das auch die varinfo-Abfragen."""
    entry.data["enable_switches"] = False
    coordinator, _ = await schalter_von(hass, entry)
    assert not any(k.endswith("_schalter") for k in coordinator.sensor_defs)


async def test_animationen_schalten_nur_die_anzeige(hass, entry):
    """Der Schalter gehört zu Home Assistant und schreibt nichts in die Anlage."""
    entry.data["enable_switches"] = False
    coordinator, schalter = await schalter_von(hass, entry)
    animationen = schalter["Animationen"]
    assert animationen.is_on is True
    assert animationen.entity_category == "config"
    assert animationen.unique_id == f"eta_switch_{entry.entry_id}_animationen"
    assert animationen.device_info == coordinator.device_info

    hass.session.gesetzte_werte.clear()
    await animationen.async_turn_off()
    assert animationen.is_on is False
    assert animationen.icon == "mdi:image-outline"
    await animationen.async_turn_on()
    assert animationen.is_on is True
    assert hass.session.gesetzte_werte == []


@pytest.mark.parametrize("gespeichert, erwartet", [("off", False), ("on", True), (None, True)])
async def test_animationen_behalten_ihre_einstellung(hass, entry, gespeichert, erwartet):
    from types import SimpleNamespace

    _, schalter = await schalter_von(hass, entry)
    animationen = schalter["Animationen"]

    async def letzter_zustand():
        return None if gespeichert is None else SimpleNamespace(state=gespeichert)

    animationen.async_get_last_state = letzter_zustand
    await animationen.async_added_to_hass()
    assert animationen.is_on is erwartet



async def test_vorwegnahme_haelt_mindestens_ihre_frist(hass, entry):
    """Bei einem Abfrageintervall von wenigen Sekunden wären drei Abfragen sonst zu schnell vorbei."""
    from eta_heating_ws.switch import VERWERFEN_NACH

    _, schalter = await schalter_von(hass, entry)
    einer = next(iter(schalter.values()))

    hass.session.traege = True
    await einer.async_turn_off()
    for _ in range(VERWERFEN_NACH + 3):
        einer._handle_coordinator_update()

    assert einer.is_on is False, "Schalter springt zurück, bevor die Anlage Zeit hatte"


async def test_schnelle_gruppe_zaehlt_nicht_als_widerspruch(hass, entry, monkeypatch):
    """Sie meldet sich öfter, als die Anlage für einen Schaltbefehl braucht."""
    from eta_heating_ws import switch as modul
    from eta_heating_ws.switch import VERWERFEN_NACH

    monkeypatch.setattr(modul, "VERWERFEN_FRUEHESTENS", 0)
    coordinator, schalter = await schalter_von(hass, entry)
    einer = next(iter(schalter.values()))

    hass.session.traege = True
    await einer.async_turn_off()
    coordinator.volle_abfrage = False
    for _ in range(VERWERFEN_NACH + 3):
        einer._handle_coordinator_update()

    assert einer.is_on is False
