"""Eine Anlage direkt melden, siehe meldung.py: zeigen, zustimmen, senden, zurückziehen.

Hier geht nichts ins Internet: Gegenstelle merkt sich, was hinausginge,
und antwortet wie die Annahmestelle.
"""

from __future__ import annotations

import copy
import inspect
import json
import re
from datetime import timedelta
from types import SimpleNamespace

import aiohttp
import pytest
import voluptuous as vol
from homeassistant.exceptions import Unauthorized

import eta_heating_ws
from eta_heating_ws import meldung
from eta_heating_ws.const import VERSION
from eta_heating_ws.diagnostics import async_get_config_entry_diagnostics
from eta_heating_ws.meldung import (
    ADRESSE,
    ANGABEN,
    HOECHSTENS_BYTES,
    KESSELTYPEN,
    MeldungFehler,
    async_entfernt,
    async_hinweis_vorbereiten,
    async_hinweis_wegnehmen,
    async_senden,
    async_vorschau,
    async_zurueckziehen,
    hinweis_offen,
    meldung_bauen,
)

from .test_uebersicht import als_admin, uebersicht

ANGABE = {"kessel": "Pellets", "modell": " ePE 20 ", "software": "", "fehlt": "Solar Leistung zeigt -"}


class Gegenstelle:
    """Die Annahmestelle: antwortet mit status oder wirft fehler. anfragen: was hinausging."""

    def __init__(self) -> None:
        self.anfragen: list[SimpleNamespace] = []
        self.status = {"POST": 201, "DELETE": 200}
        self.fehler: Exception | None = None

    def request(self, methode, adresse, *, data=None, headers=None, timeout=None, allow_redirects=True):
        self.anfragen.append(
            SimpleNamespace(
                methode=methode, adresse=adresse, kopf=headers,
                inhalt=None if data is None else json.loads(data), umleiten=allow_redirects,
            )
        )
        gegenstelle = self

        class Antwort:
            async def __aenter__(self):
                if gegenstelle.fehler is not None:
                    raise gegenstelle.fehler
                return SimpleNamespace(status=gegenstelle.status[methode])

            async def __aexit__(self, *_):
                return False

        return Antwort()


@pytest.fixture
def gegenstelle(monkeypatch) -> Gegenstelle:
    stelle = Gegenstelle()
    monkeypatch.setattr(meldung, "async_get_clientsession", lambda _hass: stelle)
    return stelle


@pytest.fixture
def ablage(monkeypatch) -> dict:
    """Der gespeicherte Stand, wie er auf der Platte läge."""
    dateien: dict = {}

    class Speicher:
        def __init__(self, hass, version, schluessel):
            self.schluessel = schluessel

        async def async_load(self):
            return copy.deepcopy(dateien.get(self.schluessel))

        async def async_save(self, daten):
            dateien[self.schluessel] = copy.deepcopy(daten)

        async def async_remove(self):
            dateien.pop(self.schluessel, None)

    monkeypatch.setattr(meldung, "Store", Speicher)
    return dateien


@pytest.fixture
async def anlage(hass, entry, gegenstelle, ablage):
    entry.unique_id = "192.0.2.10:8080"
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    await entry.runtime_data.zeitprogramme_bereit()
    hass.config_entries.geladen.append(entry)
    return entry


def stand(ablage, entry_id="testeintrag") -> dict:
    return ablage["eta_heating_ws.meldung"][entry_id]


async def test_die_vorschau_sendet_nichts_und_speichert_nichts(hass, anlage, gegenstelle, ablage):
    vorschau = await async_vorschau(hass, anlage)

    assert gegenstelle.anfragen == []
    assert ablage == {}
    assert vorschau["adresse"] == ADRESSE
    assert (vorschau["gesendet"], vorschau["ungewiss"]) == (None, False)
    assert len(vorschau["inhalt"]["data"]["menuebaum"]) > 50


async def test_gesendet_wird_genau_die_gezeigte_fassung(hass, anlage, gegenstelle):
    """Auch wenn sich seit der Vorschau ein Wert geändert hat."""
    vorschau = await async_vorschau(hass, anlage)
    gezeigt = copy.deepcopy(vorschau["inhalt"])
    anlage.runtime_data.data.clear()

    antwort = await async_senden(hass, anlage, vorschau["nummer"], ANGABE)

    [anfrage] = gegenstelle.anfragen
    assert (anfrage.methode, anfrage.adresse) == ("POST", f"{ADRESSE}/meldung")
    assert anfrage.umleiten is False
    assert anfrage.inhalt == {
        "angaben": {"kessel": "Pellets", "modell": "ePE 20", "fehlt": "Solar Leistung zeigt -"},
        **gezeigt,
    }, "leere Angaben fehlen, sonst nichts anders"
    assert anfrage.kopf["User-Agent"] == f"eta-heating-ws/{VERSION}"
    assert anfrage.kopf["Content-Type"] == "application/json"
    assert re.fullmatch(r"[0-9a-f]{32}", anfrage.kopf["X-ETA-Kennung"])
    assert antwort["gesendet"] and antwort["ungewiss"] is False


async def test_nur_das_noetige_verlaesst_home_assistant(hass, anlage):
    diagnose = await async_get_config_entry_diagnostics(hass, anlage)
    diagnose["nicht_verwendet"] = []
    diagnose["weitere_werte"]["werte"] = [
        {"name": "HK › Heizkreis › Urlaub › Beginn", "adresse": "/1", "wert": "24.12.2026"},
        {"name": "HK › Heizkreis › Zeitprogramm › Montag › Zeitfenster 1", "adresse": "/2", "wert": "06:00"},
        {"name": "Kessel › Volllaststunden", "adresse": "/3", "wert": 812},
    ]
    diagnose["schreibzugriff"]["zeitprogramme"] = {
        "heizkreis": {
            "zeitplan": "schedule.bad_von_oma",
            "ausserhalb_der_zeitfenster": {"Montag": 16.0},
            "zeitfenster": {"Montag 1": "06:00-22:00 21,0"},
        }
    }
    fertig = meldung_bauen(diagnose)

    assert set(fertig) == {"integration_version", "data"}
    assert set(fertig["data"]) == {
        "menuebaum", "messwerte", "zustandstexte", "konfiguration", "erkennung", "weitere_werte",
        "schreibzugriff",
    }
    assert set(fertig["data"]["konfiguration"]) <= {"components", "fub_names", "puffer_volumen"}
    assert set(fertig["data"]["erkennung"]) <= {"webservice_version", "von_hand_zugeordnet"}
    assert [w["name"] for w in fertig["data"]["weitere_werte"]["werte"]] == [
        "HK › Heizkreis › Zeitprogramm › Montag › Zeitfenster 1", "Kessel › Volllaststunden",
    ], "Urlaub bleibt weg"
    assert set(fertig["data"]["schreibzugriff"]) == {
        "zeitprogramme", "zeitprogramm_nicht_beschreibbar", "ausserhalb_der_zeitfenster_nicht_beschreibbar",
    }
    assert fertig["data"]["schreibzugriff"]["zeitprogramme"] == {
        "heizkreis": {
            "ausserhalb_der_zeitfenster": {"Montag": 16.0},
            "zeitfenster": {"Montag 1": "06:00-22:00 21,0"},
        }
    }, "ohne die Entität aus Home Assistant"
    text = json.dumps(fertig)
    assert "192.0.2.10" not in text
    for wort in ("prognose", "zeitplan", "kesselsperre", "aschebox_plan", "home_assistant"):
        assert f'"{wort}"' not in text


async def test_die_fuehler_nicht_eingerichteter_teile_gehen_mit(hass, anlage):
    """Daran zeigt sich, was eine Heizung für ein Teil meldet, das es nicht gibt."""
    hass.session.texte["/120/10103/0/11060/0"] = "---"
    daten = (await async_vorschau(hass, anlage))["inhalt"]["data"]

    zeilen = {z["name"]: z for z in daten["weitere_werte"]["werte"] if z.get("nicht_verwendet")}
    assert {name.split(" › ")[0] for name in zeilen} == {"Solar", "HK3", "HK4", "PVM"}
    assert zeilen["HK3 › heizkreis3_vorlauf"] == {
        "name": "HK3 › heizkreis3_vorlauf", "adresse": "/120/10103/0/11060/0",
        "wert": "---", "einheit": "", "nicht_verwendet": True,
    }
    solar = zeilen["Solar › solar_kollektor"]
    assert (solar["wert"], solar["einheit"]) == (55.5, "°C")
    assert not {z["adresse"] for z in zeilen.values()} & {
        m["uri"] for m in daten["messwerte"].values()
    }, "was eingerichtet ist, steht bei den Messwerten"


def test_der_block_diagnose_fehlt_auch_in_der_meldung():
    """Am Display steht er nur mit Passwort, siehe weitere_werte.VERBORGEN."""
    fertig = meldung_bauen(
        {
            "menuebaum": [
                "Kessel  /264/10891",
                "  Zustand  /264/10891/0/0/12000",
                "Diagnose  /264/10911",
                "  Geheim  /264/10911/0/0/1",
                "    Geheimer  /264/10911/0/0/2",
                "Sys  /264/10601",
                "  Außentemperatur  /264/10601/0/0/12197",
                "Anders benannt  /264/10911",
                "  Geheim  /264/10911/0/0/1",
            ]
        }
    )
    assert fertig["data"]["menuebaum"] == [
        "Kessel  /264/10891",
        "  Zustand  /264/10891/0/0/12000",
        "Sys  /264/10601",
        "  Außentemperatur  /264/10601/0/0/12197",
    ]


async def test_eine_neue_meldung_behaelt_die_kennung(hass, anlage, gegenstelle, ablage):
    """Daran erkennt die Annahmestelle, welche Meldung sie ersetzt."""
    for _ in range(2):
        await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)

    erste, zweite = gegenstelle.anfragen
    assert erste.kopf["X-ETA-Kennung"] == zweite.kopf["X-ETA-Kennung"] == stand(ablage)["kennung"]


async def test_die_kennung_bleibt_in_home_assistant(hass, anlage, ablage):
    vorschau = await async_vorschau(hass, anlage)
    antwort = await async_senden(hass, anlage, vorschau["nummer"], ANGABE)
    kennung = stand(ablage)["kennung"]

    diagnose = await async_get_config_entry_diagnostics(hass, anlage)
    for daten in (diagnose, antwort, await async_vorschau(hass, anlage)):
        assert kennung not in json.dumps(daten, default=str)


async def test_ohne_gueltige_vorschau_geht_nichts_hinaus(hass, anlage, gegenstelle):
    with pytest.raises(MeldungFehler) as fehler:
        await async_senden(hass, anlage, "erfunden", ANGABE)
    assert fehler.value.grund == "veraltet"

    nummer = (await async_vorschau(hass, anlage))["nummer"]
    await async_vorschau(hass, anlage)
    with pytest.raises(MeldungFehler):
        await async_senden(hass, anlage, nummer, ANGABE)
    assert gegenstelle.anfragen == []


async def test_nach_dem_senden_gilt_die_vorschau_nicht_mehr(hass, anlage, gegenstelle):
    """Ein doppelter Tipp sendet nicht zweimal."""
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    await async_senden(hass, anlage, nummer, ANGABE)
    with pytest.raises(MeldungFehler):
        await async_senden(hass, anlage, nummer, ANGABE)
    assert len(gegenstelle.anfragen) == 1


@pytest.mark.parametrize(
    "status, grund",
    [(413, "zu_gross"), (422, "unvollstaendig"), (429, "zu_oft"), (503, "geschlossen"), (403, "unerwartet"), (302, "unerwartet")],
)
async def test_eine_ablehnung_nennt_den_grund_und_wird_nicht_wiederholt(hass, anlage, gegenstelle, ablage, status, grund):
    gegenstelle.status["POST"] = status
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    with pytest.raises(MeldungFehler) as fehler:
        await async_senden(hass, anlage, nummer, ANGABE)

    assert fehler.value.grund == grund
    assert len(gegenstelle.anfragen) == 1
    assert (stand(ablage)["gesendet"], stand(ablage)["ungewiss"]) == (None, False)

    gegenstelle.status["POST"] = 201
    assert (await async_senden(hass, anlage, nummer, ANGABE))["gesendet"], "ein neuer Versuch von Hand geht"


async def test_eine_ablehnung_vergisst_die_fruehere_meldung_nicht(hass, anlage, gegenstelle, ablage):
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    gesendet = stand(ablage)["gesendet"]
    gegenstelle.status["POST"] = 503
    with pytest.raises(MeldungFehler):
        await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    assert stand(ablage)["gesendet"] == gesendet


def ohne_verbindung():
    return aiohttp.ClientConnectorError(SimpleNamespace(ssl=None, host="x", port=443), OSError("kein Netz"))


@pytest.mark.parametrize(
    "fehler, grund, ungewiss",
    [
        (ohne_verbindung(), "keine_verbindung", False),
        (TimeoutError(), "ungewiss", True),
        (aiohttp.ServerDisconnectedError(), "ungewiss", True),
    ],
)
async def test_bricht_die_verbindung_ab_laesst_sich_die_meldung_zurueckziehen(
    hass, anlage, gegenstelle, ablage, fehler, grund, ungewiss
):
    """Kam gar keine Verbindung zustande, gibt es nichts zurückzuziehen. Riss sie ab, kann die Meldung da sein."""
    gegenstelle.fehler = fehler
    with pytest.raises(MeldungFehler) as gemeldet:
        await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    assert gemeldet.value.grund == grund
    assert (await async_vorschau(hass, anlage))["ungewiss"] is ungewiss

    gegenstelle.fehler = None
    if ungewiss:
        assert await async_zurueckziehen(hass, anlage) == {"gesendet": None, "ungewiss": False}
        assert gegenstelle.anfragen[-1].methode == "DELETE"
    else:
        with pytest.raises(MeldungFehler) as nichts:
            await async_zurueckziehen(hass, anlage)
        assert nichts.value.grund == "nichts_gesendet"


async def test_die_kennung_ist_gespeichert_bevor_etwas_hinausgeht(hass, anlage, gegenstelle, ablage):
    """Fällt Home Assistant mitten im Senden aus, ist die Meldung trotzdem noch zurückziehbar."""
    gegenstelle.fehler = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    assert stand(ablage)["ungewiss"] is True
    assert stand(ablage)["kennung"] == gegenstelle.anfragen[0].kopf["X-ETA-Kennung"]


async def test_zurueckziehen(hass, anlage, gegenstelle, ablage):
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    kennung = stand(ablage)["kennung"]

    assert await async_zurueckziehen(hass, anlage) == {"gesendet": None, "ungewiss": False}

    anfrage = gegenstelle.anfragen[-1]
    assert (anfrage.methode, anfrage.adresse, anfrage.inhalt) == ("DELETE", f"{ADRESSE}/meldung", None)
    assert anfrage.kopf["X-ETA-Kennung"] == kennung == stand(ablage)["kennung"], "sie bleibt für später"


async def test_scheitert_das_zurueckziehen_bleibt_die_meldung_vermerkt(hass, anlage, gegenstelle, ablage):
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    gegenstelle.status["DELETE"] = 429
    with pytest.raises(MeldungFehler) as fehler:
        await async_zurueckziehen(hass, anlage)
    assert fehler.value.grund == "zu_oft"
    assert stand(ablage)["gesendet"]


async def test_neu_eingerichtet_laesst_sich_die_alte_meldung_zurueckziehen(hass, anlage, gegenstelle, ablage):
    """Entfernen und neu einrichten ändert den Eintrag, die Anlage ist dieselbe."""
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    kennung = stand(ablage)["kennung"]
    await async_entfernt(hass, anlage)
    anlage.entry_id = "neuer_eintrag"

    assert (await async_vorschau(hass, anlage))["gesendet"]
    await async_zurueckziehen(hass, anlage)

    assert gegenstelle.anfragen[-1].kopf["X-ETA-Kennung"] == kennung
    assert list(ablage["eta_heating_ws.meldung"]) == ["neuer_eintrag"]


async def test_eine_andere_anlage_uebernimmt_nichts(hass, anlage, ablage):
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    await async_entfernt(hass, anlage)
    anlage.entry_id, anlage.unique_id = "zweite", "192.0.2.99:8080"
    assert (await async_vorschau(hass, anlage))["gesendet"] is None


async def test_ohne_offene_meldung_bleibt_nach_dem_entfernen_nichts_liegen(hass, anlage, ablage):
    await async_entfernt(hass, anlage)
    assert ablage == {}
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    await async_zurueckziehen(hass, anlage)
    await async_entfernt(hass, anlage)
    assert ablage == {}


async def test_antwortet_die_heizung_nicht_geht_nur_das_zurueckziehen(hass, anlage, gegenstelle, monkeypatch):
    await async_senden(hass, anlage, (await async_vorschau(hass, anlage))["nummer"], ANGABE)
    monkeypatch.setattr(
        meldung, "async_get_config_entry_diagnostics",
        lambda *_: _fertig({"menuebaum": ["Menübaum nicht lesbar: Zeitüberschreitung"]}),
    )
    vorschau = await async_vorschau(hass, anlage)
    assert (vorschau["nummer"], vorschau["inhalt"]) == (None, None)
    assert vorschau["gesendet"]

    with pytest.raises(MeldungFehler):
        await async_senden(hass, anlage, "None", ANGABE)
    assert (await async_zurueckziehen(hass, anlage))["gesendet"] is None


async def _fertig(wert):
    return wert


async def test_zu_grosses_geht_gar_nicht_erst_hinaus(hass, anlage, gegenstelle):
    vorschau = await async_vorschau(hass, anlage)
    vorschau["inhalt"]["data"]["menuebaum"].append("x" * HOECHSTENS_BYTES)
    with pytest.raises(MeldungFehler) as fehler:
        await async_senden(hass, anlage, vorschau["nummer"], ANGABE)
    assert fehler.value.grund == "zu_gross"
    assert gegenstelle.anfragen == []


@pytest.mark.parametrize(
    "angaben",
    [{}, {"kessel": "Gas"}, {"kessel": "Pellets", "fehlt": "x" * 501}, {"kessel": "Pellets", "software": "1" * 21}, {"kessel": "Pellets", "name": "Oma"}],
)
def test_ungueltige_angaben(angaben):
    with pytest.raises(vol.Invalid):
        ANGABEN(angaben)


def test_alle_kesseltypen_gelten():
    for kessel in KESSELTYPEN:
        ANGABEN({"kessel": kessel})


async def ruf(hass, befehl, verbindung, **mehr):
    """Ruft einen Websocket-Befehl wie Home Assistant und wartet ihn ab."""
    laufend: list = []
    hass.async_create_background_task = lambda ziel, name, eager_start=True: laufend.append(ziel)
    befehl(hass, verbindung, {"id": 1, "eintrag": "testeintrag", **mehr})
    for ziel in laufend:
        await ziel


async def test_die_befehle_der_karte(hass, anlage, gegenstelle):
    verbindung = als_admin()
    await ruf(hass, meldung._ws_vorschau, verbindung)
    [(_, vorschau)] = verbindung.ergebnisse
    await ruf(hass, meldung._ws_senden, verbindung, nummer=vorschau["nummer"], angaben=ANGABE)
    await ruf(hass, meldung._ws_zurueckziehen, verbindung)
    assert [a.methode for a in gegenstelle.anfragen] == ["POST", "DELETE"]
    assert verbindung.fehler == []

    await ruf(hass, meldung._ws_zurueckziehen, verbindung)
    await ruf(hass, meldung._ws_vorschau, verbindung, eintrag="fremd")
    assert [grund for _, grund, _ in verbindung.fehler] == ["nichts_gesendet", "nicht_gefunden"]


@pytest.mark.parametrize("befehl", ["_ws_vorschau", "_ws_senden", "_ws_zurueckziehen"])
async def test_nur_administratoren(hass, anlage, gegenstelle, befehl):
    with pytest.raises(Unauthorized):
        await ruf(hass, getattr(meldung, befehl), als_admin(False), nummer="x", angaben=ANGABE)
    assert gegenstelle.anfragen == []


async def test_die_karte_erfaehrt_dass_es_den_weg_gibt(hass, anlage):
    [struktur] = await uebersicht(hass)
    assert struktur["direkt_melden"] is True


def test_nichts_geschieht_von_allein():
    """Außer den drei Befehlen der Karte ruft nichts in der Integration das Senden auf."""
    ordner = inspect.getfile(meldung).rsplit("/", 1)[0]
    from pathlib import Path

    for datei in Path(ordner).glob("*.py"):
        text = datei.read_text(encoding="utf-8")
        if datei.name != "meldung.py":
            assert "async_senden" not in text and "async_zurueckziehen" not in text, datei.name
            assert "workers.dev" not in text, datei.name


@pytest.fixture
def seit_einer_woche(anlage):
    anlage.created_at -= timedelta(days=7)
    return anlage


def test_der_hinweis_wartet_bis_die_anlage_einige_tage_laeuft(hass, anlage):
    assert hinweis_offen(hass, anlage) is False, "gerade erst eingerichtet"
    anlage.created_at -= meldung.HINWEIS_NACH
    assert hinweis_offen(hass, anlage) is True


async def test_der_hinweis_allein_sendet_nichts(hass, seit_einer_woche, gegenstelle):
    assert (await uebersicht(hass))[0]["melden_hinweis"] is True
    assert gegenstelle.anfragen == []


async def test_weggetippt_kommt_der_hinweis_nie_wieder(hass, seit_einer_woche, gegenstelle, ablage):
    await async_hinweis_wegnehmen(hass, seit_einer_woche)
    assert hinweis_offen(hass, seit_einer_woche) is False

    await async_hinweis_vorbereiten(hass, seit_einer_woche)
    assert hinweis_offen(hass, seit_einer_woche) is False, "auch nach einem Neustart"
    assert gegenstelle.anfragen == []
    assert "kennung" not in stand(ablage)


async def test_nach_dem_wegtippen_laesst_sich_die_anlage_trotzdem_melden(hass, seit_einer_woche, ablage):
    await async_hinweis_wegnehmen(hass, seit_einer_woche)
    vorschau = await async_vorschau(hass, seit_einer_woche)
    assert vorschau["gesendet"] is None
    await async_senden(hass, seit_einer_woche, vorschau["nummer"], ANGABE)
    assert re.fullmatch(r"[0-9a-f]{32}", stand(ablage)["kennung"])


async def test_das_wegtippen_loescht_keine_gesendete_meldung(hass, seit_einer_woche, ablage):
    await async_senden(hass, seit_einer_woche, (await async_vorschau(hass, seit_einer_woche))["nummer"], ANGABE)
    vorher = copy.deepcopy(stand(ablage))
    await async_hinweis_wegnehmen(hass, seit_einer_woche)
    assert stand(ablage) == vorher


async def test_nach_einer_meldung_kommt_kein_hinweis_auch_nicht_nach_dem_zurueckziehen(hass, seit_einer_woche):
    await async_senden(hass, seit_einer_woche, (await async_vorschau(hass, seit_einer_woche))["nummer"], ANGABE)
    assert hinweis_offen(hass, seit_einer_woche) is False
    await async_zurueckziehen(hass, seit_einer_woche)
    await async_hinweis_vorbereiten(hass, seit_einer_woche)
    assert hinweis_offen(hass, seit_einer_woche) is False


async def test_offene_karten_erfahren_vom_wegtippen_genau_einmal(hass, seit_einer_woche, monkeypatch):
    signale = []
    monkeypatch.setattr(meldung, "async_dispatcher_send", lambda _hass, signal: signale.append(signal))
    await async_hinweis_wegnehmen(hass, seit_einer_woche)
    await async_hinweis_wegnehmen(hass, seit_einer_woche)
    assert signale == [meldung.GEAENDERT]


async def test_den_hinweis_nimmt_nur_ein_administrator_weg(hass, seit_einer_woche):
    with pytest.raises(Unauthorized):
        meldung._ws_hinweis(
            hass, SimpleNamespace(user=SimpleNamespace(is_admin=False)),
            {"id": 1, "type": "eta_heating_ws/meldung_hinweis", "eintrag": seit_einer_woche.entry_id},
        )
    assert hinweis_offen(hass, seit_einer_woche) is True
