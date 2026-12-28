"""Das Logbuch: Beginn und Ende von Störungen, Änderungen mit Person, altem und neuem Wert.

Die Webservices nennen nur die Störungen, die gerade anstehen. Was davor
war, schreibt die Integration selbst ins Logbuch von Home Assistant -
ebenso jede Änderung, die Home Assistant an die Heizung schickt.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from homeassistant.core import Context

from eta_heating_ws import logbuch

from .test_api import BLOCKIERSCHUTZ_XML, FEHLER_XML
from .test_lieferung import lager_von
from .test_sensors import setup_integration

MELDER = "binary_sensor.eta_heizung_storung"


def eintraege(hass) -> list[dict]:
    return [daten for art, daten in hass.ereignisse if art == logbuch.EREIGNIS]


def mit_namen(hass) -> None:
    """Wie in Home Assistant: Der Zustand trägt den angezeigten Namen."""
    bisher = hass.states.get
    namen = {"number.eta_heizung_lager_vorrat": "ETA Heizung Lager Vorrat"}

    def holen(entity_id):
        stand = bisher(entity_id)
        stand.name = namen.get(entity_id, entity_id)
        return stand

    hass.states.get = holen


def person(hass, name: str = "Anna") -> Context:
    """Eine angemeldete Person, wie sie Home Assistant im Kontext eines Befehls mitgibt."""

    async def nachschlagen(user_id):
        return SimpleNamespace(name=name) if user_id == "anna" else None

    hass.auth = SimpleNamespace(async_get_user=nachschlagen)
    return Context(user_id="anna")


async def fehler_lesen(coordinator) -> None:
    coordinator._fehler_gelesen = float("-inf")
    await coordinator._fehler_lesen()


async def test_stoerung_beginnt_und_endet(hass, entry):
    coordinator, _ = await setup_integration(hass, entry)
    hass.entity_registry.anlegen(MELDER, "eta_static_testeintrag_stoerung", "testeintrag")
    await fehler_lesen(coordinator)
    hass.ereignisse.clear()

    hass.session.errors_xml = FEHLER_XML
    await fehler_lesen(coordinator)

    assert eintraege(hass) == [
        {
            "name": "Störung",
            "message": "Kessel: Wasserdruck zu niedrig 0,00 bar – beginnt",
            "domain": "eta_heating_ws",
            "entity_id": MELDER,
        },
        {
            "name": "Störung",
            "message": "Kessel: Abgasfühler unterbrochen – beginnt",
            "domain": "eta_heating_ws",
            "entity_id": MELDER,
        },
    ]

    hass.ereignisse.clear()
    await fehler_lesen(coordinator)
    assert eintraege(hass) == [], "dieselbe Störung steht nur einmal darin"

    hass.session.errors_xml = hass.session.LEERE_FEHLER
    await fehler_lesen(coordinator)

    assert [e["message"] for e in eintraege(hass)] == [
        "Kessel: Wasserdruck zu niedrig 0,00 bar – vorbei",
        "Kessel: Abgasfühler unterbrochen – vorbei",
    ]


async def test_der_blockierschutz_steht_nicht_im_logbuch(hass, entry):
    coordinator, _ = await setup_integration(hass, entry)
    await fehler_lesen(coordinator)
    hass.ereignisse.clear()

    hass.session.errors_xml = BLOCKIERSCHUTZ_XML
    await fehler_lesen(coordinator)
    hass.session.errors_xml = hass.session.LEERE_FEHLER
    await fehler_lesen(coordinator)

    assert eintraege(hass) == []


async def test_nach_dem_start_ist_eine_anstehende_stoerung_nicht_neu(hass, entry):
    """Sonst stünde sie nach jedem Neustart von Home Assistant noch einmal darin."""
    hass.session.errors_xml = FEHLER_XML
    coordinator, _ = await setup_integration(hass, entry)
    hass.ereignisse.clear()

    await fehler_lesen(coordinator)

    assert eintraege(hass) == []


async def test_aenderung_nennt_person_alten_und_neuen_wert(hass, entry):
    coordinator, zahlen = await lager_von(hass, entry)
    vorrat = zahlen["lager_vorrat_stellen"]
    vorrat.hass = hass
    vorrat.async_set_context(person(hass))
    mit_namen(hass)
    hass.ereignisse.clear()

    await vorrat.async_set_native_value(5000)

    assert eintraege(hass) == [
        {
            "name": "ETA Heizung Lager Vorrat",
            "message": "von 3.200 kg auf 5.000 kg gestellt – Anna",
            "domain": "eta_heating_ws",
            "entity_id": "number.eta_heizung_lager_vorrat",
        }
    ]
    assert hass.kontexte[-1].user_id == "anna", "das Logbuch verbindet den Eintrag mit der Person"


async def test_ohne_person_war_es_eine_automation(hass, entry):
    _, zahlen = await lager_von(hass, entry)
    vorrat = zahlen["lager_vorrat_stellen"]
    vorrat.hass = hass
    vorrat.async_set_context(Context())
    hass.ereignisse.clear()

    await vorrat.async_set_native_value(5000)

    assert eintraege(hass)[-1]["message"].endswith("– Automation oder Skript")


async def test_lieferung_steht_im_logbuch(hass, entry):
    from eta_heating_ws import aktionen

    coordinator, _ = await lager_von(hass, entry, preis=310.0)
    entry.runtime_data = coordinator
    angemeldet: dict = {}

    class Dienste:
        def async_register(self, domain, name, funktion, schema=None, *args, **kwargs):
            angemeldet[name] = (funktion, schema)

    hass.services = Dienste()
    hass.config_entries.geladen = [entry]
    aktionen.async_aktionen_registrieren(hass)
    kontext = person(hass)
    hass.ereignisse.clear()

    eintragen, schema = angemeldet["lieferung_eintragen"]
    await eintragen(SimpleNamespace(data=schema({"datum": date(2026, 11, 15), "menge": 6000}), context=kontext))
    zurueck, schema = angemeldet["lieferung_zuruecknehmen"]
    await zurueck(SimpleNamespace(data=schema({}), context=kontext))

    assert [e["message"] for e in eintraege(hass)] == [
        "Lieferung über 6.000 kg eingetragen – Anna",
        "Lieferung über 6.000 kg zurückgenommen – Anna",
    ]


async def test_nachtrag_nennt_den_tag_der_lieferung(hass, entry):
    """Er liegt in der Vergangenheit - ohne Datum sähe es nach einer Lieferung von heute aus."""
    from eta_heating_ws import logbuch

    await lager_von(hass, entry)
    hass.ereignisse.clear()
    await logbuch.lieferung(hass, entry.entry_id, 5000, "nachgetragen", None, date(2024, 9, 3))

    assert [e["message"] for e in eintraege(hass)] == ["Lieferung vom 03.09.2024 über 5.000 kg nachgetragen"]


async def test_ein_fehler_beim_eintragen_stoert_den_befehl_nicht(hass, entry):
    _, zahlen = await lager_von(hass, entry)
    vorrat = zahlen["lager_vorrat_stellen"]
    vorrat.hass = hass

    def kaputt(*args, **kwargs):
        raise RuntimeError("Logbuch weg")

    hass.bus = SimpleNamespace(async_fire=kaputt)

    await vorrat.async_set_native_value(5000)

    assert hass.session.gesetzte_werte[-1] == ("/264/10201/0/0/12015", "50000")


def test_zahlen_wie_man_sie_liest():
    deutsch = SimpleNamespace(config=SimpleNamespace(language="de"))
    englisch = SimpleNamespace(config=SimpleNamespace(language="en"))

    assert logbuch.zahl_text(deutsch, 21.5, "°C") == "21,5 °C"
    assert logbuch.zahl_text(deutsch, 21.0, "°C") == "21 °C"
    assert logbuch.zahl_text(englisch, 21.5, "°C") == "21.5 °C"
    assert logbuch.zahl_text(deutsch, None, "°C") == "-"
    assert logbuch.zahl_text(deutsch, 12345.6, "kg") == "12.345,6 kg"
    assert logbuch.zahl_text(englisch, 12345.6, "kg") == "12,345.6 kg"
    assert logbuch.ein_aus(englisch, True) == "On"


async def test_gleicher_wert_ergibt_keinen_eintrag(hass, entry):
    """Ein Tipp auf die schon gewählte Einstellung ändert nichts - also kein Eintrag."""
    from eta_heating_ws import logbuch as lb

    _, zahlen = await lager_von(hass, entry)
    vorrat = zahlen["lager_vorrat_stellen"]
    vorrat.hass = hass
    hass.ereignisse.clear()

    await lb.aenderung(vorrat, "Automatik", "Automatik")

    assert eintraege(hass) == []


async def test_kontext_vom_anfang_zaehlt(hass, entry):
    """Home Assistant vergisst den Kontext an der Entität nach fünf Sekunden - der festgehaltene gilt."""
    from eta_heating_ws import logbuch as lb

    _, zahlen = await lager_von(hass, entry)
    vorrat = zahlen["lager_vorrat_stellen"]
    vorrat.hass = hass
    kontext = person(hass)
    vorrat._context = None
    hass.ereignisse.clear()

    await lb.aenderung(vorrat, "1 kg", "2 kg", kontext=kontext)

    assert eintraege(hass)[-1]["message"].endswith("– Anna")


async def test_neuer_messwert_in_der_meldung_ist_dieselbe_stoerung(hass, entry):
    """Ändert die Anlage den Druck in der Meldung, beginnt keine neue Störung."""
    coordinator, _ = await setup_integration(hass, entry)
    await fehler_lesen(coordinator)
    hass.session.errors_xml = FEHLER_XML
    await fehler_lesen(coordinator)
    hass.ereignisse.clear()

    hass.session.errors_xml = FEHLER_XML.replace("0,00 bar", "0,40 bar")
    await fehler_lesen(coordinator)

    assert eintraege(hass) == []
