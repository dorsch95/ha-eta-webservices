"""Das vollständige Auslesen für "Anlage melden", siehe auslesen.py: nur lesen, alles, schonend."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
import xmltodict
from homeassistant.exceptions import Unauthorized

from eta_heating_ws import auslesen, meldung
from eta_heating_ws.api import ETAApiClient, ETAApiError, ETANotFoundError
from eta_heating_ws.auslesen import GLEICHZEITIG, async_alles_lesen, menuepunkte
from eta_heating_ws.meldung import MeldungFehler, async_alles_ergaenzen, async_senden, async_vorschau

from .conftest import FIXTURES
from .test_meldung import ANGABE, ablage, anlage, gegenstelle  # noqa: F401

MENUE = """<eta version="1.0"><menu uri="/user/menu">
<fub uri="/120/10101" name="HK">
  <object uri="/120/10101/0/0/1" name="Heizkreis">
    <object uri="/120/10101/0/11060/0" name="Vorlauf"/>
    <object uri="/120/10101/0/0/2" name="Urlaub"><object uri="/120/10101/0/0/3" name="Beginn"/></object>
    <object uri="/120/10101/0/0/4" name="Heizzeiten">
      <object uri="/120/10101/0/0/5" name="Montag"><object uri="/120/10101/0/0/6" name="Zeitfenster 1"/></object>
      <object uri="/120/10101/0/0/7" name="Dienstag"><object uri="/120/10101/0/0/8" name="Zeitfenster 1"/></object>
    </object>
    <object uri="/120/10101/0/11060/0" name="Vorlauf"/>
    <object uri="/120/10101/0/0/9" name="Passwort"><object uri="/120/10101/0/0/10" name="Neu"/></object>
  </object>
</fub>
<fub uri="/264/10911" name="Diagnose"><object uri="/264/10911/0/0/1" name="Bus"/></fub>
</menu></eta>"""


def test_gelesen_wird_das_ganze_menue_auch_urlaub_und_diagnose():
    punkte = menuepunkte(xmltodict.parse(MENUE))
    kurz = {uri.rsplit("/", 2)[-1] if "/0/0/" in uri else "vorlauf": mit for uri, mit in punkte.items() if "/120/" in uri}
    assert kurz == {
        "1": True, "vorlauf": True, "2": True, "3": True, "4": True, "5": True, "6": True, "7": False, "8": False,
    }, "jede Adresse einmal, Dienstag ohne Beschreibung, keine Zugangsdaten"
    assert punkte["/264/10911/0/0/1"] is True


@pytest.mark.parametrize("menue", [None, {}, {"eta": {"menu": None}}, {"eta": {"menu": {"fub": {"@uri": "/1/2", "@name": "X"}}}}])
def test_ohne_menue_gibt_es_nichts_zu_lesen(menue):
    assert menuepunkte(menue) == {}


class Heizung:
    """Merkt sich, was gelesen wird und wie viel davon gleichzeitig."""

    def __init__(self, worte=None, fehler=None) -> None:
        self.gelesen: list[str] = []
        self.beschrieben: list[str] = []
        self.gleichzeitig = self.hoechstens = 0
        self.worte = worte or {}
        self.fehler = fehler or (lambda uri: None)

    async def async_get_rohwert(self, uri):
        self.gleichzeitig += 1
        self.hoechstens = max(self.hoechstens, self.gleichzeitig)
        await asyncio.sleep(0)
        self.gleichzeitig -= 1
        self.gelesen.append(uri)
        if (fehler := self.fehler(uri)) is not None:
            raise fehler
        return {"text": "48,0", "roh": "480", "einheit": "°C", "faktor": "10"}

    async def async_get_varinfo(self, uri):
        self.beschrieben.append(uri)
        return {"writable": uri.endswith("/6"), "raw_values": self.worte.get(uri, {}), "min_roh": None, "max_roh": 900.0}


async def test_jeder_wert_mit_einheit_worten_und_grenzen(hass):
    aus_ein = {"Aus": "949", "Ein": "950"}
    heizung = Heizung(worte={"/120/10101/0/0/1": aus_ein, "/120/10101/0/0/4": dict(aus_ein)})
    stand: list = []

    alles = await async_alles_lesen(heizung, xmltodict.parse(MENUE), True, lambda *s: stand.append(s))

    assert alles["vollstaendig"] is True
    assert list(alles["werte"]) == list(menuepunkte(xmltodict.parse(MENUE)))
    assert alles["worte"] == [aus_ein], "dieselbe Liste steht nur einmal da"
    assert alles["werte"]["/120/10101/0/0/1"] == {
        "text": "48,0", "roh": "480", "einheit": "°C", "faktor": "10", "worte": 0, "max": 900.0,
    }
    assert alles["werte"]["/120/10101/0/0/6"]["schreibbar"] is True
    assert "/120/10101/0/0/8" in heizung.gelesen and "/120/10101/0/0/8" not in heizung.beschrieben
    assert heizung.hoechstens <= GLEICHZEITIG
    assert stand[-1] == (len(alles["werte"]), len(alles["werte"]))


async def test_ohne_beschreibungen_wird_auch_nicht_danach_gefragt():
    heizung = Heizung()
    await async_alles_lesen(heizung, xmltodict.parse(MENUE), False, lambda *_: None)
    assert heizung.beschrieben == []


async def test_ueberschriften_ohne_wert_fehlen_und_zaehlen_als_gelesen():
    heizung = Heizung(fehler=lambda uri: ETANotFoundError("404") if uri.endswith("/1") else None)
    alles = await async_alles_lesen(heizung, xmltodict.parse(MENUE), True, lambda *_: None)
    assert alles["vollstaendig"] is True
    assert "/120/10101/0/0/1" not in alles["werte"]


def grosses_menue(anzahl: int) -> dict:
    objekte = "".join(f'<object uri="/120/10101/0/0/{i}" name="Wert {i}"/>' for i in range(anzahl))
    return xmltodict.parse(f'<eta><menu><fub uri="/120/10101" name="HK">{objekte}</fub></menu></eta>')


async def test_antwortet_die_heizung_nicht_mehr_endet_das_lesen():
    """Sonst liefe jede der tausend Anfragen in die Zeitüberschreitung."""
    heizung = Heizung(fehler=lambda uri: ETAApiError("weg") if int(uri.rsplit("/", 1)[1]) >= 50 else None)
    alles = await async_alles_lesen(heizung, grosses_menue(1000), True, lambda *_: None)
    assert alles["vollstaendig"] is False
    assert len(alles["werte"]) == 50, "was gelesen ist, bleibt"
    assert len(heizung.gelesen) < 50 + auslesen.AUSFAELLE + GLEICHZEITIG


async def test_einzelne_ausfaelle_beenden_das_lesen_nicht():
    heizung = Heizung(fehler=lambda uri: ETAApiError("kurz weg") if uri.endswith("5") else None)
    alles = await async_alles_lesen(heizung, grosses_menue(300), True, lambda *_: None)
    assert (len(alles["werte"]), alles["vollstaendig"]) == (270, False)


async def test_nach_der_frist_ist_schluss(monkeypatch):
    zeiten = iter(range(0, 100000, 10))
    monkeypatch.setattr(auslesen, "time", SimpleNamespace(monotonic=lambda: next(zeiten)))
    alles = await async_alles_lesen(Heizung(), grosses_menue(1000), False, lambda *_: None)
    assert 0 < len(alles["werte"]) < 100 and alles["vollstaendig"] is False


async def test_der_rohwert_kommt_so_wie_die_anlage_ihn_schickt(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    hass.session.werte["/1"] = {"value": "0", "str_value": "xxx", "unit": ""}
    hass.session.werte["/2"] = {"value": "423", "str_value": "42,3", "unit": "°C", "scale": "10"}
    assert (await client.async_get_rohwert("/1"))["text"] == "xxx"
    assert (await client.async_get_rohwert("/1"))["roh"] == "0", "kein Messwert, aber eine Null dahinter"
    assert {"text": "42,3", "roh": "423", "einheit": "°C", "faktor": "10"}.items() <= (await client.async_get_rohwert("/2")).items()


async def test_die_vorschau_waechst_um_alle_werte_und_genau_die_wird_gesendet(hass, anlage, gegenstelle):  # noqa: F811
    kurz = await async_vorschau(hass, anlage)
    ganz = await async_alles_ergaenzen(hass, anlage, kurz["nummer"], lambda *_: None)

    assert ganz["nummer"] != kurz["nummer"]
    alles = ganz["inhalt"]["data"]["alle_werte"]
    assert alles["vollstaendig"] and len(alles["werte"]) > 100
    assert {k: v for k, v in ganz["inhalt"]["data"].items() if k != "alle_werte"} == kurz["inhalt"]["data"]
    with pytest.raises(MeldungFehler):
        await async_senden(hass, anlage, kurz["nummer"], ANGABE)
    await async_senden(hass, anlage, ganz["nummer"], ANGABE)
    assert gegenstelle.anfragen[0].inhalt["data"]["alle_werte"] == json.loads(json.dumps(alles))
    assert hass.session.gesetzte_werte == [], "gelesen, nicht geschrieben"


async def test_ohne_gueltige_vorschau_wird_nicht_gelesen(hass, anlage):  # noqa: F811
    with pytest.raises(MeldungFehler) as fehler:
        await async_alles_ergaenzen(hass, anlage, "erfunden", lambda *_: None)
    assert fehler.value.grund == "veraltet"


class Aufrufer:
    """Eine Websocket-Verbindung, die Ereignisse sammelt."""

    def __init__(self, user) -> None:
        self.user = user
        self.ereignisse: list[dict] = []
        self.fehler: list = []
        self.ergebnisse: list = []
        self.subscriptions: dict = {}

    def send_result(self, id_, ergebnis=None):
        self.ergebnisse.append(id_)

    def send_error(self, id_, code, text):
        self.fehler.append(code)

    def send_message(self, nachricht):
        self.ereignisse.append(nachricht["event"])


@pytest.fixture
def hintergrund(anlage):  # noqa: F811
    """Aufgaben der Anlage laufen wie in Home Assistant nebenher."""
    aufgaben: list[asyncio.Task] = []

    def anlegen(_hass, ziel, _name, eager_start=True):
        aufgabe = asyncio.get_running_loop().create_task(ziel)
        aufgaben.append(aufgabe)
        return aufgabe

    anlage.async_create_background_task = anlegen
    return aufgaben


def lesen_anfordern(hass, eintrag, nummer, id_=5):
    verbindung = Aufrufer(SimpleNamespace(is_admin=True))
    meldung._ws_lesen(hass, verbindung, {"id": id_, "type": "eta_heating_ws/meldung_lesen", "eintrag": eintrag, "nummer": nummer})
    return verbindung


async def test_die_karte_sieht_den_fortschritt_und_bekommt_am_ende_die_ganze_fassung(hass, anlage, hintergrund):  # noqa: F811
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    verbindung = lesen_anfordern(hass, anlage.entry_id, nummer)
    await asyncio.gather(*hintergrund)

    assert verbindung.ergebnisse == [5]
    *stand, ende = verbindung.ereignisse
    assert stand and all(set(x) == {"gelesen", "gesamt"} for x in stand)
    assert len(stand) < 20, "nicht für jeden Wert eine Nachricht"
    assert set(ende) == {"nummer", "inhalt"}
    assert hass.data[meldung.LESEN] == {}


async def test_schliesst_jemand_das_fenster_endet_das_lesen(hass, anlage, hintergrund):  # noqa: F811
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    verbindung = lesen_anfordern(hass, anlage.entry_id, nummer)
    await asyncio.sleep(0)
    verbindung.subscriptions[5]()
    ergebnis = await asyncio.gather(*hintergrund, return_exceptions=True)
    assert isinstance(ergebnis[0], asyncio.CancelledError)
    assert hass.data[meldung.VORSCHAU][anlage.entry_id][0] == nummer, "die kurze Fassung gilt weiter"


async def test_ein_neues_lesen_beendet_das_alte(hass, anlage, hintergrund):  # noqa: F811
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    erste = lesen_anfordern(hass, anlage.entry_id, nummer, 5)
    zweite = lesen_anfordern(hass, anlage.entry_id, nummer, 6)
    ergebnis = await asyncio.gather(*hintergrund, return_exceptions=True)
    assert isinstance(ergebnis[0], asyncio.CancelledError) and ergebnis[1] is None
    assert "inhalt" in zweite.ereignisse[-1]
    assert erste.ereignisse[-1] == {"fehler": "veraltet"}, "sein Fenster wartet nicht ewig"


async def test_fehler_kommen_als_ereignis(hass, anlage, hintergrund):  # noqa: F811
    verbindung = lesen_anfordern(hass, anlage.entry_id, "erfunden")
    await asyncio.gather(*hintergrund)
    assert verbindung.ereignisse == [{"fehler": "veraltet"}]
    with pytest.raises(Unauthorized):
        meldung._ws_lesen(hass, Aufrufer(SimpleNamespace(is_admin=False)), {"id": 1, "eintrag": anlage.entry_id, "nummer": "x"})
    fremd = lesen_anfordern(hass, "gibt es nicht", "x")
    assert fremd.fehler == ["nicht_gefunden"] and fremd.subscriptions == {}


async def test_eine_grosse_anlage_passt_in_eine_meldung():
    """Der größte bekannte Menübaum mit langen Zustandslisten bleibt weit unter der Grenze."""
    menue = xmltodict.parse((FIXTURES / "menu_epe.xml").read_text(encoding="utf-8"))
    worte = {uri: {f"Zustand {i} an {n % 40}": str(i) for i in range(30)} for n, uri in enumerate(menuepunkte(menue))}
    alles = await async_alles_lesen(Heizung(worte=worte), menue, True, lambda *_: None)
    assert len(alles["worte"]) == 40
    assert len(json.dumps(alles, ensure_ascii=False).encode()) < meldung.HOECHSTENS_BYTES / 2
