"""Das Bild von Brenner und Fremdwärme wählt der Nutzer selbst.

Was hinter den beiden Funktionsblöcken steht, verrät die Anlage nicht:
Der Brenner kann eine Gastherme oder ein Ölkessel sein, die Fremdwärme
ein Kaminofen oder etwas ganz anderes. Je Komponente gibt es deshalb
eine Auswahl am Gerät - Gas, Öl, Ofen, allgemein -, die die Karte
"ETA Übersicht" abfragt. An der Anlage ändert sie nichts.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from eta_heating_ws import entitaet_vorgesehen
from eta_heating_ws import select as select_platform
from eta_heating_ws.const import BILD_AUSWAHLEN, ERZEUGER_BILDER, ERZEUGER_VORGABE, KESSEL_BILDER

from .conftest import UEBERSETZUNGEN
from .test_sensors import setup_integration

ARTEN = ["gas", "oel", "ofen", "allgemein"]


async def auswahlen(hass, entry, komponenten, beschreibbar=False):
    entry.data["components"] = ["kessel", "puffer", *komponenten]
    hass.session.nur_lesen = not beschreibbar
    await setup_integration(hass, entry)
    gesammelt: list = []
    await select_platform.async_setup_entry(hass, entry, gesammelt.extend)
    bilder = {e.translation_key: e for e in gesammelt if isinstance(e, select_platform.ETABildAuswahl)}
    for auswahl in bilder.values():
        auswahl.async_write_ha_state = lambda: None
    return bilder


def test_vier_bilder_stehen_zur_wahl():
    assert list(ERZEUGER_BILDER) == ARTEN
    assert ERZEUGER_VORGABE == {"brenner": "gas", "fremdwaerme": "ofen", "fremderzeuger": "ofen"}


async def test_auswahl_gibt_es_je_gewaehlter_komponente_auch_an_einer_anlage_zum_lesen(hass, entry):
    bilder = await auswahlen(hass, entry, ["brenner", "fremdwaerme"])

    assert set(bilder) == {"kessel_bild", "puffer_bild", "brenner_bild", "fremdwaerme_bild"}
    brenner = bilder["brenner_bild"]
    assert brenner.options == ARTEN
    assert brenner.current_option == "gas"
    assert bilder["fremdwaerme_bild"].current_option == "ofen"
    assert brenner.entity_category == "config"
    assert brenner.entity_id == "select.eta_heizung_brenner_bild"
    assert bilder["fremdwaerme_bild"].entity_id == "select.eta_heizung_fremdwarme_bild"
    assert brenner.unique_id == f"eta_static_{entry.entry_id}_brenner_bild"


async def test_ohne_brenner_und_fremdwaerme_gibt_es_nur_die_des_kessels(hass, entry):
    assert set(await auswahlen(hass, entry, [])) == {"kessel_bild", "puffer_bild"}


async def test_das_bild_des_kessels_wird_erkannt_bis_man_eines_waehlt(hass, entry):
    kessel = (await auswahlen(hass, entry, []))["kessel_bild"]
    assert kessel.options == KESSEL_BILDER
    assert kessel.current_option == "automatisch"
    assert kessel.entity_category == "config"
    assert kessel.entity_id == "select.eta_heizung_kessel_bild"
    assert kessel.unique_id == f"eta_static_{entry.entry_id}_kessel_bild"

    await kessel.async_select_option("pcgrau")
    assert kessel.current_option == "pcgrau"
    assert hass.session.gesetzte_werte == []
    assert entitaet_vorgesehen("kessel_bild", ["kessel", "puffer"], True) is True
    assert entitaet_vorgesehen("kessel_bild", ["puffer"], True) is False


async def test_waehlen_schreibt_nichts_an_die_anlage(hass, entry):
    bilder = await auswahlen(hass, entry, ["brenner"], beschreibbar=True)
    hass.session.gesetzte_werte.clear()

    await bilder["brenner_bild"].async_select_option("oel")

    assert bilder["brenner_bild"].current_option == "oel"
    assert hass.session.gesetzte_werte == []


@pytest.mark.parametrize(
    "gespeichert, erwartet", [("oel", "oel"), (None, "ofen"), ("unknown", "ofen"), ("pv", "ofen")]
)
async def test_nach_dem_neustart_gilt_die_letzte_wahl(hass, entry, gespeichert, erwartet):
    bilder = await auswahlen(hass, entry, ["fremdwaerme"])
    auswahl = bilder["fremdwaerme_bild"]

    async def letzter_zustand():
        return None if gespeichert is None else SimpleNamespace(state=gespeichert)

    auswahl.async_get_last_state = letzter_zustand
    await auswahl.async_added_to_hass()

    assert auswahl.current_option == erwartet


def test_auswahl_bleibt_solange_die_komponente_gewaehlt_ist():
    """Danach räumt die Integration auf, wenn die Komponente abgewählt wird."""
    assert entitaet_vorgesehen("brenner_bild", ["kessel", "brenner"], True) is True
    assert entitaet_vorgesehen("brenner_bild", ["kessel"], True) is False
    assert entitaet_vorgesehen("fremdwaerme_bild", ["kessel", "fremdwaerme"], True) is True
    assert entitaet_vorgesehen("fremdwaerme_bild", ["kessel", "brenner"], True) is False


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_jede_wahl_hat_einen_namen_in_beiden_sprachen(sprache):
    texte = json.loads((UEBERSETZUNGEN / f"{sprache}.json").read_text(encoding="utf-8"))
    for key, definition in BILD_AUSWAHLEN.items():
        eintrag = texte["entity"]["select"][key]
        assert eintrag["name"]
        assert set(eintrag["state"]) == set(definition.get("optionen") or ARTEN), key


async def test_je_heizkreis_waehlt_man_heizkoerper_oder_fussbodenheizung(hass, entry):
    """Was verbaut ist, weiß die Anlage nicht. Die Wahl steht am Gerät unter "Konfiguration", nicht mehr in der Karte."""
    bilder = await auswahlen(hass, entry, ["hk1", "hk2"])

    assert set(bilder) == {"kessel_bild", "puffer_bild", "heizkreis_bild", "heizkreis2_bild"}
    erster = bilder["heizkreis_bild"]
    assert erster.options == ["heizkoerper", "fussboden"]
    assert erster.current_option == "heizkoerper", "wie bisher gezeichnet, solange niemand wählt"
    assert erster.entity_category == "config"
    assert erster.entity_id == "select.eta_heizung_heizkreis_1_bild"
    assert bilder["heizkreis2_bild"].entity_id == "select.eta_heizung_heizkreis_2_bild"
    assert erster.unique_id == f"eta_static_{entry.entry_id}_heizkreis_bild"

    await bilder["heizkreis2_bild"].async_select_option("fussboden")
    assert bilder["heizkreis2_bild"].current_option == "fussboden"
    assert hass.session.gesetzte_werte == []


async def test_je_pufferspeicher_waehlt_man_melonengelb_oder_silber(hass, entry):
    """Beide Farben gibt es, welche im Haus steht, weiß die Anlage nicht. An der Heizung ändert die Wahl nichts."""
    bilder = await auswahlen(hass, entry, ["puffer", "puffer2"])

    assert set(bilder) == {"kessel_bild", "puffer_bild", "puffer2_bild"}
    erster = bilder["puffer_bild"]
    assert erster.options == ["gelb", "silber"]
    assert erster.current_option == "gelb", "melonengelb, solange niemand wählt"
    assert erster.entity_category == "config"
    assert erster.entity_id == "select.eta_heizung_puffer_bild"
    assert bilder["puffer2_bild"].entity_id == "select.eta_heizung_puffer_2_bild"

    await bilder["puffer2_bild"].async_select_option("silber")
    assert bilder["puffer2_bild"].current_option == "silber"
    assert erster.current_option == "gelb", "jeder Speicher hat seine eigene Farbe"
    assert hass.session.gesetzte_werte == []


def test_auswahl_des_heizkreises_bleibt_solange_er_gewaehlt_ist():
    assert entitaet_vorgesehen("heizkreis2_bild", ["kessel", "hk1", "hk2"], True) is True
    assert entitaet_vorgesehen("heizkreis2_bild", ["kessel", "hk1"], True) is False
    assert entitaet_vorgesehen("heizkreis_bild", ["kessel", "hk1"], True) is True
