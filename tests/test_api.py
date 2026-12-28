"""Tests für den HTTP-/XML-Zugriff auf die Anlage."""

from __future__ import annotations

import pytest

from eta_heating_ws.api import ETAApiClient, ETAApiError, _parse_value_node
from eta_heating_ws.const import MAX_PARALLEL_REQUESTS

from .conftest import var_xml


def parse(xml: str):
    import xmltodict

    return _parse_value_node(xmltodict.parse(xml)["eta"]["value"])


def test_skalierter_zahlenwert():
    reading = parse(var_xml(value="555", unit="°C", scale="10"))
    assert reading.display == pytest.approx(55.5)
    assert reading.unit == "°C"
    assert reading.is_text is False


def test_scale_null_fuehrt_nicht_zur_division_durch_null():
    reading = parse(var_xml(value="555", unit="°C", scale="0"))
    assert reading.display == pytest.approx(555.0)


def test_textwert_zeigt_den_klartext_statt_der_kennzahl():
    """Der Rohwert einer Textvariable ist eine interne Kennzahl.

    Die Anlage kennzeichnet solche Variablen über advTextOffset. Wer das
    übersieht, zeigt dem Nutzer statt "Heizbetrieb" die Zahl 950 an -
    genau das ist in einer früheren Version passiert.
    """
    reading = parse(
        var_xml(value="950", str_value="Heizbetrieb", text_offset="950")
    )
    assert reading.display == "Heizbetrieb"
    assert reading.is_text is True
    assert reading.unit == ""


def test_leerer_wert_faellt_auf_text_zurueck():
    reading = parse(var_xml(value="", str_value="Aus"))
    assert reading.display == "Aus"
    assert reading.is_text is True


@pytest.mark.parametrize("striche", ["---", "--", "- - -", "---,-"])
def test_striche_heissen_kein_messwert(striche):
    """Ein Fühler mit Unterbrechung zeigt "---", der Rohwert bleibt stehen.

    Aus der zweiten Anlage: Puffer oben mit Unterbrechung meldet
    strValue "---" und Rohwert 600 - ohne diese Prüfung stünden in Home
    Assistant 60,0 °C, als wäre der Fühler in Ordnung.
    """
    reading = parse(var_xml(value="600", str_value=striche, unit="°C", scale="10"))
    assert reading.display is None
    assert reading.value is None
    assert reading.is_text is False
    assert reading.unit == "°C"


@pytest.mark.parametrize("roh", ["0", "1234"])
def test_xxx_heisst_auch_kein_messwert(roh):
    """So zeigt die Heizung etwas, das es an ihr nicht gibt, etwa den Fühler eines fremden Kessels.

    Der Rohwert daneben ist 0 oder eine alte Zahl. Ohne diese Prüfung
    stünden in Home Assistant 0,0 °C.
    """
    reading = parse(var_xml(value=roh, str_value="xxx", unit="", scale="10"))
    assert (reading.value, reading.display, reading.is_text) == (None, None, False)
    assert reading.text == "xxx"


@pytest.mark.parametrize("roh", ["0", "143"])
@pytest.mark.parametrize("ueber_varset", [False, True])
async def test_an_der_waermemessung_des_kessels_gilt_die_zahl_hinter_xxx(hass, roh, ueber_varset):
    """Die Heizung blendet sie nur aus: Die Leistung ist genau Durchfluss mal Spreizung, ohne Durchfluss also 0."""
    leistung, temperatur = "/264/10891/14877/0/2287", "/264/10891/0/11109/0"
    for uri in (leistung, temperatur):
        hass.session.werte[uri] = {"value": roh, "str_value": "xxx", "unit": "", "scale": "10"}
    hass.session.varsets["probe"] = [leistung, temperatur]
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    if ueber_varset:
        werte = await client.async_get_varset("probe")
    else:
        werte = await client.async_get_values({leistung: leistung, temperatur: temperatur})
    assert werte[leistung].display == pytest.approx(int(roh) / 10)
    assert werte[temperatur].display is None


def test_minuswert_ist_ein_messwert():
    reading = parse(var_xml(value="-35", str_value="-3,5", unit="°C", scale="10"))
    assert reading.display == pytest.approx(-3.5)


def test_zahlenwert_bleibt_zahl_wenn_kein_textoffset_gesetzt_ist():
    reading = parse(
        var_xml(value="724", str_value="72,4", unit="°C", scale="10")
    )
    assert reading.display == pytest.approx(72.4)
    assert reading.is_text is False
    assert reading.unit == "°C"


def test_dezimalstellen_der_anlage_werden_uebernommen():
    reading = parse(
        var_xml(value="148", str_value="1,48", unit="bar", scale="100",
                dec_places="2")
    )
    assert reading.dec_places == 2


async def test_einzelwert_lesen(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    reading = await client.async_get_value("/120/10101/0/11109/0")
    assert reading.display == pytest.approx(55.5)


async def test_fehlerhafter_status_wird_zu_api_error(hass):
    class Broken(type(hass.session)):
        def get(self, url, timeout=None):
            from .conftest import FakeResponse

            return FakeResponse("", status=404)

    client = ETAApiClient(hass, Broken(""), "192.0.2.10", 8080)
    with pytest.raises(ETAApiError):
        await client.async_get_value("/1/2/3")


async def test_verbindungstest_meldet_fehler_statt_zu_werfen(hass):
    hass.session.fail_uris = {"/user/menu"}
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    assert await client.async_test_connection() is False


async def test_mehrere_werte_parallel_aber_begrenzt(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris = {f"s{i}": f"/1/2/{i}" for i in range(20)}
    values = await client.async_get_values(uris)
    assert len(values) == 20
    assert hass.session.peak_parallel <= MAX_PARALLEL_REQUESTS
    assert hass.session.peak_parallel > 1


async def test_auch_einzelabfragen_sind_begrenzt(hass):
    """Beim Zeitprogramm gehen 21 Beschreibungen auf einmal raus - auch die zählen zur Grenze."""
    import asyncio

    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    await asyncio.gather(*(client.async_get_varinfo(f"/1/2/{i}") for i in range(21)))
    await asyncio.gather(*(client.async_get_value(f"/1/2/{i}") for i in range(21)))
    assert hass.session.peak_parallel <= MAX_PARALLEL_REQUESTS
    assert hass.session.peak_parallel > 1


async def test_einzelner_fehler_kippt_den_zyklus_nicht(hass):
    hass.session.fail_uris = {"/1/2/7"}
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris = {f"s{i}": f"/1/2/{i}" for i in range(10)}
    values = await client.async_get_values(uris)
    assert "s7" not in values
    assert len(values) == 9


FEHLER_XML = (
    '<eta version="1.0"><errors uri="/user/errors">'
    '<fub uri="/264/10891" name="Kessel">'
    '<error msg="Wasserdruck zu niedrig 0,00 bar" priority="Error" '
    'time="2026-09-14 12:48:12">Heizungswasser nachfüllen!</error>'
    '<error msg="Abgasfühler unterbrochen" priority="Warning" '
    'time="2026-09-14 12:47:50">Fühler oder Kabel defekt</error>'
    "</fub>"
    '<fub uri="/120/10101" name="HK1"/>'
    "</errors></eta>"
)


BLOCKIERSCHUTZ = "Blockierschutz der Antriebe ist aktiv"
BLOCKIERSCHUTZ_XML = (
    '<eta version="1.0"><errors uri="/user/errors">'
    '<fub uri="/120/10241" name="Sys">'
    f'<error msg="{BLOCKIERSCHUTZ}" priority="Warning" time="2026-12-28 12:00:00"/>'
    "</fub>"
    "</errors></eta>"
)
"""So meldet eine echte Anlage, dass sie Pumpen und Mischer kurz bewegt. Die Priorität ist nicht überliefert."""


async def test_api_version_wird_gelesen(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    assert await client.async_get_api_version() == "1.2"


async def test_fehlende_api_version_ist_kein_fehler(hass):
    hass.session.fail_uris = {"/user/api"}
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    assert await client.async_get_api_version() is None


async def test_aktive_fehler_werden_gelesen(hass):
    hass.session.errors_xml = FEHLER_XML
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    fehler = await client.async_get_errors()

    assert len(fehler) == 2
    assert fehler[0].fub == "Kessel"
    assert fehler[0].msg == "Wasserdruck zu niedrig 0,00 bar"
    assert fehler[0].priority == "Error"
    assert "nachfüllen" in fehler[0].text
    assert set(fehler[0].as_dict()) == {
        "funktionsblock",
        "meldung",
        "prioritaet",
        "zeit",
        "hinweis",
    }


async def test_funktionsblock_ohne_fehler_liefert_nichts(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    assert await client.async_get_errors() == []


async def test_varinfo_liefert_die_gueltigen_zustaende(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    info = await client.async_get_varinfo("/120/10101/0/0/12080")

    assert info["valid_values"] == ["Aus", "Heizbetrieb"]
    assert info["raw_values"] == {"Aus": "949", "Heizbetrieb": "950"}
    assert info["writable"] is True
    assert info["type"] == "TEXT"


async def test_varinfo_meldet_nicht_schreibbare_werte_als_solche(hass):
    """Ein Messwert darf nicht als beschreibbar durchgehen."""
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    info = await client.async_get_varinfo("/264/10891/0/11109/0")

    assert info["writable"] is False
    assert info["valid_values"] == []


async def test_varinfo_fehlt_auf_aelteren_anlagen(hass):
    hass.session.varinfo_unterstuetzt = False
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    assert await client.async_get_varinfo("/1/2/3/4/5") is None


async def test_variablensatz_liefert_alle_werte_in_einer_anfrage(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris = ["/120/10101/0/11109/0", "/120/10101/0/11160/0"]
    await client.async_create_varset("testsatz", uris)

    vorher = hass.session.count
    werte = await client.async_get_varset("testsatz")

    assert set(werte) == set(uris)
    assert hass.session.count - vorher == 1
    assert werte[uris[0]].display == pytest.approx(55.5)


async def test_verschwundener_variablensatz_meldet_sich_deutlich(hass):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    with pytest.raises(ETAApiError):
        await client.async_get_varset("gibtesnicht")


@pytest.mark.parametrize("prioritaet", ["Error", "Warning", "Message", ""])
async def test_der_blockierschutz_ist_keine_stoerung(hass, prioritaet):
    """Dafür zählt der Wortlaut. Alles andere bleibt eine Störung, auch mit geringer Priorität."""
    hass.session.errors_xml = BLOCKIERSCHUTZ_XML.replace("Warning", prioritaet)
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    (meldung,) = await client.async_get_errors()
    assert meldung.msg == BLOCKIERSCHUTZ
    assert meldung.ist_stoerung is False

    hass.session.errors_xml = FEHLER_XML.replace("Error", prioritaet or "Error")
    assert all(meldung.ist_stoerung for meldung in await client.async_get_errors())
