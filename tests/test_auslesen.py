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
from eta_heating_ws.auslesen import GLEICHZEITIG, PAUSEN, Lesestand, async_alles_lesen, menuepunkte
from eta_heating_ws.meldung import MeldungFehler, async_alles_ergaenzen, async_senden, async_vorschau

from .conftest import FIXTURES
from .test_meldung import ANGABE

DURCHGAENGE = len(PAUSEN)


@pytest.fixture(autouse=True)
def ohne_pausen(monkeypatch):
    """Zwischen zwei Durchgängen wartet das Lesen bis zu 20 Sekunden, hier nicht."""
    monkeypatch.setattr(auslesen, "PAUSEN", (0,) * DURCHGAENGE)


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
    """Jede Adresse einmal, in der Reihenfolge des Menüs, keine Zugangsdaten."""
    assert menuepunkte(xmltodict.parse(MENUE)) == [
        "/120/10101/0/0/1", "/120/10101/0/11060/0", "/120/10101/0/0/2", "/120/10101/0/0/3", "/120/10101/0/0/4",
        "/120/10101/0/0/5", "/120/10101/0/0/6", "/120/10101/0/0/7", "/120/10101/0/0/8", "/264/10911/0/0/1",
    ]


@pytest.mark.parametrize("menue", [None, {}, {"eta": {"menu": None}}, {"eta": {"menu": {"fub": {"@uri": "/1/2", "@name": "X"}}}}])
def test_ohne_menue_gibt_es_nichts_zu_lesen(menue):
    assert menuepunkte(menue) == []


AUS_EIN = {"Aus": "949", "Ein": "950"}
MISCHER = {"Halt": "951", "Öffnen": "952", "Schließen": "953"}
ZUSTAND = {"OK": "1000", "Unterbrechung": "1001"}


def zahl(uri=""):
    return {"text": "48,0", "roh": "480", "einheit": "°C", "faktor": "10"}


def zustand(text, offset="950"):
    return {"text": text, "roh": offset, "offset": offset}


class Heizung:
    """Merkt sich, was gelesen wird und wie viel davon gleichzeitig."""

    def __init__(self, werte=None, worte=None, fehler=None, bekannt=None) -> None:
        self.gelesen: list[str] = []
        self.beschrieben: list[str] = []
        self.gleichzeitig = self.hoechstens = 0
        self.werte = werte or {}
        self.worte = worte or {}
        self.fehler = fehler or (lambda uri: None)
        self.beschreibungen = dict(bekannt or {})

    async def async_get_rohwert(self, uri):
        self.gleichzeitig += 1
        self.hoechstens = max(self.hoechstens, self.gleichzeitig)
        await asyncio.sleep(0)
        self.gleichzeitig -= 1
        self.gelesen.append(uri)
        if (fehler := self.fehler(uri)) is not None:
            raise fehler
        return dict(self.werte.get(uri) or zahl())

    async def async_get_beschreibung(self, uri):
        if uri in self.beschreibungen:
            return self.beschreibungen[uri]
        self.beschrieben.append(uri)
        if uri not in self.worte:
            return None
        self.beschreibungen[uri] = {"writable": False, "raw_values": self.worte[uri], "min_roh": None, "max_roh": None}
        return self.beschreibungen[uri]


def menue_aus(*adressen: str) -> dict:
    objekte = "".join(f'<object uri="{uri}" name="Punkt {n}"/>' for n, uri in enumerate(adressen))
    return xmltodict.parse(f'<eta><menu><fub uri="/120/10101" name="HK">{objekte}</fub></menu></eta>')


async def test_jeder_wert_so_wie_die_anlage_ihn_schickt():
    heizung, stand = Heizung(), []
    alles = await async_alles_lesen(heizung, xmltodict.parse(MENUE), True, lambda *s: stand.append(s))
    assert alles["vollstaendig"] is True
    assert list(alles["werte"]) == menuepunkte(xmltodict.parse(MENUE))
    assert alles["werte"]["/120/10101/0/0/1"] == zahl()
    assert heizung.hoechstens <= GLEICHZEITIG
    assert stand[-1] == (10, 10, "")
    assert heizung.beschrieben == [], "zu reinen Zahlen wird nichts nachgefragt, das dauert der Heizung zu lang"


async def test_moegliche_zustaende_werden_je_gruppe_nur_einmal_gelesen():
    """Fühler teilen sich ihre Liste. Eine Pumpe und ein Mischer nicht, trotz derselben Nummer."""
    fuehler = [f"/120/10101/0/{n}/2002" for n in (11060, 11061, 11062)]
    pumpe, zweite, mischer = "/120/10101/0/11124/2001", "/121/10101/0/11124/2001", "/120/10101/0/11125/2001"
    taste, andere = "/120/10101/0/0/12080", "/120/10101/0/0/12125"
    werte = {uri: zustand("OK", "1000") for uri in fuehler}
    werte |= {pumpe: zustand("Aus"), zweite: zustand("Ein"), mischer: zustand("Halt")}
    werte |= {taste: zustand("Ein"), andere: zustand("Aus")}
    worte = {fuehler[0]: ZUSTAND, pumpe: AUS_EIN, mischer: MISCHER, taste: AUS_EIN}
    heizung, stand = Heizung(werte, worte), []

    alles = await async_alles_lesen(heizung, menue_aus(*werte), True, lambda *s: stand.append(s))

    assert sorted(heizung.beschrieben) == sorted([fuehler[0], pumpe, mischer, taste])
    liste = {uri: alles["worte"][wert["worte"]] for uri, wert in alles["werte"].items()}
    assert liste == {**dict.fromkeys(fuehler, ZUSTAND), pumpe: AUS_EIN, zweite: AUS_EIN, mischer: MISCHER, taste: AUS_EIN, andere: AUS_EIN}
    assert len(alles["worte"]) == 3, "gleiche Listen stehen nur einmal da"
    assert stand[-1] == (4, 4, "angaben")


async def test_ein_zustand_ausserhalb_der_liste_bekommt_sie_nicht():
    eins, zwei = "/120/10101/0/0/1", "/120/10101/0/0/2"
    heizung = Heizung({eins: zustand("Aus"), zwei: zustand("Störung")}, {eins: AUS_EIN})
    alles = await async_alles_lesen(heizung, menue_aus(eins, zwei), True, lambda *_: None)
    assert "worte" in alles["werte"][eins] and "worte" not in alles["werte"][zwei]


async def test_was_die_integration_schon_weiss_kommt_ohne_anfrage_dazu():
    """Das sind alle Menüpunkte, die sie stellen kann - mit Grenzen und "schreibbar"."""
    korrektur, taste, andere = "/120/10101/0/0/14937", "/120/10101/0/0/12080", "/120/10101/0/0/12125"
    bekannt = {
        korrektur: {"writable": True, "raw_values": {}, "min_roh": 500.0, "max_roh": 1500.0},
        andere: {"writable": True, "raw_values": AUS_EIN, "min_roh": None, "max_roh": None},
        "/1/2/0/0/3": {"writable": True, "raw_values": {}, "min_roh": 0.0, "max_roh": 1.0},
    }
    heizung = Heizung({taste: zustand("Ein"), andere: zustand("Aus")}, bekannt=bekannt)
    alles = await async_alles_lesen(heizung, menue_aus(korrektur, taste, andere), True, lambda *_: None)
    assert heizung.beschrieben == []
    assert alles["werte"][korrektur] == {**zahl(), "schreibbar": True, "min": 500.0, "max": 1500.0}
    assert alles["werte"][andere]["schreibbar"] is True
    assert alles["werte"][taste]["worte"] == alles["werte"][andere]["worte"]
    assert "schreibbar" not in alles["werte"][taste], "nicht gelesen, also auch nicht behauptet"


async def test_ohne_beschreibungen_wird_auch_nicht_danach_gefragt():
    eins = "/120/10101/0/0/1"
    heizung = Heizung({eins: zustand("Aus")}, {eins: AUS_EIN})
    alles = await async_alles_lesen(heizung, menue_aus(eins), False, lambda *_: None)
    assert heizung.beschrieben == [] and alles["vollstaendig"] is True


def viele_zustaende(anzahl: int) -> dict:
    return {f"/120/10101/0/{n}/2001": zustand("Aus") for n in range(1, anzahl + 1)}


async def test_beschreibungen_haben_ihre_eigene_frist(monkeypatch):
    zeiten = iter(range(0, 10**6))
    monkeypatch.setattr(auslesen, "time", SimpleNamespace(monotonic=lambda: next(zeiten)))
    werte = viele_zustaende(300)
    heizung = Heizung(werte, dict.fromkeys(werte, AUS_EIN))
    alles = await async_alles_lesen(heizung, menue_aus(*werte), True, lambda *_: None)
    assert alles["vollstaendig"] is True, "die Werte sind da"
    assert 0 < len(heizung.beschrieben) < 100


async def test_bleiben_beschreibungen_aus_wird_nicht_weiter_gefragt():
    werte = viele_zustaende(100)
    heizung = Heizung(werte)
    alles = await async_alles_lesen(heizung, menue_aus(*werte), True, lambda *_: None)
    assert alles["vollstaendig"] is True
    assert len(heizung.beschrieben) < auslesen.STUMM + GLEICHZEITIG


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
    heizung = Heizung()
    heizung.fehler = lambda uri: ETAApiError("weg") if len(heizung.gelesen) > 50 else None
    alles = await async_alles_lesen(heizung, grosses_menue(1000), True, lambda *_: None)
    assert (alles["vollstaendig"], alles["grund"]) == (False, "heizung")
    assert len(alles["werte"]) == 50, "was gelesen ist, bleibt"
    assert len(heizung.gelesen) < 50 + DURCHGAENGE * (auslesen.AUSFAELLE + GLEICHZEITIG) + 2


async def test_einzelne_ausfaelle_beenden_das_lesen_nicht():
    """Die Heizung ist da, nur einzelne Menüpunkte liefern nie etwas. Die übrigen sind vollständig, samt Zuständen."""
    taste = "/120/10101/0/0/3"
    heizung = Heizung({taste: zustand("Aus")}, {taste: AUS_EIN}, lambda uri: ETAApiError("weg") if uri.endswith("5") else None)
    alles = await async_alles_lesen(heizung, grosses_menue(300), True, lambda *_: None)
    assert (len(alles["werte"]), alles["vollstaendig"], alles["grund"]) == (270, False, "punkte")
    assert alles["worte"] == [AUS_EIN]


async def test_was_beim_ersten_mal_ausfaellt_wird_noch_einmal_versucht():
    versuche: dict[str, int] = {}

    def fehler(uri):
        versuche[uri] = versuche.get(uri, 0) + 1
        return ETAApiError("kurz weg") if uri.endswith("5") and versuche[uri] < 3 else None

    alles = await async_alles_lesen(Heizung(fehler=fehler), grosses_menue(50), True, lambda *_: None)
    assert (len(alles["werte"]), alles["vollstaendig"]) == (50, True) and "grund" not in alles
    assert list(alles["werte"]) == menuepunkte(grosses_menue(50)), "in der Reihenfolge des Menüs"
    assert {uri: n for uri, n in versuche.items() if n > 1} == {f"/120/10101/0/0/{n}": 3 for n in (5, 15, 25, 35, 45)}


async def test_eine_kurze_unterbrechung_kostet_nichts():
    """Die Heizung ist mitten im Lesen für einige Anfragen weg und kommt wieder."""
    heizung, stand = Heizung(), []
    heizung.fehler = lambda uri: ETAApiError("weg") if 100 < len(heizung.gelesen) <= 110 else None
    alles = await async_alles_lesen(heizung, grosses_menue(300), True, lambda *s: stand.append(s))
    assert (len(alles["werte"]), alles["vollstaendig"]) == (300, True)
    assert [s[0] for s in stand] == list(range(1, 301)), "gezählt wird jeder Menüpunkt einmal"


async def test_vor_einem_weiteren_durchgang_wird_gewartet(monkeypatch):
    pausen: list[float] = []

    async def schlafen(sekunden):
        if sekunden:
            pausen.append(sekunden)

    monkeypatch.setattr(auslesen, "PAUSEN", PAUSEN)
    monkeypatch.setattr(auslesen, "asyncio", SimpleNamespace(sleep=schlafen, gather=asyncio.gather))
    stand: list[tuple] = []
    alles = await async_alles_lesen(Heizung(fehler=lambda uri: ETAApiError("weg")), grosses_menue(50), True, lambda *s: stand.append(s))
    assert alles == {"werte": {}, "worte": [], "vollstaendig": False, "grund": "heizung"}
    assert pausen == [p for p in PAUSEN if p] and stand == [(0, 50, "wartet")] * len(pausen)


async def test_ein_neuer_versuch_liest_nur_den_rest():
    menue, stand = grosses_menue(200), Lesestand()
    erste = Heizung()
    erste.fehler = lambda uri: ETAApiError("weg") if len(erste.gelesen) > 80 else None
    halb = await async_alles_lesen(erste, menue, False, lambda *_: None, stand)
    zweite, fortschritt = Heizung(), []
    ganz = await async_alles_lesen(zweite, menue, False, lambda *s: fortschritt.append(s), stand)
    assert len(halb["werte"]) == 80 and halb["vollstaendig"] is False
    assert len(ganz["werte"]) == 200 and ganz["vollstaendig"] is True
    assert len(zweite.gelesen) == 120 and not set(zweite.gelesen) & set(halb["werte"])
    assert fortschritt[0] == (81, 200, ""), "der Fortschritt beginnt dort, wo er stand"


async def test_nach_der_frist_ist_schluss(monkeypatch):
    zeiten = iter(range(0, 100000, 10))
    monkeypatch.setattr(auslesen, "time", SimpleNamespace(monotonic=lambda: next(zeiten)))
    alles = await async_alles_lesen(Heizung(), grosses_menue(1000), False, lambda *_: None)
    assert 0 < len(alles["werte"]) < 100 and (alles["vollstaendig"], alles["grund"]) == (False, "frist")


async def test_der_rohwert_kommt_so_wie_die_anlage_ihn_schickt(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    hass.session.werte["/1"] = {"value": "0", "str_value": "xxx", "unit": ""}
    hass.session.werte["/2"] = {"value": "423", "str_value": "42,3", "unit": "°C", "scale": "10"}
    assert (await client.async_get_rohwert("/1"))["text"] == "xxx"
    assert (await client.async_get_rohwert("/1"))["roh"] == "0", "kein Messwert, aber eine Null dahinter"
    assert {"text": "42,3", "roh": "423", "einheit": "°C", "faktor": "10"}.items() <= (await client.async_get_rohwert("/2")).items()


async def test_die_vorschau_waechst_um_alle_werte_und_genau_die_wird_gesendet(hass, anlage, gegenstelle):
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


async def test_das_menue_wird_nur_einmal_geholt(hass, anlage, monkeypatch):
    """Antwortete die Heizung beim zweiten Mal nicht, blieb die Meldung früher unbemerkt kurz."""
    client, geholt = anlage.runtime_data.client, []
    holen = client.async_get_menu

    async def zaehlen():
        geholt.append(1)
        return await holen()

    monkeypatch.setattr(client, "async_get_menu", zaehlen)
    kurz = await async_vorschau(hass, anlage)
    ganz = await async_alles_ergaenzen(hass, anlage, kurz["nummer"], lambda *_: None)
    assert ganz["inhalt"]["data"]["alle_werte"]["vollstaendig"] is True and geholt == [1]


async def test_bleibt_etwas_aus_steht_der_grund_dabei_und_ein_neuer_versuch_ergaenzt_es(hass, anlage, gegenstelle, monkeypatch):
    client = anlage.runtime_data.client
    lesen, gelesen = client.async_get_rohwert, []

    async def nach_zwanzig_ist_schluss(uri):
        if len(gelesen) >= 20:
            raise ETAApiError("weg")
        gelesen.append(uri)
        return await lesen(uri)

    kurz = await async_vorschau(hass, anlage)
    monkeypatch.setattr(client, "async_get_rohwert", nach_zwanzig_ist_schluss)
    teil = await async_alles_ergaenzen(hass, anlage, kurz["nummer"], lambda *_: None)
    alles = teil["inhalt"]["data"]["alle_werte"]
    assert (len(alles["werte"]), alles["vollstaendig"], alles["grund"]) == (20, False, "heizung")
    with pytest.raises(MeldungFehler) as fehler:
        await async_senden(hass, anlage, teil["nummer"], ANGABE)
    assert fehler.value.grund == "nicht_ausgelesen" and gegenstelle.anfragen == []

    monkeypatch.setattr(client, "async_get_rohwert", lesen)
    ganz = await async_alles_ergaenzen(hass, anlage, teil["nummer"], lambda *_: None)
    alles = ganz["inhalt"]["data"]["alle_werte"]
    assert alles["vollstaendig"] is True and "grund" not in alles and set(gelesen) <= set(alles["werte"])
    await async_senden(hass, anlage, ganz["nummer"], ANGABE)
    assert gegenstelle.anfragen[0].inhalt["data"]["alle_werte"] == json.loads(json.dumps(alles))


async def test_eine_neue_vorschau_laesst_das_alte_lesen_nicht_mehr_gelten(hass, anlage):
    """Öffnet jemand das Fenster woanders noch einmal, gilt nur dessen Fassung."""
    kurz = await async_vorschau(hass, anlage)
    lesen = asyncio.create_task(async_alles_ergaenzen(hass, anlage, kurz["nummer"], lambda *_: None))
    await asyncio.sleep(0)
    neu = await async_vorschau(hass, anlage)
    with pytest.raises(MeldungFehler) as fehler:
        await lesen
    assert fehler.value.grund == "veraltet"
    assert hass.data[meldung.VORSCHAU][anlage.entry_id].nummer == neu["nummer"]


async def test_ohne_gueltige_vorschau_wird_nicht_gelesen(hass, anlage):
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
def hintergrund(anlage):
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


async def test_die_karte_sieht_den_fortschritt_und_bekommt_am_ende_die_ganze_fassung(hass, anlage, hintergrund):
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    verbindung = lesen_anfordern(hass, anlage.entry_id, nummer)
    await asyncio.gather(*hintergrund)

    assert verbindung.ergebnisse == [5]
    *stand, ende = verbindung.ereignisse
    assert stand and all(set(x) - {"angaben"} == {"gelesen", "gesamt"} for x in stand)
    assert [x for x in stand if x.get("angaben")][-1]["gelesen"] == stand[-1]["gesamt"], "zuletzt die Beschreibungen"
    assert len(stand) < 20, "nicht für jeden Wert eine Nachricht"
    assert set(ende) == {"nummer", "inhalt"}
    assert hass.data[meldung.LESEN] == {}


async def test_schliesst_jemand_das_fenster_endet_das_lesen(hass, anlage, hintergrund):
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    verbindung = lesen_anfordern(hass, anlage.entry_id, nummer)
    await asyncio.sleep(0)
    verbindung.subscriptions[5]()
    ergebnis = await asyncio.gather(*hintergrund, return_exceptions=True)
    assert isinstance(ergebnis[0], asyncio.CancelledError)
    assert hass.data[meldung.VORSCHAU][anlage.entry_id].nummer == nummer

    fortgesetzt = lesen_anfordern(hass, anlage.entry_id, nummer)
    await hintergrund[-1]
    assert fortgesetzt.ereignisse[-1]["inhalt"]["data"]["alle_werte"]["vollstaendig"] is True, "nach dem Verbinden geht es weiter"


async def test_ein_neues_lesen_beendet_das_alte(hass, anlage, hintergrund):
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    erste = lesen_anfordern(hass, anlage.entry_id, nummer, 5)
    zweite = lesen_anfordern(hass, anlage.entry_id, nummer, 6)
    ergebnis = await asyncio.gather(*hintergrund, return_exceptions=True)
    assert isinstance(ergebnis[0], asyncio.CancelledError) and ergebnis[1] is None
    assert "inhalt" in zweite.ereignisse[-1]
    assert erste.ereignisse[-1] == {"fehler": "veraltet"}, "sein Fenster wartet nicht ewig"


async def test_fehler_kommen_als_ereignis(hass, anlage, hintergrund):
    verbindung = lesen_anfordern(hass, anlage.entry_id, "erfunden")
    await asyncio.gather(*hintergrund)
    assert verbindung.ereignisse == [{"fehler": "veraltet"}]
    with pytest.raises(Unauthorized):
        meldung._ws_lesen(hass, Aufrufer(SimpleNamespace(is_admin=False)), {"id": 1, "eintrag": anlage.entry_id, "nummer": "x"})
    fremd = lesen_anfordern(hass, "gibt es nicht", "x")
    assert fremd.fehler == ["nicht_gefunden"] and fremd.subscriptions == {}


async def test_auch_ein_unerwarteter_fehler_kommt_an(hass, anlage, hintergrund, monkeypatch, caplog):
    """Sonst wartete das Fenster ewig."""
    async def kaputt(*_):
        raise ValueError("unvorhergesehen")

    nummer = (await async_vorschau(hass, anlage))["nummer"]
    monkeypatch.setattr(meldung, "async_alles_lesen", kaputt)
    verbindung = lesen_anfordern(hass, anlage.entry_id, nummer)
    await asyncio.gather(*hintergrund)
    assert verbindung.ereignisse == [{"fehler": "unerwartet"}] and "unvorhergesehen" in caplog.text


async def test_die_karte_erfaehrt_dass_die_heizung_nicht_antwortet(hass, anlage, hintergrund, monkeypatch):
    nummer = (await async_vorschau(hass, anlage))["nummer"]
    monkeypatch.setattr(auslesen, "PAUSEN", (0, 0.001))

    async def weg(_uri):
        raise ETAApiError("weg")

    monkeypatch.setattr(anlage.runtime_data.client, "async_get_rohwert", weg)
    verbindung = lesen_anfordern(hass, anlage.entry_id, nummer)
    await asyncio.gather(*hintergrund)
    wartet, ende = verbindung.ereignisse
    assert wartet["wartet"] is True and wartet["gelesen"] == 0 and wartet["gesamt"] > 100
    assert ende["inhalt"]["data"]["alle_werte"]["grund"] == "heizung"


async def test_an_einer_echten_anlage_bleiben_wenige_beschreibungen():
    """Der größte bekannte Menübaum, jeder Zustand mit einer der üblichen Listen."""
    menue = xmltodict.parse((FIXTURES / "menu_epe.xml").read_text(encoding="utf-8"))
    werte = {}
    for uri in menuepunkte(menue):
        ende = uri.rsplit("/", 1)[1]
        werte[uri] = zustand("OK", "1000") if ende == "2002" else zustand("Aus") if ende == "2001" else zahl()
    heizung = Heizung(werte, {uri: ZUSTAND if uri.endswith("2002") else AUS_EIN for uri in werte})
    alles = await async_alles_lesen(heizung, menue, True, lambda *_: None)
    assert len(alles["werte"]) > 1000
    assert len(heizung.beschrieben) < 60
    assert len(json.dumps(alles, ensure_ascii=False).encode()) < meldung.HOECHSTENS_BYTES / 2


async def test_eine_gelesene_beschreibung_wird_nicht_noch_einmal_geholt(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uri = "/264/10201/0/0/12790"
    erste = await client.async_get_beschreibung(uri)
    hass.session.varinfo_unterstuetzt = False
    assert await client.async_get_beschreibung(uri) == erste and erste["writable"] is True
    assert await client.async_get_varinfo(uri) is None, "wo es darauf ankommt, wird neu gelesen"
