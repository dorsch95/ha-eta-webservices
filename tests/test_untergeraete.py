"""Jedes Teil der Anlage ist ein Untergerät von "ETA Heizung", siehe geraete.py.

Dass Home Assistant die Untergeräte wirklich anlegt, die Entitäten daran
hängt und sie "Heizkreis 1 Vorlauftemperatur" nennt, prüft die
Update-Probe in einem echten Home Assistant, siehe test_update_probe.py.
Hier geht es um die Zuordnung und die Namen.
"""

from __future__ import annotations

import json
import re

import pytest

from eta_heating_ws.const import BILD_AUSWAHLEN, SENSORS, SWITCHES, ZAHLEN
from eta_heating_ws.geraete import (
    AM_HAUPTGERAET,
    geraet_des_teils,
    geraetename,
    teil_der_entitaet,
)

from .conftest import UEBERSETZUNGEN
from .test_sensors import setup_integration


def feld(geraet, name):
    """Ein Feld der Gerätedaten - in 2026.9 ein Wörterbuch, seit 2026.12 Attribute."""
    return geraet[name] if isinstance(geraet, dict) else getattr(geraet, name)


@pytest.mark.parametrize(
    "schluessel, teil",
    [
        ("kessel_temperatur", "kessel"),
        ("aschebox_verbrauch", "kessel"),
        ("pellet_verbrauch_heute", "kessel"),
        ("brennwert_zustand", "kessel"),
        ("heizkreis_vorlauf", "hk1"),
        ("heizkreis_thermostat", "hk1"),
        ("heizkreis2_kurve_minus10_stellen", "hk2"),
        ("heizkreis4_betriebsart", "hk4"),
        ("puffer_fuehler_3", "puffer"),
        ("puffer2_ladezustand", "puffer2"),
        ("puffer_volumen_stellen", "puffer"),
        ("fwm_warmwasser", "fwm"),
        ("fwm3_zustand", "fwm3"),
        ("lager_vorrat", "lager"),
        ("lager_reicht_bis", "lager"),
        ("partikelabscheider_2_spannung", "partikelabscheider"),
        ("fremderzeuger_schwelle", "fremderzeuger"),
        ("aussentemperatur", None),
        ("verbindung", None),
        ("stoerung", None),
        ("pellet_preis", None),
        ("pellet_prognose_morgen", None),
        ("animationen", None),
        (None, None),
    ],
)
def test_jede_entitaet_hat_ihr_teil(schluessel, teil):
    assert teil_der_entitaet(schluessel) == teil


def test_zuordnung_passt_zu_den_komponenten_der_definitionen():
    """Wo eine Definition ihre Komponente nennt, steht die Entität an deren Gerät."""
    for tabelle in (SENSORS, SWITCHES, BILD_AUSWAHLEN, ZAHLEN):
        for key, info in tabelle.items():
            schluessel = info.get("translation_key", key)
            if schluessel in AM_HAUPTGERAET:
                continue
            teil = teil_der_entitaet(schluessel)
            assert teil is not None, schluessel
            assert geraet_des_teils(teil) == geraet_des_teils(info["component"]), schluessel


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_jedes_geraet_hat_einen_namen(sprache):
    texte = json.loads((UEBERSETZUNGEN / f"{sprache}.json").read_text(encoding="utf-8"))["device"]
    for teil in ["kessel", "lager", "solar", "pvm", "brenner", "fremdwaerme", "fernleitung", "partikelabscheider"]:
        assert texte[teil]["name"], teil
    for teil, frischwassermodul in [
        ("puffer", None),
        ("puffer2", None),
        ("fwm", True),
        ("fwm", False),
        ("fwm", None),
        ("fwm2", True),
        ("fwm2", False),
        ("fwm2", None),
        ("hk1", None),
        ("hk4", None),
        ("fernleitung", None),
        ("fernleitung8", None),
        ("externe_anforderung", None),
        ("externe_anforderung8", None),
    ]:
        schluessel, platzhalter = geraetename(teil, frischwassermodul)
        name = texte[schluessel]["name"].format(**platzhalter)
        assert "{" not in name and name, (teil, name)


def test_heizkreis_und_puffer_tragen_ihre_nummer():
    assert geraetename("hk1", None) == ("heizkreis", {"nummer": "1"})
    assert geraetename("hk3", None) == ("heizkreis", {"nummer": "3"})
    assert geraetename("puffer", None) == ("puffer", {})
    assert geraetename("puffer2", None) == ("puffer_nummer", {"nummer": "2"})
    assert geraetename("fwm", True) == ("frischwassermodul", {})
    assert geraetename("fwm2", False) == ("warmwasserspeicher_nummer", {"nummer": "2"})


DAVOR = {
    "de": {
        "kessel": r"Kessel ",
        "puffer": r"Puffer( \d)? ",
        "hk": r"Heizkreis",
        "fwm": r"(FWM|Warmwasser \d) ",
        "lager": r"Lager ",
        "solar": r"Solar ",
        "pvm": r"PV-Heizmodul",
        "brenner": r"Brenner ",
        "fremdwaerme": r"Fremdwärme ",
        "fernleitung": r"Fernleitung( \d)? ",
        "externe_anforderung": r"Externe Anforderung( \d)? ",
        "raum": r"Raum \d",
        "fremderzeuger": r"Fremderzeuger",
        "partikelabscheider": r"Partikelabscheider",
    },
    "en": {
        "kessel": r"Boiler ",
        "puffer": r"Buffer( tank)?( \d)? ",
        "hk": r"Heating circuit",
        "fwm": r"Hot water \d ",
        "lager": r"Store ",
        "solar": r"Solar ",
        "pvm": r"PV heating module",
        "brenner": r"Burner ",
        "fremdwaerme": r"External heat ",
        "fernleitung": r"Transfer line( \d)? ",
        "externe_anforderung": r"External demand( \d)? ",
        "raum": r"Room \d",
        "fremderzeuger": r"Stand-alone heat source",
        "partikelabscheider": r"Particle separator",
    },
}
"""Womit ein Name nicht beginnen darf: mit dem Teil, an dessen Gerät er steht."""


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_namen_wiederholen_das_geraet_nicht(sprache):
    """Home Assistant setzt den Gerätenamen davor - "Heizkreis 2 Heizkreis 2 Vorlauftemperatur" soll es nicht geben."""
    texte = json.loads((UEBERSETZUNGEN / f"{sprache}.json").read_text(encoding="utf-8"))["entity"]
    doppelt = []
    for plattform, eintraege in texte.items():
        for key, eintrag in eintraege.items():
            teil = teil_der_entitaet(key)
            if "name" not in eintrag or teil is None:
                continue
            art = re.sub(r"\d+$", "", geraet_des_teils(teil))
            if re.match(DAVOR[sprache][art], eintrag["name"]):
                doppelt.append((plattform, key, eintrag["name"]))
    assert not doppelt


def test_gleiche_teile_heissen_gleich():
    """Der zweite Heizkreis hat dieselben Namen wie der erste - nur das Gerät unterscheidet sie."""
    texte = json.loads((UEBERSETZUNGEN / "de.json").read_text(encoding="utf-8"))["entity"]
    for plattform, eintraege in texte.items():
        for key, eintrag in eintraege.items():
            for muster, erster in ((r"^heizkreis\d_", "heizkreis_"), (r"^puffer\d_", "puffer_"), (r"^fwm\d_", "fwm_"), (r"^externe_anforderung\d_", "externe_anforderung_")):
                if re.match(muster, key):
                    basis = re.sub(muster, erster, key)
                    if basis in eintraege:
                        assert eintrag["name"] == eintraege[basis]["name"], key


async def test_entitaeten_haengen_am_geraet_ihres_teils(hass, entry):
    from eta_heating_ws import sensor as sensor_platform

    entry.data["components"] = ["kessel", "puffer", "hk1", "hk2", "fwm", "twin"]
    coordinator, by_name = await setup_integration(hass, entry)
    gesammelt: list = []
    await sensor_platform.async_setup_entry(hass, entry, gesammelt.extend)
    nach_schluessel = {e.translation_key: e for e in gesammelt}

    assert coordinator.geraet_id == "hauptgeraet"
    vorlauf2 = nach_schluessel["heizkreis2_vorlauf"].device_info
    assert feld(vorlauf2, "identifiers") == {("eta_heating_ws", f"{entry.entry_id}_hk2")}
    assert feld(vorlauf2, "parent_device_id") == "hauptgeraet"
    assert feld(vorlauf2, "translation_key") == "heizkreis"
    assert feld(vorlauf2, "translation_placeholders") == {"nummer": "2"}
    assert feld(nach_schluessel["kessel_temperatur"].device_info, "identifiers") == {
        ("eta_heating_ws", f"{entry.entry_id}_kessel")
    }
    assert nach_schluessel["aussentemperatur"].device_info == coordinator.device_info
    assert feld(coordinator.geraet("twin"), "identifiers") == {("eta_heating_ws", f"{entry.entry_id}_kessel")}
    assert coordinator.geraet("lager") == coordinator.device_info, "nicht gewählt"
    assert coordinator.geraet(None) == coordinator.device_info


async def test_ein_umbenannter_heizkreis_heisst_wie_am_display(hass, entry):
    """Aus "HK" wurde am Display "HK Bernd" - so heißt auch sein Gerät. "HK2" bleibt "Heizkreis 2"."""
    menue = hass.session.menu.replace('name="HK"', 'name="HK Bernd"')
    assert menue != hass.session.menu
    hass.session.menu = menue
    entry.data["components"] = ["kessel", "hk1", "hk2"]
    entry.data["fub_names"] = {"hk": "HK Bernd"}
    coordinator, _ = await setup_integration(hass, entry)

    erster, zweiter = coordinator.geraet("hk1"), coordinator.geraet("hk2")
    assert feld(erster, "name") == "HK Bernd"
    assert feld(erster, "identifiers") == {("eta_heating_ws", f"{entry.entry_id}_hk1")}
    assert feld(zweiter, "translation_key") == "heizkreis"


async def test_der_fremderzeuger_heisst_wie_gewaehlt(hass, entry):
    entry.data["components"] = ["kessel", "fremderzeuger"]
    entry.data["fremderzeuger_name"] = "Kaminofen"
    coordinator, _ = await setup_integration(hass, entry)

    geraet = coordinator.geraet("fremderzeuger")
    assert feld(geraet, "name") == "Kaminofen"
    assert feld(geraet, "identifiers") == {("eta_heating_ws", f"{entry.entry_id}_fremderzeuger")}
