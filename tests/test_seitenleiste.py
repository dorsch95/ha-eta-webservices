"""Der Eintrag "ETA" in der Seitenleiste von Home Assistant, siehe seitenleiste.py.

An- und abgemeldet wird hier mit den echten Funktionen der Oberfläche von
Home Assistant, nur ohne laufenden Server.
"""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange

from eta_heating_ws import config_flow as modul
from eta_heating_ws import seitenleiste
from eta_heating_ws.const import (
    CONF_SEITENLEISTE,
    DEFAULT_SEITENLEISTE,
    DOMAIN,
    SEITENLEISTE_ADMIN,
    SEITENLEISTE_ALLE,
    SEITENLEISTE_AUS,
    SEITENLEISTE_WAHL,
)
from eta_heating_ws.seitenleiste import (
    SEITE_ELEMENT,
    SEITE_PFAD,
    seitenleiste_abgleichen,
    seitenleiste_gewaehlt,
)
from eta_heating_ws.uebersicht import karte_adresse
from eta_heating_ws.zeitprogramm import OBERFLAECHE


def heizung(kennung: str, wahl: str | None = None, disabled_by=None):
    return SimpleNamespace(
        entry_id=kennung,
        data={},
        options={} if wahl is None else {CONF_SEITENLEISTE: wahl},
        disabled_by=disabled_by,
    )


class Oberflaeche:
    """So viel Home Assistant, wie das Anmelden einer Seite braucht. meldungen zählt, wie oft die Seitenleiste neu geladen wird."""

    def __init__(self, *heizungen, frontend: bool = True) -> None:
        self.heizungen = list(heizungen)
        self.config = SimpleNamespace(components={"frontend"} if frontend else set())
        self.config_entries = SimpleNamespace(async_entries=lambda domain: list(self.heizungen))
        self.data: dict = {}
        self.meldungen: list[str] = []
        self.bus = SimpleNamespace(async_fire=lambda ereignis, *_, **__: self.meldungen.append(ereignis))
        self.bus.async_fire_internal = self.bus.async_fire

    def verify_event_loop_thread(self, was: str) -> None:
        """Hier läuft alles in einem Faden."""

    @property
    def seite(self):
        return self.data.get(DATA_PANELS, {}).get(SEITE_PFAD)


def test_ab_werk_sehen_ihn_nur_administratoren():
    """Ein Update stellt die Bedienung der Heizung niemandem hin, der bisher nichts davon sah."""
    assert DEFAULT_SEITENLEISTE == SEITENLEISTE_ADMIN
    assert seitenleiste_gewaehlt({}) == SEITENLEISTE_ADMIN
    assert seitenleiste_gewaehlt({CONF_SEITENLEISTE: "unsinn"}) == SEITENLEISTE_ADMIN
    for wahl in SEITENLEISTE_WAHL:
        assert seitenleiste_gewaehlt({CONF_SEITENLEISTE: wahl}) == wahl

    hass = Oberflaeche(heizung("a"))
    seitenleiste_abgleichen(hass)

    assert hass.seite.sidebar_title == "ETA"
    assert hass.seite.sidebar_icon == "mdi:fire"
    assert hass.seite.require_admin is True
    assert hass.seite.config["anlagen"] == [{"eintrag": "a", "nur_admin": True}]


def test_die_seite_kommt_aus_der_datei_der_karte():
    """Dieselbe Adresse wie die Karte - sonst lüde der Browser die Datei zweimal."""
    hass = Oberflaeche(heizung("a"))
    seitenleiste_abgleichen(hass)
    seite = hass.seite.config["_panel_custom"]

    assert hass.seite.component_name == "custom"
    assert seite["name"] == SEITE_ELEMENT
    assert seite["module_url"] == karte_adresse()
    assert f'const SEITE = "{SEITE_ELEMENT}";' in (OBERFLAECHE / "eta-uebersicht-karte.js").read_text(
        encoding="utf-8"
    )


def test_die_adresse_kommt_niemandem_in_die_quere():
    """Dashboards tragen immer einen Bindestrich, unter dem Namen der Integration liegen ihre Dateien."""
    assert "-" not in SEITE_PFAD
    assert SEITE_PFAD != DOMAIN


def test_ohne_oberflaeche_geschieht_nichts():
    hass = Oberflaeche(heizung("a"), frontend=False)
    seitenleiste_abgleichen(hass)

    assert hass.data == {}


def test_unveraendert_wird_nichts_neu_gemeldet():
    """Jedes Speichern unter Konfigurieren richtet neu ein - die offene Seite bleibt dabei stehen."""
    hass = Oberflaeche(heizung("a"))
    seitenleiste_abgleichen(hass)
    seitenleiste_abgleichen(hass)

    assert len(hass.meldungen) == 1


def test_eine_andere_wahl_gilt_sofort():
    hass = Oberflaeche(heizung("a"))
    seitenleiste_abgleichen(hass)

    hass.heizungen = [heizung("a", SEITENLEISTE_ALLE)]
    seitenleiste_abgleichen(hass)
    assert hass.seite.require_admin is False

    hass.heizungen = [heizung("a", SEITENLEISTE_AUS)]
    seitenleiste_abgleichen(hass)
    assert hass.seite is None

    hass.heizungen = [heizung("a", SEITENLEISTE_ADMIN)]
    seitenleiste_abgleichen(hass)
    assert hass.seite.require_admin is True


def test_abgeschaltet_wird_auch_nichts_entfernt():
    hass = Oberflaeche(heizung("a", SEITENLEISTE_AUS))
    seitenleiste_abgleichen(hass)

    assert hass.meldungen == []


def test_mehrere_heizungen_teilen_sich_einen_eintrag():
    """Alle sehen ihn, sobald eine Heizung für alle freigegeben ist. Die andere lässt die Seite dann weg."""
    hass = Oberflaeche(
        heizung("a", SEITENLEISTE_ALLE), heizung("b"), heizung("c", SEITENLEISTE_AUS)
    )
    seitenleiste_abgleichen(hass)

    assert hass.seite.require_admin is False
    assert hass.seite.config["anlagen"] == [
        {"eintrag": "a", "nur_admin": False},
        {"eintrag": "b", "nur_admin": True},
    ]


def test_deaktiviert_oder_entfernt_verschwindet_er():
    hass = Oberflaeche(heizung("a"), heizung("b"))
    seitenleiste_abgleichen(hass)

    hass.heizungen = [heizung("a", disabled_by="user"), heizung("b")]
    seitenleiste_abgleichen(hass)
    assert [anlage["eintrag"] for anlage in hass.seite.config["anlagen"]] == ["b"]

    hass.heizungen = [heizung("a", disabled_by="user")]
    seitenleiste_abgleichen(hass)
    assert hass.seite is None


def test_eine_fremde_seite_bleibt_unberuehrt(caplog):
    hass = Oberflaeche(heizung("a"))
    fremd = object()
    hass.data[DATA_PANELS] = {SEITE_PFAD: fremd}

    seitenleiste_abgleichen(hass)
    hass.heizungen = []
    seitenleiste_abgleichen(hass)

    assert hass.seite is fremd
    assert hass.meldungen == []
    assert "schon belegt" in caplog.text


def test_jede_aenderung_an_einer_heizung_kommt_an(monkeypatch):
    """Auch das Deaktivieren, während die Heizung nicht antwortet - dann wird die Integration selbst nicht mehr gerufen."""
    zuhoerer = {}
    monkeypatch.setattr(
        seitenleiste, "async_dispatcher_connect", lambda hass, zeichen, ruf: zuhoerer.update({zeichen: ruf})
    )
    hass = Oberflaeche(heizung("a"))
    seitenleiste.async_seitenleiste_anmelden(hass)
    assert hass.seite is not None

    melden = zuhoerer[SIGNAL_CONFIG_ENTRY_CHANGED]
    hass.heizungen = [heizung("a", disabled_by="user")]
    melden(ConfigEntryChange.UPDATED, SimpleNamespace(domain="andere"))
    assert hass.seite is not None

    melden(ConfigEntryChange.UPDATED, SimpleNamespace(domain=DOMAIN))
    assert hass.seite is None


async def test_die_wahl_steht_unter_konfigurieren(monkeypatch):
    """Gefragt wird mit dem, was gilt. Gespeichert wird nur diese Wahl, alles andere bleibt."""
    flow = modul.ETAOptionsFlow()
    bisher = {"scan_interval": 45, "lieferungen": [{"datum": "2026-11-15", "menge": 4000.0}]}
    eintrag = SimpleNamespace(options=bisher, data={"host": "192.0.2.10"})
    monkeypatch.setattr(modul.ETAOptionsFlow, "config_entry", property(lambda self: eintrag))
    monkeypatch.setattr(modul.ETAOptionsFlow, "_current", property(lambda self: {**eintrag.data, **bisher}))

    schritt = await flow.async_step_seitenleiste()
    (feld, wahl), = schritt["data_schema"].schema.items()
    assert (str(feld), feld.default()) == (CONF_SEITENLEISTE, SEITENLEISTE_ADMIN)
    assert wahl.config["options"] == list(SEITENLEISTE_WAHL)

    monkeypatch.setattr(
        modul.ETAOptionsFlow, "async_create_entry", lambda self, **angaben: angaben
    )
    fertig = await flow.async_step_seitenleiste({CONF_SEITENLEISTE: SEITENLEISTE_AUS})
    assert fertig["data"] == {**bisher, CONF_SEITENLEISTE: SEITENLEISTE_AUS}
