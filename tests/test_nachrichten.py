"""Nachrichten zu einer gemeldeten Anlage, siehe nachrichten.py: nachsehen, lesen, beantworten.

Hier geht nichts ins Internet, siehe Gegenstelle in conftest.py.
"""

from __future__ import annotations

import copy
from datetime import timedelta
from types import SimpleNamespace

import aiohttp
import pytest
import voluptuous as vol
from homeassistant.exceptions import Unauthorized
from homeassistant.util import dt as dt_util

from eta_heating_ws import meldung, nachrichten
from eta_heating_ws.diagnostics import async_get_config_entry_diagnostics
from eta_heating_ws.meldung import ADRESSE, MeldungFehler, async_gemerktes_laden, async_senden, async_zurueckziehen
from eta_heating_ws.nachrichten import async_erlauben, async_erledigen, async_nachsehen, fuer_fenster
from eta_heating_ws.seitenleiste import ANGEMELDET

from .test_meldung import ANGABE, ruf, stand, vorschau_ganz
from .test_uebersicht import als_admin, uebersicht

RUECKFRAGE = {"id": 1798380000000, "text": "Steht am Display\n„Warmwasser“ oder „FWM“?", "frage": True}
BEHOBEN = {"id": 1798390000000, "text": "Das ist in der nächsten Version behoben.", "frage": False}


async def melden(hass, eintrag, rueckfragen: bool | None = True) -> None:
    vorschau = await vorschau_ganz(hass, eintrag)
    await async_senden(hass, eintrag, vorschau["nummer"], ANGABE, rueckfragen)


@pytest.fixture
async def gemeldet(hass, anlage, gegenstelle):
    """Eine gemeldete Anlage, Rückfragen sind erlaubt. Auf dem Server warten zwei Nachrichten."""
    await melden(hass, anlage)
    gegenstelle.anfragen.clear()
    gegenstelle.nachrichten = {"nachrichten": [RUECKFRAGE, BEHOBEN]}
    return anlage


def wege(gegenstelle) -> list[tuple[str, str]]:
    return [(a.methode, a.adresse.removeprefix(ADRESSE)) for a in gegenstelle.anfragen]


async def test_das_haekchen_geht_mit_der_meldung_mit(hass, anlage, gegenstelle, ablage):
    await melden(hass, anlage, True)
    assert gegenstelle.anfragen[-1].inhalt["rueckfragen"] is True
    assert stand(ablage)["rueckfragen"] is True

    await melden(hass, anlage, None)
    assert gegenstelle.anfragen[-1].inhalt["rueckfragen"] is True, "eine ältere Karte fragt nicht, es bleibt dabei"

    await melden(hass, anlage, False)
    assert gegenstelle.anfragen[-1].inhalt["rueckfragen"] is False
    assert stand(ablage)["rueckfragen"] is False


async def test_ohne_eigene_meldung_sieht_niemand_nach(hass, anlage, gegenstelle, nachrichten_ohne_hass):
    await async_nachsehen(hass, anlage)
    await nachrichten_ohne_hass.takt(None)
    with pytest.raises(MeldungFehler) as fehler:
        await async_erlauben(hass, anlage, True)
    assert fehler.value.grund == "nichts_gesendet"
    assert gegenstelle.anfragen == []


async def test_nach_dem_zurueckziehen_ist_alles_weg(hass, gemeldet, gegenstelle, ablage, nachrichten_ohne_hass):
    await nachrichten_ohne_hass.takt(None)
    assert nachrichten_ohne_hass.meldungen
    await async_zurueckziehen(hass, gemeldet)
    assert nachrichten_ohne_hass.meldungen == {}
    gegenstelle.anfragen.clear()

    await async_nachsehen(hass, gemeldet)
    await nachrichten_ohne_hass.takt(None)

    assert gegenstelle.anfragen == []
    assert fuer_fenster(hass, gemeldet) == {"nachrichten": [], "rueckfragen": False}
    assert set(stand(ablage)) == {"kennung", "anlage", "gesendet", "ungewiss"}


async def test_nachsehen_nennt_nur_die_kennung(hass, gemeldet, gegenstelle, ablage):
    await async_nachsehen(hass, gemeldet)

    [anfrage] = gegenstelle.anfragen
    assert (anfrage.methode, anfrage.adresse, anfrage.inhalt) == ("GET", f"{ADRESSE}/nachricht", None)
    assert set(anfrage.kopf) == {"X-ETA-Kennung", "User-Agent"}
    assert anfrage.kopf["X-ETA-Kennung"] == stand(ablage)["kennung"]
    assert anfrage.umleiten is False
    assert fuer_fenster(hass, gemeldet)["nachrichten"] == [RUECKFRAGE, BEHOBEN]


async def test_von_allein_hoechstens_einmal_am_tag(hass, gemeldet, gegenstelle, monkeypatch, nachrichten_ohne_hass):
    uhr = SimpleNamespace(jetzt=dt_util.utcnow())
    monkeypatch.setattr(
        nachrichten, "dt_util", SimpleNamespace(utcnow=lambda: uhr.jetzt, parse_datetime=dt_util.parse_datetime)
    )
    assert nachrichten_ohne_hass.abstand <= timedelta(hours=1)
    for _ in range(49):
        await nachrichten_ohne_hass.takt(None)
        uhr.jetzt += timedelta(hours=1)
    assert wege(gegenstelle) == [("GET", "/nachricht")] * 3, "zu Beginn, nach 24 und nach 48 Stunden"


async def test_ohne_internet_bleibt_es_bei_einem_versuch_am_tag(hass, gemeldet, gegenstelle, nachrichten_ohne_hass):
    gegenstelle.fehler = aiohttp.ClientError()
    await nachrichten_ohne_hass.takt(None)
    await nachrichten_ohne_hass.takt(None)
    assert len(gegenstelle.anfragen) == 1
    assert nachrichten_ohne_hass.meldungen == {}


@pytest.mark.parametrize("erlaubt", [False, None], ids=["abgelehnt", "nie gefragt"])
async def test_ohne_erlaubnis_nie_von_allein(hass, gemeldet, gegenstelle, ablage, erlaubt, nachrichten_ohne_hass):
    alt = copy.deepcopy(ablage["eta_heating_ws.meldung"])
    if erlaubt is None:
        del alt["testeintrag"]["rueckfragen"]
    else:
        alt["testeintrag"]["rueckfragen"] = erlaubt
    ablage["eta_heating_ws.meldung"] = alt
    await async_gemerktes_laden(hass, gemeldet)

    await nachrichten_ohne_hass.takt(None)
    assert gegenstelle.anfragen == []

    await ruf(hass, nachrichten._ws_nachrichten, als_admin(), nachsehen=True)
    assert wege(gegenstelle) == [("GET", "/nachricht")], "wer das Fenster öffnet, sieht sie trotzdem"


async def test_eine_neue_nachricht_meldet_sich_einmal_ohne_ihren_text(hass, gemeldet, gegenstelle, monkeypatch, nachrichten_ohne_hass):
    monkeypatch.setattr(nachrichten, "faellig", lambda _stand: True)
    await nachrichten_ohne_hass.takt(None)
    [(titel, text)] = nachrichten_ohne_hass.meldungen.values()
    assert titel == "Antwort zu deiner Meldung"
    assert "Warmwasser" not in text and "behoben" not in text, "fremder Text stünde dort als Markdown"
    assert "/eta_heizung" not in text, "die Seite gibt es hier nicht"

    nachrichten_ohne_hass.meldungen.clear()
    await nachrichten_ohne_hass.takt(None)
    assert nachrichten_ohne_hass.meldungen == {}, "zu bekannten Nachrichten kommt nichts mehr"

    hass.data[ANGEMELDET] = [{"eintrag": gemeldet.entry_id, "nur_admin": True}]
    hass.config.language = "en-GB"
    gegenstelle.nachrichten["nachrichten"].append({"id": 1798400000000, "text": "Danke", "frage": False})
    await nachrichten_ohne_hass.takt(None)
    [(titel, text)] = nachrichten_ohne_hass.meldungen.values()
    assert titel == "Reply to your report"
    assert text.endswith("[Read the message](/eta_heizung)")


async def test_antworten_schickt_genau_den_text(hass, gemeldet, gegenstelle, ablage, nachrichten_ohne_hass):
    await nachrichten_ohne_hass.takt(None)
    gegenstelle.anfragen.clear()

    rest = await async_erledigen(hass, gemeldet, RUECKFRAGE["id"], "Dort steht „FWM“.")

    [anfrage] = gegenstelle.anfragen
    assert (anfrage.methode, anfrage.adresse) == ("POST", f"{ADRESSE}/nachricht/{RUECKFRAGE['id']}")
    assert anfrage.inhalt == {"text": "Dort steht „FWM“."}
    assert rest["nachrichten"] == [BEHOBEN] == stand(ablage)["nachrichten"]
    assert nachrichten_ohne_hass.meldungen, "eine ist noch ungelesen"

    await async_erledigen(hass, gemeldet, BEHOBEN["id"])
    assert (gegenstelle.anfragen[-1].methode, gegenstelle.anfragen[-1].inhalt) == ("DELETE", None)
    assert stand(ablage)["nachrichten"] == []
    assert nachrichten_ohne_hass.meldungen == {}


async def test_abgelegt_wird_erst_wenn_jemand_sie_gelesen_hat(hass, gemeldet, gegenstelle, nachrichten_ohne_hass):
    """Beim Ablegen löscht der Server den Text."""
    await nachrichten_ohne_hass.takt(None)
    await ruf(hass, nachrichten._ws_nachrichten, als_admin(), nachsehen=True)
    await uebersicht(hass)
    assert {methode for methode, _ in wege(gegenstelle)} == {"GET"}


@pytest.mark.parametrize(
    ("status", "grund"), [(429, "zu_oft"), (503, "geschlossen"), (422, "unvollstaendig"), (500, "unerwartet")]
)
async def test_scheitert_die_antwort_bleibt_die_nachricht(hass, gemeldet, gegenstelle, ablage, status, grund):
    await async_nachsehen(hass, gemeldet)
    gegenstelle.status["POST"] = status
    with pytest.raises(MeldungFehler) as fehler:
        await async_erledigen(hass, gemeldet, RUECKFRAGE["id"], "Hallo")
    assert fehler.value.grund == grund
    assert stand(ablage)["nachrichten"] == [RUECKFRAGE, BEHOBEN]


async def test_eine_zurueckgenommene_nachricht_verschwindet_und_sagt_es(hass, gemeldet, gegenstelle, ablage):
    await async_nachsehen(hass, gemeldet)
    gegenstelle.status["POST"] = 404
    with pytest.raises(MeldungFehler) as fehler:
        await async_erledigen(hass, gemeldet, RUECKFRAGE["id"], "Hallo")
    assert fehler.value.grund == "zurueckgenommen"
    assert stand(ablage)["nachrichten"] == [BEHOBEN]

    gegenstelle.anfragen.clear()
    with pytest.raises(MeldungFehler):
        await async_erledigen(hass, gemeldet, RUECKFRAGE["id"], "Hallo")
    assert gegenstelle.anfragen == [], "zu einer unbekannten geht nichts hinaus"


@pytest.mark.parametrize(
    "antwort",
    [
        None, [], {"nachrichten": None}, {"nachrichten": ["x", {"id": "1", "text": "a"}, {"id": 1, "text": None}]},
        ValueError("kein JSON"),
    ],
)
async def test_eine_unbrauchbare_antwort_schadet_nicht(hass, gemeldet, gegenstelle, antwort, nachrichten_ohne_hass):
    gegenstelle.nachrichten = antwort
    await nachrichten_ohne_hass.takt(None)
    assert fuer_fenster(hass, gemeldet)["nachrichten"] == []
    assert nachrichten_ohne_hass.meldungen == {}


async def test_wer_frueher_gemeldet_hat_wird_einmal_gefragt(hass, gemeldet, gegenstelle, ablage, monkeypatch):
    """Frühere Versionen kannten das Häkchen nicht."""
    signale = []
    monkeypatch.setattr(meldung, "async_dispatcher_send", lambda _hass, signal: signale.append(signal))
    del ablage["eta_heating_ws.meldung"]["testeintrag"]["rueckfragen"]
    await async_gemerktes_laden(hass, gemeldet)
    [struktur] = await uebersicht(hass)
    assert (struktur["rueckfragen_offen"], struktur["nachrichten"]) == (True, 0)

    await async_erlauben(hass, gemeldet, False)
    [struktur] = await uebersicht(hass)
    assert (struktur["rueckfragen_offen"], struktur["nachrichten"]) == (False, 0)
    assert gegenstelle.anfragen == [], "nach einem Nein geht nichts hinaus"
    assert signale == [meldung.GEAENDERT]

    assert (await async_erlauben(hass, gemeldet, True))["nachrichten"] == [RUECKFRAGE, BEHOBEN]
    [struktur] = await uebersicht(hass)
    assert (struktur["rueckfragen_offen"], struktur["nachrichten"]) == (False, 2)


async def test_neu_eingerichtet_bleiben_die_nachrichten(hass, gemeldet, ablage):
    await async_nachsehen(hass, gemeldet)
    hass.config_entries.geladen.remove(gemeldet)
    neu = SimpleNamespace(entry_id="neu", unique_id=gemeldet.unique_id, created_at=gemeldet.created_at)
    await async_gemerktes_laden(hass, neu)
    assert fuer_fenster(hass, neu)["nachrichten"] == [RUECKFRAGE, BEHOBEN]


async def test_die_diagnose_nennt_weder_kennung_noch_nachrichten(hass, gemeldet, ablage):
    await async_nachsehen(hass, gemeldet)
    text = str(await async_get_config_entry_diagnostics(hass, gemeldet))
    assert stand(ablage)["kennung"] not in text and "Warmwasser“ oder" not in text


async def test_die_befehle_der_karte(hass, gemeldet, gegenstelle):
    verbindung = als_admin()
    await ruf(hass, nachrichten._ws_nachrichten, verbindung, nachsehen=True)
    await ruf(hass, nachrichten._ws_erledigen, verbindung, nachricht=RUECKFRAGE["id"], text="Ja")
    await ruf(hass, nachrichten._ws_erledigen, verbindung, nachricht=BEHOBEN["id"])
    await ruf(hass, nachrichten._ws_rueckfragen, verbindung, erlaubt=False)
    assert [len(ergebnis["nachrichten"]) for _, ergebnis in verbindung.ergebnisse] == [2, 1, 0, 0]
    assert verbindung.ergebnisse[-1][1]["rueckfragen"] is False
    assert verbindung.fehler == []
    assert [methode for methode, _ in wege(gegenstelle)] == ["GET", "POST", "DELETE"]


@pytest.mark.parametrize("befehl", ["_ws_nachrichten", "_ws_erledigen", "_ws_rueckfragen"])
async def test_nur_administratoren(hass, gemeldet, gegenstelle, befehl):
    with pytest.raises(Unauthorized):
        await ruf(hass, getattr(nachrichten, befehl), als_admin(False), nachsehen=True, nachricht=1, erlaubt=True)
    assert gegenstelle.anfragen == []


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001])
def test_ungueltige_antworten(text):
    with pytest.raises(vol.Invalid):
        nachrichten._ws_erledigen._ws_schema(
            {"id": 1, "type": "eta_heating_ws/nachricht_erledigen", "eintrag": "a", "nachricht": 1, "text": text}
        )


async def test_beim_entladen_hoert_das_nachsehen_auf(hass, anlage, nachrichten_ohne_hass):
    for aufraeumen in anlage._unload_callbacks:
        aufraeumen()
    assert nachrichten_ohne_hass.beendet == 1
