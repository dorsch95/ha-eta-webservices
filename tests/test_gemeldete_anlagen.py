"""Jede gemeldete Anlage wird bei jeder Änderung mitgeprüft.

Die Menübäume stammen von echten Anlagen: der Anlage des Nutzers und aus
Diagnose-Dateien, die Besitzer in Issues geschickt haben. Für jede steht
hier fest, welche Werte die Suche findet. Findet sie nach einer Änderung
einen davon nicht mehr, schlägt der Test an, bevor ein Update diese
Anlage trifft. Findet sie mehr, kommt es in die Liste - dann ist die
Erkennung besser geworden.

Aus dem Menübaum der Anlage des Nutzers ist der Funktionsblock
"Diagnose" entfernt: Am Display steht er nur mit Passwort, und die
Integration zeigt ihn nirgends.
"""

from __future__ import annotations

import re

import pytest

from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.uri_discovery import async_discover_uris

from .conftest import FIXTURES

ANLAGEN = {
    "menu_epe.xml": (
        "Pelletkessel ePE mit Pelletlager, PufferFlex mit fünf Fühlern, Frischwassermodul, Heizkreis, Solar mit Wärmemengenmessung, Partikelabscheider und Brennwert-Wärmetauscher; Wärme- und Strommessung am Kessel. Die Anlage des Nutzers, Webservices 1.2.",
        112,
        {
            "abgas_temperatur",
            "aschebox_schwelle",
            "aschebox_verbrauch",
            "aussentemperatur",
            "brennwert_zustand",
            "entaschung_verbrauch",
            "fwm_durchfluss",
            "fwm_pufferpumpe",
            "fwm_pufferpumpe_drehzahl",
            "fwm_warmwasser",
            "fwm_zustand",
            "heizkreis_anforderung",
            "heizkreis_betriebsart_absenken",
            "heizkreis_betriebsart_absenken_bis_heizzeit",
            "heizkreis_betriebsart_heizen_bis_absenkzeit",
            "heizkreis_betriebsart_automatik",
            "heizkreis_betriebsart_heizen",
            "heizkreis_heizgrenze_absenken",
            "heizkreis_heizgrenze_heizen",
            "heizkreis_kurve_minus10",
            "heizkreis_kurve_plus10",
            "heizkreis_raum",
            "heizkreis_raum_extern",
            "heizkreis_raum_soll",
            "heizkreis_schalter",
            "heizkreis_vorlauf",
            "heizkreis_vorlauf_absenkung",
            "heizkreis_vorlauf_max",
            "heizkreis_zeitprogramm",
            "heizkreis_zeitueberwachung",
            "kessel_druck",
            "kessel_entaschen",
            "kessel_ertrag_heute",
            "kessel_schalter",
            "kessel_soll",
            "kessel_strom",
            "kessel_temperatur",
            "kessel_verbrauchskorrektur",
            "kessel_volllaststunden",
            "kessel_waermeleistung",
            "kessel_waermemenge",
            "kessel_zustand",
            "lager_maximum",
            "lager_vorrat",
            "lager_warngrenze",
            "lager_zustand",
            "partikelabscheider_2_leistung",
            "partikelabscheider_2_spannung",
            "partikelabscheider_2_strom",
            "partikelabscheider_3_leistung",
            "partikelabscheider_3_spannung",
            "partikelabscheider_3_strom",
            "partikelabscheider_4_leistung",
            "partikelabscheider_4_spannung",
            "partikelabscheider_4_strom",
            "partikelabscheider_5_leistung",
            "partikelabscheider_5_spannung",
            "partikelabscheider_5_strom",
            "partikelabscheider_6_leistung",
            "partikelabscheider_6_spannung",
            "partikelabscheider_6_strom",
            "partikelabscheider_leistung",
            "partikelabscheider_leistung_max",
            "partikelabscheider_leistung_soll",
            "partikelabscheider_rechts_leistung",
            "partikelabscheider_rechts_spannung",
            "partikelabscheider_rechts_strom",
            "partikelabscheider_spannung",
            "partikelabscheider_strom",
            "partikelabscheider_zustand",
            "pellet_gesamtverbrauch",
            "pellet_tagesbehälter",
            "puffer_fuehler_1",
            "puffer_fuehler_2",
            "puffer_fuehler_3",
            "puffer_fuehler_4",
            "puffer_fuehler_5",
            "puffer_ladezustand",
            "puffer_volumen",
            "puffer_warmwasser",
            "puffer_zustand",
            "restsauerstoff",
            "ruecklauf_temperatur",
            "solar_ertrag_gestern",
            "solar_ertrag_heute",
            "solar_kollektor",
            "solar_leistung",
            "solar_pumpe",
            "solar_waermemenge",
            "solar_zustand",
            "umfeld_strom",
        },
    ),
    "menu_stueckholz.xml": (
        "Stückholzkessel SH30 von 2015 mit älterem Funktionsblock Puffer, Webservices 1.1 (Issue #11).",
        21,
        {
            "abgas_temperatur",
            "aussentemperatur",
            "kessel_entaschen",
            "kessel_schalter",
            "kessel_soll",
            "kessel_temperatur",
            "kessel_volllaststunden",
            "kessel_zustand",
            "puffer_fuehler_1",
            "puffer_fuehler_2",
            "puffer_fuehler_3",
            "puffer_ladezustand",
            "puffer_zustand",
            "restsauerstoff",
            "ruecklauf_temperatur",
        },
    ),
    "menu_alt.xml": (
        "Pelletkessel mit Software von 2017 und Webservices 1.1: Pelletlager, älterer Puffer, Solar und Fremdwärme. Heizkreise und Warmwasser heißen dort nach ihren Bewohnern und werden erst mit den Blocknamen aus der Einrichtung gefunden.",
        21,
        {
            "abgas_temperatur",
            "aschebox_schwelle",
            "aschebox_verbrauch",
            "aussentemperatur",
            "entaschung_verbrauch",
            "fremdwaerme_ladepumpe",
            "fremdwaerme_speicher",
            "fremdwaerme_temperatur",
            "fremdwaerme_zustand",
            "kessel_druck",
            "kessel_entaschen",
            "kessel_schalter",
            "kessel_soll",
            "kessel_temperatur",
            "kessel_volllaststunden",
            "kessel_zustand",
            "lager_vorrat",
            "lager_warngrenze",
            "lager_zustand",
            "pellet_gesamtverbrauch",
            "pellet_tagesbehälter",
            "puffer_fuehler_1",
            "puffer_fuehler_2",
            "puffer_zustand",
            "restsauerstoff",
            "ruecklauf_temperatur",
            "solar_kollektor",
            "solar_pumpe",
            "solar_zustand",
        },
    ),
    "menu_zweitanlage.xml": (
        "Brenner an der ETA-Regelung ohne eigenen Kessel, älterer Puffer, zwei PufferFlex, zwei Heizkreise, Warmwasser und Fernleitung. Die zweite Anlage des Nutzers, Webservices 1.2.",
        224,
        {
            "brenner_anforderung",
            "brenner_leistung_soll",
            "brenner_temperatur",
            "brenner_volllaststunden",
            "brenner_zustand",
            "fernleitung_pumpe",
            "fernleitung_zustand",
            "fwm_ladepumpe",
            "fwm_warmwasser",
            "fwm_zirkulationspumpe",
            "fwm_zustand",
            "heizkreis2_anforderung",
            "heizkreis2_betriebsart_absenken",
            "heizkreis2_betriebsart_absenken_bis_heizzeit",
            "heizkreis2_betriebsart_heizen_bis_absenkzeit",
            "heizkreis2_betriebsart_automatik",
            "heizkreis2_betriebsart_heizen",
            "heizkreis2_heizgrenze_absenken",
            "heizkreis2_heizgrenze_heizen",
            "heizkreis2_kurve_minus10",
            "heizkreis2_kurve_plus10",
            "heizkreis2_schalter",
            "heizkreis2_vorlauf",
            "heizkreis2_vorlauf_absenkung",
            "heizkreis2_vorlauf_max",
            "heizkreis2_zeitprogramm",
            "heizkreis_anforderung",
            "heizkreis_betriebsart_absenken",
            "heizkreis_betriebsart_absenken_bis_heizzeit",
            "heizkreis_betriebsart_heizen_bis_absenkzeit",
            "heizkreis_betriebsart_automatik",
            "heizkreis_betriebsart_heizen",
            "heizkreis_heizgrenze_absenken",
            "heizkreis_heizgrenze_heizen",
            "heizkreis_kurve_minus10",
            "heizkreis_kurve_plus10",
            "heizkreis_raum",
            "heizkreis_raum_extern",
            "heizkreis_raum_soll",
            "heizkreis_schalter",
            "heizkreis_vorlauf",
            "heizkreis_vorlauf_absenkung",
            "heizkreis_vorlauf_max",
            "heizkreis_zeitprogramm",
            "heizkreis_zeitueberwachung",
            "puffer2_fuehler_1",
            "puffer2_fuehler_2",
            "puffer2_fuehler_3",
            "puffer2_ladepumpe",
            "puffer2_ladezustand",
            "puffer2_volumen",
            "puffer2_warmwasser",
            "puffer2_zustand",
            "puffer_fuehler_1",
            "puffer_fuehler_2",
            "puffer_fuehler_3",
            "puffer_fuehler_4",
            "puffer_fuehler_5",
            "puffer_fuehler_6",
            "puffer_fuehler_7",
            "puffer_fuehler_8",
            "puffer_fuehler_9",
            "puffer_ladezustand",
            "puffer_volumen",
            "puffer_warmwasser",
            "puffer_zustand",
        },
    ),
}
"""Je Menübaum: was es für eine Anlage ist, wie viele Zeitfenster und
Absenkwerte die Suche findet, und alle übrigen Werte, die sie findet."""

ZEITEN = re.compile(r"_(zeitfenster|absenkwert)_")


async def gefunden(hass, datei: str) -> set[str]:
    hass.session.menu = (FIXTURES / datei).read_text(encoding="utf-8")
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    return set((await async_discover_uris(client, {}))[0])


@pytest.mark.parametrize("datei", sorted(ANLAGEN))
async def test_die_suche_findet_bei_jeder_gemeldeten_anlage_dasselbe(hass, datei):
    _beschreibung, zeiten, erwartet = ANLAGEN[datei]
    uris = await gefunden(hass, datei)
    werte = {key for key in uris if not ZEITEN.search(key)}

    fehlt = sorted(erwartet - werte)
    assert not fehlt, f"{datei}: nicht mehr gefunden: {fehlt}"
    neu = sorted(werte - erwartet)
    assert not neu, f"{datei}: zusätzlich gefunden - bitte in ANLAGEN nachtragen: {neu}"
    assert len(uris) - len(werte) == zeiten


def test_keine_testdatei_fuehrt_den_block_diagnose():
    for datei in ANLAGEN:
        assert 'name="Diagnose"' not in (FIXTURES / datei).read_text(encoding="utf-8"), datei
