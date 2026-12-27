"""Hackgutkessel - Menüpunkte und Kennungen wie an einer gemeldeten Anlage.

Der Funktionsblock steht verkürzt in fixtures/fub_hackgut.xml. Ein
Hackgutkessel führt keinen Gesamtverbrauch, zählt aber die Kilogramm seit
der letzten Entaschung. Verbrauch, Heizsaison und Prognose rechnen damit.
"Aschebox leeren nach" steht dort oft auf 0 kg, also auf Aus. Seine Austragung steht im Block des Kessels, ein Lager gibt
es im Menü nicht.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

import eta_heating_ws
from eta_heating_ws import _statistik_ids, abhaengige, platzhalter
from eta_heating_ws import number as number_platform
from eta_heating_ws import sensor as sensor_platform
from eta_heating_ws.api import ETAApiError, ETAValue
from eta_heating_ws.bloecke import bloecke_im_menue, vorschlagen
from eta_heating_ws.entitaets_ids import feste_ids
from eta_heating_ws.geraete import teil_der_entitaet
from eta_heating_ws.uebersicht import anlage, eigene_werte, saison

from .conftest import FIXTURES, FakeConfigEntry, load_menu

HACKGUT = (FIXTURES / "fub_hackgut.xml").read_text(encoding="utf-8")
BLOCK = "/40/10561"
ENTASCHUNG = f"{BLOCK}/0/0/12012"
ASCHE = f"{BLOCK}/0/0/12013"
SCHWELLE = f"{BLOCK}/0/0/12120"


def menu_hackgut(block: str = HACKGUT) -> str:
    """Der Menübaum der Tests mit dem Hackgutkessel statt des Pelletkessels, ohne Lager."""
    menu = load_menu()
    for name in ("Kessel", "Lager"):
        menu = re.sub(rf'<fub uri="[^"]*" name="{name}\s*">.*?</fub>', "", menu, flags=re.DOTALL)
    return menu.replace("</menu>", f"{block}</menu>")


@pytest.fixture
def hackgut(hass, monkeypatch):
    """Eine Hackgutanlage mit Recorder: 38 kg seit der Entaschung, 420 seit dem Leeren, geleert wird nach 1000."""
    monkeypatch.setattr(eta_heating_ws, "async_at_started", lambda _hass, ziel: lambda: None)
    hass.config.components = {"recorder"}
    hass.session.menu = menu_hackgut()
    hass.session.asche_roh = "42000"
    hass.session.werte[ENTASCHUNG] = {"value": "38", "str_value": "38", "unit": "kg"}
    hass.session.texte |= {f"{BLOCK}/0/2203/2001": "Halt", f"{BLOCK}/0/2201/2001": "Aus"}
    return FakeConfigEntry(
        data={
            "host": "192.0.2.10", "port": 8080, "components": ["kessel", "puffer", "hk1"],
            "fehlende_ausblenden": True, "verbrauch_zeitraeume": True, "prognose": True,
        },
    )


async def einrichten(hass, eintrag):
    assert await eta_heating_ws.async_setup_entry(hass, eintrag)
    coordinator = eintrag.runtime_data
    await coordinator.zeitprogramme_bereit()
    entitaeten: list = []
    await sensor_platform.async_setup_entry(hass, eintrag, entitaeten.extend)
    return coordinator, {e.unique_id.removeprefix(f"eta_static_{eintrag.entry_id}_"): e for e in entitaeten}


def test_die_nummer_verraet_den_hackgutkessel_auch_unter_eigenem_namen():
    import xmltodict

    gelesen = bloecke_im_menue(xmltodict.parse(menu_hackgut(HACKGUT.replace('name="Kessel">\n  <object uri="/40/10561/0/0/10990"', 'name="Hacki">\n  <object uri="/40/10561/0/0/10990"'))))
    hacki = next(block for block in gelesen if block.name == "Hacki")
    assert vorschlagen(gelesen)[hacki.uri] == "kessel"


async def test_verbrauch_heizsaison_und_prognose_gibt_es_auch_ohne_gesamtverbrauch(hass, hackgut):
    coordinator, nach_schluessel = await einrichten(hass, hackgut)

    assert coordinator.hackgut
    assert coordinator.verbrauchszaehler == "entaschung_verbrauch"
    assert coordinator.saison is not None and coordinator.prognose is not None
    namen = {key: nach_schluessel[key].translation_key for key in nach_schluessel if key.startswith("pellet_")}
    assert namen == {
        "pellet_verbrauch_heute": "hackgut_verbrauch_heute",
        "pellet_verbrauch_woche": "hackgut_verbrauch_woche",
        "pellet_verbrauch_jahr": "hackgut_verbrauch_jahr",
        "pellet_verbrauch_saison": "hackgut_verbrauch_saison",
        "pellet_verbrauch_vorsaison": "hackgut_verbrauch_vorsaison",
        "pellet_saison_vergleich": "pellet_saison_vergleich",
        "pellet_prognose_morgen": "hackgut_prognose_morgen",
        "pellet_prognose_treffsicherheit": "hackgut_prognose_treffsicherheit",
        "pellet_prognose_status": "hackgut_prognose_status",
    }, "keine Kosten, kein Energiewert, kein Gesamtverbrauch"
    assert "aschebox_voll_am" in nach_schluessel
    assert not [key for key in nach_schluessel if key.startswith("lager_")]
    assert nach_schluessel["pellet_verbrauch_heute"].entity_id == "sensor.eta_heizung_hackgutverbrauch_heute"


async def test_auch_mit_pelletpreis_gibt_es_keine_kosten(hass, hackgut):
    hackgut.options = {"pellet_preis": 350}
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    assert not [key for key in nach_schluessel if "kosten" in key]
    coordinator.saison.data = SimpleNamespace(**{
        name: None for name in (
            "saison", "vorsaison", "verbrauch", "verbrauch_vorsaison", "vorsaison_vollstaendig", "vergleich_ab",
            "verbrauch_vergleich", "verbrauch_vorjahr_bis_heute", "vergleich", "daten_ab",
        )
    }, monate=[])
    fuer_karte = saison(coordinator)
    assert (fuer_karte["preis"], fuer_karte["brennstoff"]) == (None, "hackgut")


async def test_nennt_die_anlage_eine_andere_einheit_gibt_es_keinen_verbrauch(hass, hackgut):
    """Sonst stünden Kubikmeter oder Tonnen als Kilogramm da."""
    hass.session.werte |= {uri: {"value": "42", "str_value": "42", "unit": "m³"} for uri in (ENTASCHUNG, ASCHE)}
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    assert coordinator.verbrauchszaehler is None
    assert coordinator.saison is None and coordinator.prognose is None
    assert "pellet_verbrauch_heute" not in nach_schluessel


async def test_ohne_entaschungszaehler_zaehlt_der_der_aschebox(hass, hackgut):
    hass.session.menu = menu_hackgut(HACKGUT.replace('<object uri="/40/10561/0/0/12012" name="Verbrauch seit Entaschung" />', ""))
    coordinator, _ = await einrichten(hass, hackgut)
    assert coordinator.verbrauchszaehler == "aschebox_verbrauch"


async def test_steht_die_aschebox_auf_null_gilt_sie_als_abgeschaltet(hass, hackgut):
    """An Hackgutkesseln üblich: kein Datum, kein Füllstand, keine Warnung - der Verbrauch bleibt."""
    from eta_heating_ws.binary_sensor import ETAAscheboxBinarySensor

    hass.session.werte[SCHWELLE] = {"value": "0", "str_value": "0", "unit": "kg"}
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    assert coordinator.aschebox_abgeschaltet
    assert "aschebox_voll_am" not in nach_schluessel
    assert nach_schluessel["aschebox_status"].native_value == "420 kg"
    assert ETAAscheboxBinarySensor(coordinator).is_on is False
    assert {"pellet_verbrauch_heute", "pellet_verbrauch_saison", "pellet_prognose_morgen"} <= set(nach_schluessel)


async def test_ein_vorhandenes_datum_bleibt_wenn_die_aschebox_abgeschaltet_wird(hass, hackgut):
    """Ohne Wert, aber nicht als verwaister Eintrag."""
    hass.entity_registry.anlegen("sensor.voll", f"eta_static_{hackgut.entry_id}_aschebox_voll_am", hackgut.entry_id)
    hass.session.werte[SCHWELLE] = {"value": "0", "str_value": "0", "unit": "kg"}
    _, nach_schluessel = await einrichten(hass, hackgut)
    assert nach_schluessel["aschebox_voll_am"].native_value is None


async def test_mit_eingestellter_menge_ist_die_aschebox_wie_am_pelletkessel(hass, hackgut):
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    assert not coordinator.aschebox_abgeschaltet
    assert "aschebox_voll_am" in nach_schluessel
    assert nach_schluessel["aschebox_status"].native_value == "420/1000kg"


async def test_ein_pelletkessel_rechnet_weiter_mit_dem_gesamtverbrauch(hass, entry):
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    coordinator = entry.runtime_data
    assert not coordinator.hackgut
    assert coordinator.verbrauchszaehler == "pellet_gesamtverbrauch"
    assert coordinator.verbrauch_schluessel("pellet_verbrauch_heute") == "pellet_verbrauch_heute"
    assert coordinator.brennstoff_kwh_per_kg == coordinator.pellet_kwh_per_kg
    assert not {"hackgut_austragung", "hackgut_stoker"} & set(coordinator.sensor_defs)
    assert "hackgutlager" not in [teil["id"] for teil in anlage(hass, entry)["teile"]]


async def test_die_statistik_kommt_vom_zaehler_der_entaschung(hass, hackgut):
    await einrichten(hass, hackgut)
    hass.entity_registry.anlegen(
        "sensor.asche", f"eta_static_{hackgut.entry_id}_entaschung_verbrauch", hackgut.entry_id
    )
    assert _statistik_ids(hass, hackgut, "entaschung_verbrauch") == ("sensor.asche", None)


class Uhr:
    def __init__(self, monkeypatch, jetzt: datetime) -> None:
        self.jetzt = jetzt
        monkeypatch.setattr(sensor_platform.dt_util, "now", lambda *_: self.jetzt)


@pytest.fixture
async def heute(hass, hackgut, monkeypatch):
    """Der Sensor für den Verbrauch heute und eine Funktion, die den Zähler stellt."""
    uhr = Uhr(monkeypatch, datetime(2026, 12, 28, 6, tzinfo=dt_util.get_default_time_zone()))
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    sensor = nach_schluessel["pellet_verbrauch_heute"]

    def zaehler(kg: float | None) -> float | None:
        coordinator.data["entaschung_verbrauch"] = None if kg is None else ETAValue(kg, str(kg), "kg", False)
        sensor._pruefen()
        return sensor.native_value

    return sensor, zaehler, uhr


async def test_nach_der_entaschung_zaehlt_der_verbrauch_weiter(heute):
    """Der Zähler beginnt mit jeder Entaschung bei null, der Verbrauch von heute nicht."""
    sensor, zaehler, uhr = heute
    assert zaehler(960) == 0
    assert zaehler(995) == 35
    assert zaehler(2) == 37, "35 kg vor der Entaschung und 2 danach"
    assert zaehler(20) == 55
    assert zaehler(None) is None
    assert zaehler(21) == 56, "ein Aussetzer ändert nichts"
    assert zaehler(20.5) == 55.5, "ein kleiner Rücksprung ist keine Entaschung"
    assert zaehler(1) == 56.5, "auch eine zweite Entaschung am selben Tag"
    uhr.jetzt += timedelta(days=1)
    assert zaehler(5) == 0, "der neue Tag beginnt bei null"
    assert zaehler(9) == 4


@pytest.mark.parametrize(("vorher", "erwartet"), [("entaschung_verbrauch", 43), ("aschebox_verbrauch", 37)])
async def test_der_stand_uebersteht_einen_neustart(heute, monkeypatch, vorher, erwartet):
    """Auch, wenn er bis dahin von einem anderen Zähler kam: Dann beginnt nur der Zuwachs neu."""
    sensor, zaehler, _ = heute
    zaehler(960)
    zaehler(995)
    zaehler(2)
    sensor._zaehler = vorher
    gespeichert = sensor.extra_restore_state_data

    async def letzte():
        return gespeichert

    neu = sensor_platform.ETAPelletZeitraumSensor(sensor.coordinator, "heute")
    neu.hass = sensor.coordinator.hass
    monkeypatch.setattr(neu, "async_get_last_extra_data", letzte)
    monkeypatch.setattr(sensor_platform, "async_track_time_change", lambda *_, **__: lambda: None)
    monkeypatch.setattr(sensor_platform.CoordinatorEntity, "async_added_to_hass", lambda _self: _nichts())
    sensor.coordinator.data["entaschung_verbrauch"] = ETAValue(8, "8", "kg", False)
    await neu.async_added_to_hass()
    assert neu.native_value == erwartet


async def _nichts():
    return None


async def test_der_korrekturfaktor_gleicht_den_verbrauch_an(hass, hackgut, heute, monkeypatch):
    """Sofort und rückwirkend - die Zähler der Heizung bleiben, wie sie sind, geschrieben wird nichts."""
    sensor, zaehler, _ = heute
    coordinator = sensor.coordinator
    zahlen: list = []
    await number_platform.async_setup_entry(hass, hackgut, zahlen.extend)
    faktor = next(zahl for zahl in zahlen if zahl.translation_key == "hackgut_korrektur")
    assert (faktor.native_value, faktor.available, faktor.native_unit_of_measurement) == (1.0, True, None)
    monkeypatch.setattr(faktor, "async_write_ha_state", lambda: None)
    neu_gerechnet: list[str] = []

    def merken(name):
        async def neu():
            neu_gerechnet.append(name)

        return neu

    for name in ("saison", "prognose"):
        monkeypatch.setattr(getattr(coordinator, name), "async_request_refresh", merken(name))

    zaehler(100)
    assert zaehler(180) == 80
    await faktor.async_set_native_value(1.25)
    await asyncio.sleep(0)

    assert sensor.native_value == 100
    assert hackgut.options["hackgut_korrektur"] == 1.25
    assert neu_gerechnet == ["saison", "prognose"]
    assert coordinator.data["entaschung_verbrauch"].value == 180
    assert hass.session.gesetzte_werte == []
    with pytest.raises(HomeAssistantError):
        await faktor.async_set_native_value(20)
    assert faktor.native_value == 1.25


async def test_der_korrekturfaktor_gilt_auch_fuer_die_heizsaison(hass, hackgut, monkeypatch):
    from datetime import date

    from eta_heating_ws import saison as modul

    hackgut.options = {"hackgut_korrektur": 1.5}
    coordinator, _ = await einrichten(hass, hackgut)

    async def tageswerte(*_):
        return {date(2026, 12, 1): 40.0, date(2026, 12, 2): 60.0}, {}

    monkeypatch.setattr(modul, "async_tageswerte", tageswerte)
    monkeypatch.setattr(modul.dt_util, "now", lambda *_: datetime(2026, 12, 27, 12, tzinfo=dt_util.UTC))
    coordinator.saison._statistik_ids = lambda: ("sensor.zaehler", None)
    ergebnis = await coordinator.saison._async_update_data()
    assert ergebnis.verbrauch == 150
    assert next(monat for monat in ergebnis.monate if monat["monat"] == 12)["verbrauch"] == 150


async def test_am_pelletkessel_gibt_es_keinen_korrekturfaktor(hass, entry):
    entry.options = {"hackgut_korrektur": 1.5}
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    zahlen: list = []
    await number_platform.async_setup_entry(hass, entry, zahlen.extend)
    assert "hackgut_korrektur" not in [zahl.translation_key for zahl in zahlen]
    assert entry.runtime_data.verbrauch_faktor == 1.0


async def test_ausgeblendete_werte_nehmen_den_hackgutverbrauch_nicht_mit(hass, hackgut):
    """Der Gesamtverbrauch fehlt immer - daran hängt hier aber nur, was es für Hackgut nicht gibt."""
    hackgut.data["fehlende_ausblenden"] = False
    coordinator, _ = await einrichten(hass, hackgut)
    weg = platzhalter(coordinator)
    assert {"pellet_gesamtverbrauch", "pellet_energie_gesamt", "pellet_kosten_heute", "pellet_kosten_saison"} <= weg
    assert not {"pellet_verbrauch_heute", "pellet_verbrauch_saison", "pellet_prognose_morgen", "aschebox_voll_am"} & weg
    assert "pellet_verbrauch_heute" in abhaengige({"pellet_gesamtverbrauch"})
    assert "pellet_verbrauch_heute" in abhaengige({"entaschung_verbrauch"}, "entaschung_verbrauch")


async def test_austragung_und_stoker_stehen_da_wie_die_heizung_sie_nennt(hass, hackgut):
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    assert nach_schluessel["hackgut_austragung"].native_value == "Halt"
    assert nach_schluessel["hackgut_stoker"].native_value == "Aus"
    assert {"hackgut_austragung", "hackgut_stoker"} <= set(coordinator.schnelle_uris), (
        "ohne Anforderung in Prozent: sie laufen nur Sekunden"
    )


ANFORDERUNG = f"{BLOCK}/0/0/12058"


@pytest.mark.parametrize(("prozent", "laeuft"), [("100", True), ("7", True), ("0", False)])
async def test_die_anforderung_in_prozent_sagt_ob_das_lager_in_betrieb_ist(hass, hackgut, prozent, laeuft):
    """Bei 100 % läuft die Austragung durchgehend, bei 0 % steht sie - auch wenn sie gerade eine Pause macht."""
    hass.session.werte[ANFORDERUNG] = {"value": prozent, "str_value": prozent, "unit": "%"}
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    sensor = nach_schluessel["hackgut_anforderung"]
    assert (sensor.native_value, sensor.native_unit_of_measurement) == (float(prozent), "%")
    assert sensor.entity_id == "sensor.eta_heizung_hackgut_austragung_anforderung"
    assert nach_schluessel["hackgut_austragung"].native_value == "Halt"
    for key in ("hackgut_anforderung", "hackgut_austragung", "hackgut_stoker"):
        assert nach_schluessel[key].extra_state_attributes["in_betrieb"] is laeuft
    assert not {"hackgut_anforderung", "hackgut_austragung", "hackgut_stoker"} & set(coordinator.schnelle_uris)
    assert "laeuft" not in sensor.extra_state_attributes


async def test_null_prozent_gilt_sofort_auch_kurz_nach_dem_foerdern(hass, hackgut):
    hass.session.werte[ANFORDERUNG] = {"value": "0", "str_value": "0", "unit": "%"}
    hass.session.texte[f"{BLOCK}/0/2203/2001"] = "Vor"
    coordinator, _ = await einrichten(hass, hackgut)
    assert coordinator.hackgut_in_betrieb is False


async def test_austragung_in_echtzeit_zeigt_jeden_einzelnen_lauf(hass, hackgut):
    hackgut.options = {"hackgut_echtzeit": True}
    hass.session.werte[ANFORDERUNG] = {"value": "35", "str_value": "35", "unit": "%"}
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    sensor = nach_schluessel["hackgut_austragung"]

    assert (sensor.extra_state_attributes["in_betrieb"], sensor.extra_state_attributes["laeuft"]) == (True, False)
    hass.session.texte[f"{BLOCK}/0/2203/2001"] = "Vor"
    gemeldet: list = []
    coordinator.async_add_listener(lambda: gemeldet.append(sensor.native_value))
    await coordinator.async_austragung_lesen()
    await coordinator.async_austragung_lesen()
    assert sensor.extra_state_attributes["laeuft"] is True
    assert gemeldet == ["Vor"], "nur die Änderung geht weiter"


@pytest.mark.parametrize(("optionen", "takte"), [
    ({"hackgut_echtzeit": True}, [1, 3]),
    ({"hackgut_echtzeit": True, "schnell_intervall": 0}, [1]),
    ({}, [3]),
])
async def test_nur_mit_dem_haken_wird_die_austragung_jede_sekunde_gelesen(hass, hackgut, monkeypatch, optionen, takte):
    """Unabhängig von der schnellen Abfrage."""
    gestellt: list = []
    monkeypatch.setattr(
        eta_heating_ws,
        "async_track_time_interval",
        lambda _hass, _ziel, abstand: gestellt.append(abstand.total_seconds()) or (lambda: None),
    )
    hackgut.options = optionen
    await einrichten(hass, hackgut)
    assert sorted(takt for takt in gestellt if takt <= 3) == takte


async def test_antwortet_die_heizung_nicht_ruht_die_echtzeit(hass, hackgut, monkeypatch):
    hackgut.options = {"hackgut_echtzeit": True}
    coordinator, _ = await einrichten(hass, hackgut)
    gelesen: list = []

    async def lesen(uri):
        gelesen.append(uri)
        raise ETAApiError("weg")

    monkeypatch.setattr(coordinator.client, "async_get_value", lesen)
    for _ in range(12):
        await coordinator.async_austragung_lesen()
    assert gelesen == [f"{BLOCK}/0/2203/2001"] * 2, "nach zehn Takten Pause der nächste Versuch"
    coordinator.last_update_success = False
    coordinator._austragung_pause = 0
    await coordinator.async_austragung_lesen()
    assert len(gelesen) == 2


async def test_eine_langsame_antwort_staut_keine_anfragen_auf(hass, hackgut, monkeypatch):
    hackgut.options = {"hackgut_echtzeit": True}
    coordinator, _ = await einrichten(hass, hackgut)
    frei, anfragen = asyncio.Event(), []

    async def langsam(uri):
        anfragen.append(uri)
        await frei.wait()
        return ETAValue(0, "Vor", "", True)

    monkeypatch.setattr(coordinator.client, "async_get_value", langsam)
    erste = asyncio.create_task(coordinator.async_austragung_lesen())
    await asyncio.sleep(0)
    await coordinator.async_austragung_lesen()
    frei.set()
    await erste
    assert len(anfragen) == 1
    assert coordinator.hackgut_laeuft is True


@pytest.fixture
async def ohne_prozent(hass, hackgut, monkeypatch):
    """Eine Anlage, die an dieser Stelle einen Text statt Prozent nennt, mit einer stellbaren Uhr."""
    from eta_heating_ws import coordinator as modul

    hass.session.texte[ANFORDERUNG] = "Bereit"
    uhr = SimpleNamespace(jetzt=1000.0)
    monkeypatch.setattr(modul, "time", SimpleNamespace(monotonic=lambda: uhr.jetzt))
    coordinator, nach_schluessel = await einrichten(hass, hackgut)
    assert "hackgut_anforderung" not in nach_schluessel
    return coordinator, uhr


async def test_ohne_prozent_zaehlt_ein_kurzer_lauf_noch_fuenf_minuten(hass, ohne_prozent):
    coordinator, uhr = ohne_prozent
    assert coordinator.hackgut_in_betrieb is False, "seit dem Start lief nichts"
    hass.session.texte[f"{BLOCK}/0/2203/2001"] = "Vor"
    await coordinator.async_schnell_lesen()
    hass.session.texte[f"{BLOCK}/0/2203/2001"] = "Halt"
    await coordinator.async_schnell_lesen()
    uhr.jetzt += 299
    assert coordinator.hackgut_in_betrieb is True
    uhr.jetzt += 2
    assert coordinator.hackgut_in_betrieb is False


async def test_ohne_prozent_verraet_der_zaehler_einen_verpassten_lauf(hass, ohne_prozent):
    coordinator, uhr = ohne_prozent
    hass.session.werte[ENTASCHUNG] = {"value": "2", "str_value": "2", "unit": "kg"}
    await coordinator.async_refresh()
    assert coordinator.hackgut_in_betrieb is False, "zurückgestellt durch die Entaschung, nicht gefördert"
    hass.session.werte[ENTASCHUNG] = {"value": "3", "str_value": "3", "unit": "kg"}
    await coordinator.async_refresh()
    assert coordinator.hackgut_in_betrieb is True


async def test_rueckwaerts_ist_kein_foerdern(hass, ohne_prozent):
    coordinator, _ = ohne_prozent
    hass.session.texte |= {f"{BLOCK}/0/2203/2001": "Zurück", f"{BLOCK}/0/2201/2001": "Rückwärts"}
    await coordinator.async_schnell_lesen()
    assert coordinator.hackgut_in_betrieb is False


async def test_unter_anderem_namen_findet_die_kennung_die_austragung(hass, hackgut):
    hass.session.menu = menu_hackgut(
        HACKGUT.replace('0/2203/0" name="Austragung"', '0/2203/0" name="Discharge"').replace('name="Stoker">', 'name="Feeder">')
    )
    coordinator, _ = await einrichten(hass, hackgut)
    assert coordinator.discovered_uris["hackgut_austragung"] == f"{BLOCK}/0/2203/2001"
    assert coordinator.discovered_uris["hackgut_stoker"] == f"{BLOCK}/0/2201/2001"


async def test_die_karte_bekommt_ein_hackgutlager_gleich_hinter_dem_kessel(hass, hackgut):
    await einrichten(hass, hackgut)
    teile = anlage(hass, hackgut)["teile"]
    assert [teil["id"] for teil in teile][:2] == ["kessel", "hackgutlager"]
    lager = teile[1]
    assert (lager["art"], lager["bloecke"], lager["von"], lager["programme"]) == ("hackgutlager", [], None, [])


async def test_ohne_austragung_und_stoker_kein_hackgutlager(hass, hackgut):
    ohne = re.sub(r'<object uri="/40/10561/0/22\d\d/0".*?\n    </object>', "", HACKGUT, flags=re.DOTALL)
    assert "/2203/" not in ohne and "/2201/" not in ohne
    hass.session.menu = menu_hackgut(ohne)
    await einrichten(hass, hackgut)
    assert "hackgutlager" not in [teil["id"] for teil in anlage(hass, hackgut)["teile"]]


def test_auch_das_hackgutlager_darf_eigene_werte_tragen():
    assert eigene_werte({"hackgutlager": ["sensor.fuellstand"], "erfunden": ["sensor.x"]}) == {
        "hackgutlager": ["sensor.fuellstand"]
    }


def test_jeder_hackgutwert_hat_name_id_und_geraet():
    ids = feste_ids()["sensor"]
    for key, id_ in ids.items():
        if not key.startswith("hackgut_"):
            continue
        assert id_.startswith("sensor.eta_heizung_hackgut")
        assert teil_der_entitaet(key) == (None if "prognose" in key else "kessel")
