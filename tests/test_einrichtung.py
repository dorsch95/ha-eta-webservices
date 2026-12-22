"""Die Ersteinrichtung: Adresse eingeben, das Gefundene bestätigen.

Der Nutzer muss weder wissen, wie viele Puffer die Regelung zählt, noch
wie die Funktionsblöcke am Display heißen.
"""

from __future__ import annotations

import re

import pytest

from eta_heating_ws import config_flow as modul

from .conftest import FIXTURES, FakeConfigEntry, unveraendert_abgeschickt
from .test_config_flow import config_flow_fuer
from .test_weitere_werte import flow_fuer

ALT = (FIXTURES / "menu_alt.xml").read_text(encoding="utf-8")
"""Eine echte Anlage mit eigenen Namen: "Boiler 1", "HK Wohnung 1", "Fbh"."""
MEHRFACH = (FIXTURES / "menu_mehrfach.xml").read_text(encoding="utf-8")
ADRESSE = {"host": "192.0.2.10", "port": 8080}


@pytest.fixture
def einrichten(monkeypatch, hass):
    """Der Dialog der Ersteinrichtung gegen die Attrappe der Anlage, mit diesem Menübaum."""

    def oeffnen(menu):
        hass.session.menu = menu
        flow = config_flow_fuer(monkeypatch, hass)
        kennungen = []

        async def kennung(self, wert, *, raise_on_progress=True):
            assert not raise_on_progress, "nach einem Abbruch ginge es sonst nicht weiter"
            kennungen.append(wert)

        monkeypatch.setattr(modul.ETAConfigFlow, "async_set_unique_id", kennung)
        monkeypatch.setattr(
            modul.ETAConfigFlow, "_abort_if_unique_id_configured", lambda self: None
        )
        monkeypatch.setattr(modul, "wetter_vorschlag", lambda *_: "weather.zuhause")
        flow.kennungen = kennungen
        return flow

    return oeffnen


def felder(formular) -> list[str]:
    return [str(feld) for feld in formular["data_schema"].schema]


def leer_melden(hass, menu, *anfaenge):
    for uri in re.findall(r'uri="([^"]+)"', menu):
        if uri.startswith(anfaenge):
            hass.session.texte[uri] = "---"


async def test_zweimal_weiter_genuegt(einrichten):
    """Die echte Anlage mit lauter eigenen Namen ist mit zwei Klicks vollständig eingerichtet."""
    flow = einrichten(ALT)

    formular = await flow.async_step_user(dict(ADRESSE))
    assert (formular["type"], formular["step_id"], formular["errors"]) == ("form", "anlage", {})
    assert felder(formular) == [
        "Kessel",
        "Puffer",
        "Boiler 2",
        "Boiler 1",
        "HK Wohnung 2",
        "HK Wohnung 1",
        "Fbh",
        "Lager",
        "Solar",
        "F.Wärme",
        "Sys",
        "fremderzeuger",
        "schalten",
        "pellets",
        "abfrage",
    ]
    ergebnis = await flow.async_step_anlage(unveraendert_abgeschickt(formular))
    while ergebnis["type"] == "form":
        ergebnis = await getattr(flow, f"async_step_{ergebnis['step_id']}")(
            unveraendert_abgeschickt(ergebnis)
        )

    assert ergebnis["step_id"] == "abschluss"
    daten = (await flow.async_step_fertig())["data"]
    assert set(daten["components"]) == {
        "kessel", "puffer", "fwm", "fwm2", "hk1", "hk2", "hk3", "lager", "solar", "fremdwaerme",
    }
    assert daten["fub_names"]["hk"] == "HK Wohnung 2"
    assert daten["fub_adressen"]["hk"].endswith("/10101")
    assert daten["fehlende_ausblenden"] is True
    assert daten["enable_switches"] is False, "ohne Zutun nur lesen"
    assert (daten["scan_interval"], daten["schnell_intervall"]) == (30, 3)
    assert daten["wetter"] == "weather.zuhause"
    assert not {"schalten", "pellets", "abfrage", "weitere_bloecke"} & set(daten)
    assert flow.kennungen == ["192.0.2.10:8080"]


async def test_die_adresse_aus_dem_browser_wird_zur_ip(einrichten):
    flow = einrichten(ALT)
    await flow.async_step_user({"host": "http://192.0.2.10:8080/user/menu", "port": 8080})

    assert flow._data == ADRESSE
    assert flow.kennungen == ["192.0.2.10:8080"]


async def test_ohne_antwort_bleibt_der_dialog_bei_der_adresse(einrichten, hass):
    flow = einrichten(ALT)
    hass.session.fail_uris = {"/user/menu"}

    formular = await flow.async_step_user(dict(ADRESSE))
    assert (formular["step_id"], formular["errors"]) == ("user", {"base": "cannot_connect"})
    assert unveraendert_abgeschickt(formular) == ADRESSE

    hass.session.fail_uris = set()
    assert (await flow.async_step_user(dict(ADRESSE)))["step_id"] == "anlage"


async def test_was_nichts_misst_steht_abgesetzt_auf_nicht_verwenden(einrichten, hass):
    leer_melden(hass, MEHRFACH, "/120/10112/", "/120/10251/", "/120/10252/")
    flow = einrichten(MEHRFACH)

    formular = await flow.async_step_user(dict(ADRESSE))

    assert felder(formular)[:4] == ["PufferFlex", "PufferFlex 2", "WW", "weitere_bloecke"]
    eingabe = unveraendert_abgeschickt(formular)
    assert eingabe["weitere_bloecke"] == {"Puffer 2": "keins", "WW 2": "keins", "Puffer": "keins"}
    assert set(formular["description_placeholders"]["uebrige"].split(", ")) == {
        "Puffer 2", "WW 2", "Puffer",
    }, "der Titel des Bereichs nennt sie"

    eingabe["weitere_bloecke"]["WW 2"] = "fwm2"
    await flow.async_step_anlage(eingabe)
    assert set(flow._data["components"]) == {"kessel", "puffer", "puffer2", "fwm", "fwm2"}


async def test_ein_teil_zweimal_vergeben_wird_gemeldet(einrichten):
    flow = einrichten(ALT)
    formular = await flow.async_step_user(dict(ADRESSE))
    eingabe = unveraendert_abgeschickt(formular)
    eingabe |= {"Fbh": "hk1", "fremderzeuger": True}
    eingabe["abfrage"]["scan_interval"] = 60

    nochmal = await flow.async_step_anlage(eingabe)

    assert nochmal["errors"] == {"base": "teil_doppelt"}
    assert nochmal["description_placeholders"]["bloecke"] == "HK Wohnung 2, Fbh"
    behalten = unveraendert_abgeschickt(nochmal)
    assert (behalten["Fbh"], behalten["fremderzeuger"]) == ("hk1", True)
    assert behalten["abfrage"]["scan_interval"] == 60, "was schon eingestellt ist, bleibt"


async def test_die_heizkreise_lassen_sich_tauschen(einrichten):
    flow = einrichten(ALT)
    formular = await flow.async_step_user(dict(ADRESSE))
    eingabe = unveraendert_abgeschickt(formular)
    eingabe |= {"HK Wohnung 1": "hk1", "HK Wohnung 2": "hk2"}

    await flow.async_step_anlage(eingabe)

    assert flow._data["fub_names"]["hk"] == "HK Wohnung 1"
    assert flow._data["fub_adressen"]["hk"].endswith("/10102")


async def test_mit_schreibzugriff_kommt_die_warnung(einrichten):
    flow = einrichten(ALT)
    formular = await flow.async_step_user(dict(ADRESSE))
    eingabe = unveraendert_abgeschickt(formular)
    eingabe["schalten"]["enable_switches"] = True

    assert (await flow.async_step_anlage(eingabe))["step_id"] == "switch_warning"
    assert flow._data["enable_switches"] is True


async def test_der_fremderzeuger_wird_gleich_danach_abgefragt(einrichten):
    flow = einrichten(ALT)
    formular = await flow.async_step_user(dict(ADRESSE))
    schritt = await flow.async_step_anlage(
        {**unveraendert_abgeschickt(formular), "fremderzeuger": True}
    )
    assert schritt["step_id"] == "fremderzeuger"
    assert "fremderzeuger" in flow._data["components"]
    assert flow._data.get("fremderzeuger") is None


async def test_gleichnamige_bloecke_tragen_ihre_adresse(einrichten):
    flow = einrichten(ALT.replace('name="Fbh"', 'name="HK Wohnung 1"'))
    formular = await flow.async_step_user(dict(ADRESSE))

    namen = [name for name in felder(formular) if name.startswith("HK Wohnung 1")]
    assert len(namen) == 2 and all(re.search(r"\(\d+/1010[23]\)$", name) for name in namen)
    assert flow._data == ADRESSE


async def test_ein_block_darf_wie_ein_feld_des_formulars_heissen(einrichten):
    flow = einrichten(ALT.replace('name="Fbh"', 'name="fremderzeuger"'))
    formular = await flow.async_step_user(dict(ADRESSE))

    eingabe = unveraendert_abgeschickt(formular)
    assert eingabe["fremderzeuger"] is False
    assert [teil for name, teil in eingabe.items() if name.startswith("fremderzeuger (")] == ["hk3"]


def eintrag(**angaben) -> FakeConfigEntry:
    return FakeConfigEntry({**ADRESSE, "enable_switches": False, "scan_interval": 30, **angaben})


VOR_0_33 = {
    "components": ["kessel", "puffer", "fwm", "hk1", "hk2"],
    "fub_names": {
        "kessel": "Kessel",
        "sys": "Sys",
        "pufferflex": "Puffer",
        "fwm": "Boiler 1",
        "hk": "HK Wohnung 1",
        "hk2": "HK Wohnung 2",
    },
}
"""Eine Einrichtung von Hand, wie sie bis 0.32 entstand: ohne Adressen und in eigener Reihenfolge."""


async def anlage_oeffnen(monkeypatch, hass, entry, menu=ALT):
    hass.session.menu = menu
    flow = flow_fuer(monkeypatch, hass, entry)
    return flow, await flow.async_step_anlage()


async def test_konfigurieren_zeigt_was_eingerichtet_ist(monkeypatch, hass):
    """Die bisherige Zuordnung bleibt, auch wenn die Erkennung heute anders vorschlüge."""
    _, formular = await anlage_oeffnen(monkeypatch, hass, eintrag(**VOR_0_33))

    eingabe = unveraendert_abgeschickt(formular)
    assert eingabe.pop("weitere_bloecke") == {
        "Boiler 2": "keins", "Fbh": "keins", "Solar": "keins", "F.Wärme": "keins", "Lager": "keins",
    }
    assert eingabe == {
        "Kessel": "kessel",
        "Puffer": "puffer",
        "Boiler 1": "fwm",
        "HK Wohnung 1": "hk1",
        "HK Wohnung 2": "hk2",
        "Sys": "sys",
        "fremderzeuger": False,
        "fehlende_ausblenden": False,
    }


async def test_unveraendert_gespeichert_kommen_nur_die_adressen_dazu(monkeypatch, hass):
    entry = eintrag(**VOR_0_33, puffer_volumen=800.0)
    flow, formular = await anlage_oeffnen(monkeypatch, hass, entry)

    ergebnis = await flow.async_step_anlage(unveraendert_abgeschickt(formular))

    assert ergebnis["type"] == "create_entry"
    assert ergebnis["data"]["components"] == VOR_0_33["components"]
    assert ergebnis["data"]["fub_names"] == VOR_0_33["fub_names"]
    assert ergebnis["data"]["fub_adressen"]["hk"].endswith("/10102")
    assert ergebnis["data"]["puffer_volumen"] == 800.0


async def test_ein_teil_laesst_sich_ergaenzen(monkeypatch, hass):
    flow, formular = await anlage_oeffnen(
        monkeypatch, hass, eintrag(**VOR_0_33, puffer_volumen=800.0)
    )
    eingabe = unveraendert_abgeschickt(formular)
    eingabe["weitere_bloecke"]["Lager"] = "lager"

    ergebnis = await flow.async_step_anlage(eingabe)

    assert "lager" in ergebnis["data"]["components"]
    assert ergebnis["data"]["fub_names"]["lager"] == "Lager"


async def test_ein_umbenannter_block_ist_schon_richtig_vorbelegt(monkeypatch, hass):
    namen = {**VOR_0_33["fub_names"], "hk2": "HK2", "fwm": "WW"}
    _, formular = await anlage_oeffnen(
        monkeypatch, hass, eintrag(components=["kessel", "hk2"], fub_names=namen)
    )
    eingabe = unveraendert_abgeschickt(formular)
    assert eingabe["HK Wohnung 1"] == "hk2", "die Nummer verrät den zweiten Heizkreis"


async def test_was_die_heizung_gerade_nicht_meldet_bleibt_eingerichtet(monkeypatch, hass):
    """Sonst verschwänden seine Entitäten, nur weil ein Modul gerade keinen Strom hat."""
    entry = eintrag(
        components=["kessel", "fwm", "brenner"],
        fub_names={"kessel": "Kessel", "sys": "Sys", "fwm": "Boiler 1", "brenner": "Gastherme"},
        fub_adressen={"brenner": "/120/10281"},
    )
    flow, formular = await anlage_oeffnen(monkeypatch, hass, entry)
    eingabe = unveraendert_abgeschickt(formular)
    assert eingabe["ohne_block"] == ["brenner"]

    ergebnis = await flow.async_step_anlage(eingabe)
    assert ergebnis["data"]["components"] == ["kessel", "fwm", "brenner"]
    assert ergebnis["data"]["fub_names"]["brenner"] == "Gastherme"
    assert ergebnis["data"]["fub_adressen"]["brenner"] == "/120/10281"

    flow, formular = await anlage_oeffnen(monkeypatch, hass, entry)
    ergebnis = await flow.async_step_anlage(
        {**unveraendert_abgeschickt(formular), "ohne_block": []}
    )
    assert ergebnis["data"]["components"] == ["kessel", "fwm"]


async def test_ohne_antwort_oeffnet_sich_die_anlage_nicht(monkeypatch, hass):
    hass.session.fail_uris = {"/user/menu"}
    flow, ergebnis = await anlage_oeffnen(monkeypatch, hass, eintrag(**VOR_0_33))
    assert ergebnis == {"type": "abort", "reason": "cannot_connect"}


async def test_konfigurieren_meldet_ein_doppeltes_teil_und_behaelt_die_eingabe(monkeypatch, hass):
    flow, formular = await anlage_oeffnen(monkeypatch, hass, eintrag(**VOR_0_33))
    eingabe = unveraendert_abgeschickt(formular)
    eingabe |= {"HK Wohnung 2": "hk1", "fremderzeuger": True, "fehlende_ausblenden": True}

    nochmal = await flow.async_step_anlage(eingabe)

    assert nochmal["errors"] == {"base": "teil_doppelt"}
    behalten = unveraendert_abgeschickt(nochmal)
    assert behalten == eingabe


async def test_die_adresse_ueberlebt_das_umbenennen(monkeypatch, hass):
    """Nach dem Umbenennen am Display findet die Integration den Heizkreis ohne neues Einrichten."""
    from .test_sensors import setup_integration

    hass.session.menu = ALT
    entry = eintrag(**VOR_0_33)
    flow, formular = await anlage_oeffnen(monkeypatch, hass, entry)
    ergebnis = await flow.async_step_anlage(unveraendert_abgeschickt(formular))
    if ergebnis["type"] == "form":
        ergebnis = await flow.async_step_puffer(unveraendert_abgeschickt(ergebnis))
    entry.options = ergebnis["data"]
    hass.session.menu = ALT.replace('name="HK Wohnung 1"', 'name="HK Bernd"')

    coordinator, _ = await setup_integration(hass, entry)

    assert "/10102/" in coordinator.discovered_uris["heizkreis_vorlauf"]
    assert coordinator.funktionsblock("hk1") == "HK Bernd"
