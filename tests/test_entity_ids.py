"""Friert die Entity-IDs ein - sie sind in jeder Spracheinstellung dieselben.

Jede Entität schlägt eine feste ID vor (entitaets_ids.py), unabhängig von
Spracheinstellung und Namen. Die IDs stehen in entitaets_ids.json, so wie
eine deutschsprachige Installation sie bis 0.32 aus den Namen bekam. Ändert
jemand dort eine, ändert sich die ID bei jeder neuen Installation, und
README, Blueprints und geteilte Automatisierungen zeigen ins Leere. Dieser
Test schlägt in dem Fall an.
"""

from __future__ import annotations

import json

import pytest
from homeassistant.util import slugify

from .conftest import FIXTURES, UEBERSETZUNGEN

GERAET = "ETA Heizung"

ERWARTETE_IDS = {
    "abgas_temperatur": "sensor.eta_heizung_abgastemperatur",
    "aktive_fehler": "sensor.eta_heizung_aktive_fehler",
    "aschebox_schwelle": "sensor.eta_heizung_aschebox_leeren_nach",
    "aschebox_status": "sensor.eta_heizung_aschebox_status",
    "aschebox_verbrauch": "sensor.eta_heizung_aschebox_verbrauch_seit_leerung",
    "hackgut_anforderung": "sensor.eta_heizung_hackgut_austragung_anforderung",
    "hackgut_austragung": "sensor.eta_heizung_hackgut_austragung",
    "hackgut_stoker": "sensor.eta_heizung_hackgut_stoker",
    "twin_einschub": "sensor.eta_heizung_pelletbrenner_einschub",
    "twin_zustand": "sensor.eta_heizung_pelletbrenner_zustand",
    "twin_temperatur": "sensor.eta_heizung_pelletbrenner_kesseltemperatur",
    "twin_abgas_temperatur": "sensor.eta_heizung_pelletbrenner_abgastemperatur",
    "twin_restsauerstoff": "sensor.eta_heizung_pelletbrenner_restsauerstoff",
    "twin_volllaststunden": "sensor.eta_heizung_pelletbrenner_volllaststunden",
    "aussentemperatur": "sensor.eta_heizung_aussentemperatur",
    "brenner_anforderung": "sensor.eta_heizung_brenner_anforderung",
    "brenner_leistung_soll": "sensor.eta_heizung_brenner_leistung_soll",
    "brenner_temperatur": "sensor.eta_heizung_brenner_temperatur",
    "brenner_volllaststunden": "sensor.eta_heizung_brenner_volllaststunden",
    "brenner_zustand": "sensor.eta_heizung_brenner_zustand",
    "entaschung_verbrauch": "sensor.eta_heizung_verbrauch_seit_entaschung",
    "fernleitung_pumpe": "sensor.eta_heizung_fernleitung_pumpe",
    "fernleitung_zustand": "sensor.eta_heizung_fernleitung_zustand",
    **{
        f"fernleitung{n}_{wert}": f"sensor.eta_heizung_fernleitung_{n}_{wert}"
        for n in range(2, 9)
        for wert in ("pumpe", "zustand")
    },
    **{
        f"externe_anforderung{n}_{wert}": f"sensor.eta_heizung_externe_anforderung{f'_{n}' if n else ''}_{name}"
        for n in ("", *range(2, 9))
        for wert, name in {
            "zustand": "zustand",
            "angefordert": "angefordert",
            "pumpe": "pumpe",
            "temperatur": "angeforderte_temperatur",
            "leistung": "angeforderte_leistung",
        }.items()
    },
    **{
        f"raum{n}_{wert}": f"sensor.eta_heizung_raum_{n}_{wert}"
        for n in range(1, 17)
        for wert in ("temperatur", "soll", "ventil", "zustand")
    },
    "fremdwaerme_ladepumpe": "sensor.eta_heizung_fremdwarme_ladepumpe",
    "fremdwaerme_speicher": "sensor.eta_heizung_fremdwarme_speichertemperatur",
    "fremdwaerme_temperatur": "sensor.eta_heizung_fremdwarme_temperatur",
    "fremdwaerme_zustand": "sensor.eta_heizung_fremdwarme_zustand",
    "fwm_warmwasser": "sensor.eta_heizung_fwm_warmwassertemperatur",
    "fwm_warmwasser_unten": "sensor.eta_heizung_fwm_warmwassertemperatur_unten",
    "fwm_zirkulationspumpe": "sensor.eta_heizung_fwm_zirkulationspumpe",
    "heizkreis2_anforderung": "sensor.eta_heizung_heizkreis_2_anforderung",
    "heizkreis2_vorlauf": "sensor.eta_heizung_heizkreis_2_vorlauftemperatur",
    "heizkreis3_anforderung": "sensor.eta_heizung_heizkreis_3_anforderung",
    "heizkreis3_vorlauf": "sensor.eta_heizung_heizkreis_3_vorlauftemperatur",
    "heizkreis4_anforderung": "sensor.eta_heizung_heizkreis_4_anforderung",
    "heizkreis4_vorlauf": "sensor.eta_heizung_heizkreis_4_vorlauftemperatur",
    "heizkreis_anforderung": "sensor.eta_heizung_heizkreis_anforderung",
    "heizkreis_raum": "sensor.eta_heizung_heizkreis_raumtemperatur",
    "heizkreis2_raum": "sensor.eta_heizung_heizkreis_2_raumtemperatur",
    "heizkreis3_raum": "sensor.eta_heizung_heizkreis_3_raumtemperatur",
    "heizkreis4_raum": "sensor.eta_heizung_heizkreis_4_raumtemperatur",
    **{
        f"heizkreis{n}_{wert}": f"sensor.eta_heizung_heizkreis_{n}_{name}"
        for n in range(5, 9)
        for wert, name in {
            "anforderung": "anforderung",
            "raum": "raumtemperatur",
            "vorlauf": "vorlauftemperatur",
            "zeitprogramm": "zeitprogramm",
        }.items()
    },
    "heizkreis_zeitprogramm": "sensor.eta_heizung_heizkreis_zeitprogramm",
    "heizkreis2_zeitprogramm": "sensor.eta_heizung_heizkreis_2_zeitprogramm",
    "heizkreis3_zeitprogramm": "sensor.eta_heizung_heizkreis_3_zeitprogramm",
    "heizkreis4_zeitprogramm": "sensor.eta_heizung_heizkreis_4_zeitprogramm",
    "heizkreis_vorlauf": "sensor.eta_heizung_heizkreis_vorlauftemperatur",
    "kessel_druck": "sensor.eta_heizung_kesseldruck",
    "kessel_soll": "sensor.eta_heizung_kessel_solltemperatur",
    "kessel_temperatur": "sensor.eta_heizung_kesseltemperatur",
    "kessel_volllaststunden": "sensor.eta_heizung_kessel_volllaststunden",
    "kessel_waermeleistung": "sensor.eta_heizung_kessel_warmeleistung",
    "kessel_waermemenge": "sensor.eta_heizung_kessel_warmemenge",
    "kessel_ertrag_heute": "sensor.eta_heizung_kessel_ertrag_heute",
    "kessel_strom": "sensor.eta_heizung_kessel_stromverbrauch",
    "umfeld_strom": "sensor.eta_heizung_heizungsumfeld_stromverbrauch",
    "kessel_zustand": "sensor.eta_heizung_kessel_zustand",
    "lager_bestellen_bis": "sensor.eta_heizung_lager_bestellen_bis",
    "lager_fuellstand": "sensor.eta_heizung_lager_fullstand",
    "lager_maximum": "sensor.eta_heizung_lager_fassungsvermogen",
    "lager_reicht_bis": "sensor.eta_heizung_lager_reicht_bis",
    "lager_reichweite": "sensor.eta_heizung_lager_reichweite",
    "lager_vorrat": "sensor.eta_heizung_lager_vorrat",
    "lager_warngrenze": "sensor.eta_heizung_lager_warngrenze",
    "lager_zustand": "sensor.eta_heizung_lager_austragung",
    "pellet_energie_gesamt": "sensor.eta_heizung_pellet_energieverbrauch_gesamt",
    "pellet_gesamtverbrauch": "sensor.eta_heizung_pellet_gesamtverbrauch",
    "pellet_kosten_heute": "sensor.eta_heizung_pelletkosten_heute",
    "pellet_kosten_jahr": "sensor.eta_heizung_pelletkosten_dieses_jahr",
    "pellet_kosten_woche": "sensor.eta_heizung_pelletkosten_diese_woche",
    "pellet_prognose_morgen": "sensor.eta_heizung_pelletprognose_morgen",
    "pellet_prognose_status": "sensor.eta_heizung_pelletprognose_status",
    "pellet_prognose_treffsicherheit": "sensor.eta_heizung_pelletprognose_treffsicherheit",
    "pellet_tagesbehaelter": "sensor.eta_heizung_pellet_inhalt_tagesbehalter",
    "pellet_verbrauch_heute": "sensor.eta_heizung_pelletverbrauch_heute",
    "pellet_verbrauch_jahr": "sensor.eta_heizung_pelletverbrauch_dieses_jahr",
    "pellet_verbrauch_woche": "sensor.eta_heizung_pelletverbrauch_diese_woche",
    "puffer2_fuehler_1": "sensor.eta_heizung_puffer_2_fuhler_1",
    "puffer2_ladepumpe": "sensor.eta_heizung_puffer_2_ladepumpe",
    "puffer2_ladezustand": "sensor.eta_heizung_puffer_2_ladezustand",
    "puffer3_fuehler_1": "sensor.eta_heizung_puffer_3_fuhler_1",
    "puffer3_ladepumpe": "sensor.eta_heizung_puffer_3_ladepumpe",
    "puffer3_ladezustand": "sensor.eta_heizung_puffer_3_ladezustand",
    "puffer_fuehler_1": "sensor.eta_heizung_puffer_fuhler_1",
    "puffer_ladepumpe": "sensor.eta_heizung_puffer_ladepumpe",
    "puffer_ladezustand": "sensor.eta_heizung_puffer_ladezustand",
    "puffer3_zustand": "sensor.eta_heizung_puffer_3_zustand",
    "puffer2_zustand": "sensor.eta_heizung_puffer_2_zustand",
    "puffer_zustand": "sensor.eta_heizung_puffer_zustand",
    "partikelabscheider_2_leistung": "sensor.eta_heizung_partikelabscheider_netzteil_2_leistung",
    "partikelabscheider_2_spannung": "sensor.eta_heizung_partikelabscheider_netzteil_2_hochspannung",
    "partikelabscheider_2_strom": "sensor.eta_heizung_partikelabscheider_netzteil_2_strom",
    "partikelabscheider_3_leistung": "sensor.eta_heizung_partikelabscheider_netzteil_3_leistung",
    "partikelabscheider_3_spannung": "sensor.eta_heizung_partikelabscheider_netzteil_3_hochspannung",
    "partikelabscheider_3_strom": "sensor.eta_heizung_partikelabscheider_netzteil_3_strom",
    "partikelabscheider_4_leistung": "sensor.eta_heizung_partikelabscheider_netzteil_4_leistung",
    "partikelabscheider_4_spannung": "sensor.eta_heizung_partikelabscheider_netzteil_4_hochspannung",
    "partikelabscheider_4_strom": "sensor.eta_heizung_partikelabscheider_netzteil_4_strom",
    "partikelabscheider_5_leistung": "sensor.eta_heizung_partikelabscheider_netzteil_5_leistung",
    "partikelabscheider_5_spannung": "sensor.eta_heizung_partikelabscheider_netzteil_5_hochspannung",
    "partikelabscheider_5_strom": "sensor.eta_heizung_partikelabscheider_netzteil_5_strom",
    "partikelabscheider_6_leistung": "sensor.eta_heizung_partikelabscheider_netzteil_6_leistung",
    "partikelabscheider_6_spannung": "sensor.eta_heizung_partikelabscheider_netzteil_6_hochspannung",
    "partikelabscheider_6_strom": "sensor.eta_heizung_partikelabscheider_netzteil_6_strom",
    "partikelabscheider_leistung": "sensor.eta_heizung_partikelabscheider_leistung",
    "partikelabscheider_rechts_leistung": "sensor.eta_heizung_partikelabscheider_netzteil_rechts_leistung",
    "partikelabscheider_rechts_spannung": "sensor.eta_heizung_partikelabscheider_netzteil_rechts_hochspannung",
    "partikelabscheider_rechts_strom": "sensor.eta_heizung_partikelabscheider_netzteil_rechts_strom",
    "partikelabscheider_spannung": "sensor.eta_heizung_partikelabscheider_hochspannung",
    "partikelabscheider_strom": "sensor.eta_heizung_partikelabscheider_strom",
    "brennwert_zustand": "sensor.eta_heizung_brennwert_warmetauscher_zustand",
    "pvm_ertrag_gestern": "sensor.eta_heizung_pv_heizmodul_ertrag_gestern",
    "pvm_ertrag_heute": "sensor.eta_heizung_pv_heizmodul_ertrag_heute",
    "pvm_gesamtenergie": "sensor.eta_heizung_pv_heizmodul_gesamtenergie",
    "pvm_heizstab": "sensor.eta_heizung_pv_heizmodul_heizstab",
    "pvm_temperatur_mitte": "sensor.eta_heizung_pv_heizmodul_temperatur_mitte",
    "pvm_temperatur_oben": "sensor.eta_heizung_pv_heizmodul_temperatur_oben",
    "pvm_temperatur_unten": "sensor.eta_heizung_pv_heizmodul_temperatur_unten",
    "pvm_zustand": "sensor.eta_heizung_pv_heizmodul_zustand",
    "restsauerstoff": "sensor.eta_heizung_restsauerstoff",
    "ruecklauf_temperatur": "sensor.eta_heizung_rucklauftemperatur",
    "solar_ertrag_gestern": "sensor.eta_heizung_solar_ertrag_gestern",
    "solar_ertrag_heute": "sensor.eta_heizung_solar_ertrag_heute",
    "solar_kollektor": "sensor.eta_heizung_solar_kollektortemperatur",
    "solar_kollektor_2": "sensor.eta_heizung_solar_kollektor_2_temperatur",
    "solar_leistung": "sensor.eta_heizung_solar_leistung",
    "solar_pumpe": "sensor.eta_heizung_solar_kollektorpumpe",
    "solar_ventil_1": "sensor.eta_heizung_solar_kollektor_1_ventil",
    "solar_ventil_2": "sensor.eta_heizung_solar_kollektor_2_ventil",
    "solar_waermemenge": "sensor.eta_heizung_solar_warmemenge",
    "solar_zustand": "sensor.eta_heizung_solar_zustand",
    **{
        f"puffer{n}_{teil}": f"sensor.eta_heizung_puffer_{n}_{endung}"
        for n in range(4, 9)
        for teil, endung in (
            ("zustand", "zustand"),
            ("ladezustand", "ladezustand"),
            ("ladepumpe", "ladepumpe"),
            ("fuehler_1", "fuhler_1"),
        )
    },
    **{
        f"fwm{n}_{teil}": f"sensor.eta_heizung_warmwasser_{n}_{endung}"
        for n in range(2, 9)
        for teil, endung in (
            ("warmwasser", "temperatur"),
            ("warmwasser_unten", "temperatur_unten"),
            ("zirkulationspumpe", "zirkulationspumpe"),
        )
    },
    "fwm_zustand": "sensor.eta_heizung_fwm_zustand",
    "fwm_ladepumpe": "sensor.eta_heizung_fwm_ladepumpe",
    "fwm_pufferpumpe": "sensor.eta_heizung_fwm_pufferpumpe",
    "fwm_durchfluss": "sensor.eta_heizung_fwm_durchfluss",
    "fwm_pufferpumpe_drehzahl": "sensor.eta_heizung_fwm_pufferpumpe_drehzahl",
    **{
        f"fwm{n}_{teil}": f"sensor.eta_heizung_warmwasser_{n}_{teil}"
        for n in range(2, 9)
        for teil in ("zustand", "ladepumpe", "pufferpumpe", "durchfluss", "pufferpumpe_drehzahl")
    },
    "puffer_warmwasser": "sensor.eta_heizung_puffer_warmwasser",
    "puffer_warmwasser_zustand": "sensor.eta_heizung_puffer_warmwasser_zustand",
    **{
        f"puffer{n}_{teil}": f"sensor.eta_heizung_puffer_{n}_{teil}"
        for n in range(2, 9)
        for teil in ("warmwasser", "warmwasser_zustand")
    },
}


ENTFALLEN = ("komponente_",)
"""Entitäten, die es nach 0.32 mit Absicht nicht mehr gibt: die Marker der alten YAML-Karte."""


def feste_ids() -> dict[str, dict[str, str]]:
    from eta_heating_ws.entitaets_ids import feste_ids as lesen

    return lesen()


@pytest.mark.parametrize("key, entity_id", sorted(ERWARTETE_IDS.items()))
def test_entity_id_bleibt_unveraendert(key, entity_id):
    assert feste_ids()["sensor"][key] == entity_id


def test_bis_0_32_kam_die_id_aus_dem_namen():
    """Die festen IDs sind genau die, die die Namen bis 0.32 ergaben - keine bestehende ändert sich."""
    namen = json.loads((FIXTURES / "namen_bis_0_32.json").read_text(encoding="utf-8"))
    ids = feste_ids()
    for plattform, eintraege in namen.items():
        for key, name in eintraege.items():
            if key.startswith(ENTFALLEN):
                assert key not in ids[plattform], key
                continue
            assert ids[plattform][key] == f"{plattform}.{slugify(f'{GERAET} {name}')}", key


def test_jede_entitaet_hat_eine_feste_id():
    """Wer eine Entität mit Namen anlegt, trägt auch ihre ID ein - und jede ID gibt es nur einmal."""
    daten = json.loads((UEBERSETZUNGEN / "de.json").read_text(encoding="utf-8"))["entity"]
    ids = feste_ids()
    mit_namen = {(pl, key) for pl, eintraege in daten.items() for key, e in eintraege.items() if "name" in e}
    mit_id = {(pl, key) for pl, eintraege in ids.items() for key in eintraege}
    assert mit_namen == mit_id
    alle = [entity_id for eintraege in ids.values() for entity_id in eintraege.values()]
    assert len(alle) == len(set(alle)), "zwei Entitäten mit derselben ID"
    for pl, eintraege in ids.items():
        assert all(entity_id.startswith(f"{pl}.eta_heizung_") for entity_id in eintraege.values())


def test_puffervolumen_hat_seine_feste_id():
    """Das Zahlenfeld je Puffer, siehe const.ZAHLEN."""
    daten = json.loads((UEBERSETZUNGEN / "de.json").read_text(encoding="utf-8"))
    ids = feste_ids()["number"]
    assert ids["puffer_volumen_stellen"] == "number.eta_heizung_puffervolumen"
    for nummer in range(2, 9):
        assert ids[f"puffer{nummer}_volumen_stellen"] == f"number.eta_heizung_puffer_{nummer}_volumen"
    assert not [key for key in daten["entity"]["sensor"] if key.endswith("_volumen")]


def test_neue_entitaeten_sind_hier_eingetragen():
    from eta_heating_ws.const import (
        SENSORS,
    )

    bekannt = {
        info["translation_key"]
        for tabelle in (SENSORS,)
        for info in tabelle.values()
    }
    neu = sorted(bekannt - set(ERWARTETE_IDS))
    assert not neu, (
        f"Neue Entitäten ohne festgeschriebene Entity-ID: {neu}. "
        "Ergänze sie in ERWARTETE_IDS, damit spätere Umbenennungen auffallen."
    )


async def test_jede_entitaet_schlaegt_ihre_feste_id_vor(hass, entry):
    """Die ID darf nicht an der Spracheinstellung hängen.

    Home Assistant leitet sie beim ersten Anlegen aus Gerät und übersetztem
    Namen ab - bei englischer Einstellung wäre es etwa
    sensor.boiler_temperature, und README und Blueprints zeigten ins Leere.
    Deshalb schlägt jede Entität ihre feste ID selbst vor.
    """
    from eta_heating_ws import binary_sensor, select, sensor, switch

    from .test_sensors import setup_integration

    await setup_integration(hass, entry)
    for plattform in (sensor, binary_sensor, switch, select):
        entitaeten: list = []
        await plattform.async_setup_entry(hass, entry, entitaeten.extend)
        assert entitaeten, plattform.__name__
        for entitaet in entitaeten:
            domain = plattform.__name__.rsplit(".", 1)[1]
            assert entitaet.entity_id == feste_ids()[domain][entitaet.translation_key]


async def test_vorschlag_passt_zu_den_eingefrorenen_ids(hass, entry):
    from eta_heating_ws import sensor

    from .test_sensors import setup_integration

    await setup_integration(hass, entry)
    entitaeten: list = []
    await sensor.async_setup_entry(hass, entry, entitaeten.extend)
    vorgeschlagen = {e.translation_key: e.entity_id for e in entitaeten}
    for key, entity_id in ERWARTETE_IDS.items():
        if key in vorgeschlagen:
            assert vorgeschlagen[key] == entity_id, key


def test_hacs_nennt_die_laender_der_anlagen():
    """Laut HACS-Regeln Pflicht für Repos, die nur einige Länder betreffen.

    Die Suche arbeitet mit den deutschen Menünamen der Anlage; praktisch
    alle Anlagen stehen in Deutschland, Österreich und der Schweiz.
    """
    from pathlib import Path

    hacs = json.loads(
        (Path(__file__).resolve().parents[1] / "hacs.json").read_text(encoding="utf-8")
    )
    assert hacs["country"] == ["DE", "AT", "CH"]
