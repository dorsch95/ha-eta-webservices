"""Einzelraumregelung: je Raum ein eigener Fühler, ein eigener Sollwert und ein eigenes Ventil.

Nummern und Kennungen der Blöcke stammen von einer gemeldeten Anlage mit
elf Räumen, Webservices 1.1. Sie kennt /user/varinfo nicht und sagt
deshalb nicht vorher, ob sich ein Sollwert verstellen lässt.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import xmltodict
from homeassistant.components.climate import ClimateEntityFeature, HVACAction
from homeassistant.exceptions import HomeAssistantError

from eta_heating_ws import climate as climate_platform
from eta_heating_ws import entitaet_vorgesehen, raeume
from eta_heating_ws import switch as switch_platform
from eta_heating_ws.bloecke import bloecke_im_menue, einrichtung, vorschlagen
from eta_heating_ws.const import CONF_RAUM_SOLL_ABGELEHNT
from eta_heating_ws.uebersicht import anlage
from eta_heating_ws.uri_discovery import _resolve_fubs_by_role, raum_nach_nummer

from .conftest import FIXTURES, FakeConfigEntry, load_menu
from .test_hackgut import einrichten
from .test_logbuch import eintraege

RAUM = (FIXTURES / "fub_raum.xml").read_text(encoding="utf-8")
HEIZKREIS = (FIXTURES / "fub_raumheizkreis.xml").read_text(encoding="utf-8")
SOLL = "/120/10442/0/0/12127"


def menue(*namen: str) -> str:
    raeume_ = [
        RAUM.replace('name="Raum">', f'name="{name}">', 1).replace("/120/10441", f"/120/{10440 + nummer}")
        for nummer, name in enumerate(namen, start=1)
    ]
    ohne_heizkreis = xmltodict.parse(load_menu())
    fubs = ohne_heizkreis["eta"]["menu"]["fub"]
    ohne_heizkreis["eta"]["menu"]["fub"] = [f for f in fubs if "/1010" not in f["@uri"]]
    return xmltodict.unparse(ohne_heizkreis).replace("</menu>", f"{HEIZKREIS}{''.join(raeume_)}</menu>")


def werte(hass, nummer: int, ist: str, soll: str, ventil: str, zustand: str = "Bereit") -> None:
    block = f"/120/{10440 + nummer}/0/0"
    for kennung, wert, einheit, faktor in (("12634", ist, "°C", 10), ("12925", ventil, "%", 1)):
        hass.session.werte[f"{block}/{kennung}"] = {
            "value": str(round(float(wert) * faktor)), "str_value": wert.replace(".", ","), "unit": einheit, "scale": str(faktor),
        }
    hass.session.geschrieben[f"{block}/12127"] = str(round(float(soll) * 10))
    hass.session.texte[f"{block}/19412"] = zustand


@pytest.fixture
async def anlage_mit_raeumen(hass, monkeypatch):
    """Eine alte Regelung mit zwei Räumen, wie frisch eingerichtet."""
    hass.session.menu = menue("Wohnen", "Essen")
    hass.session.varinfo_unterstuetzt = False
    werte(hass, 1, "21.4", "21.0", "0")
    werte(hass, 2, "18.2", "20.0", "100", "Heizen")

    async def version(self):
        return "1.1"

    monkeypatch.setattr("eta_heating_ws.api.ETAApiClient.async_get_api_version", version)
    bloecke = bloecke_im_menue(xmltodict.parse(hass.session.menu))
    komponenten, namen, adressen = einrichtung(bloecke, vorschlagen(bloecke))
    return FakeConfigEntry(
        data={
            "host": "192.0.2.10", "port": 8080, "components": komponenten,
            "fub_names": namen, "fub_adressen": adressen, "fehlende_ausblenden": True,
        }
    )


async def thermostate(hass, eintrag):
    coordinator, sensoren = await einrichten(hass, eintrag)
    alle: list = []
    await climate_platform.async_setup_entry(hass, eintrag, alle.extend)
    for einer in alle:
        einer.hass = hass
        einer.async_write_ha_state = lambda: None
    hass.session.gesetzte_werte.clear()
    return coordinator, sensoren, {einer.translation_key: einer for einer in alle}


@pytest.fixture
def schnell(monkeypatch, ohne_nachlesen):
    monkeypatch.setattr(switch_platform, "NACHLESEN", (0.01, 0.03))
    monkeypatch.setattr(switch_platform, "VERWERFEN_FRUEHESTENS", 0.03)
    monkeypatch.setattr(climate_platform, "HINWEIS_DAUER", 0)


def test_nummern_der_raeume():
    assert raum_nach_nummer("/120/10441") == "raum1"
    assert raum_nach_nummer("/120/10456") == "raum16"
    for keiner in ("/120/10440", "/120/10457", "/120/10481", "/120/abc", "", None):
        assert raum_nach_nummer(keiner) is None


async def test_jeder_raum_zeigt_seine_eigenen_werte(hass, anlage_mit_raeumen):
    coordinator, sensoren, _ = await thermostate(hass, anlage_mit_raeumen)
    assert coordinator.raeume == ["raum1", "raum2"]
    gezeigt = {key: s.native_value for key, s in sensoren.items() if key.startswith("raum")}
    assert gezeigt == {
        "raum1_temperatur": 21.4, "raum1_soll": 21.0, "raum1_ventil": 0.0, "raum1_zustand": "Bereit",
        "raum2_temperatur": 18.2, "raum2_soll": 20.0, "raum2_ventil": 100.0, "raum2_zustand": "Heizen",
    }
    assert coordinator.name_am_display("raum2") == "Essen"
    assert hass.session.gesetzte_werte == [], "beim Einrichten wird nichts geschrieben"


async def test_was_ein_raum_nicht_nutzt_entfaellt(hass, anlage_mit_raeumen):
    hass.session.werte["/120/10442/0/0/12925"] = {"value": "0", "str_value": "xxx", "unit": ""}
    _, sensoren, _ = await thermostate(hass, anlage_mit_raeumen)
    assert "raum2_ventil" not in sensoren and "raum1_ventil" in sensoren


async def test_raeume_stehen_weder_in_der_uebersicht_noch_in_der_einrichtung(hass, anlage_mit_raeumen):
    await thermostate(hass, anlage_mit_raeumen)
    teile = [teil["id"] for teil in anlage(hass, anlage_mit_raeumen)["teile"]]
    assert "hk1" in teile and not [teil for teil in teile if teil.startswith("raum")]
    assert not [b for b in bloecke_im_menue(xmltodict.parse(hass.session.menu)) if "/1044" in b.uri]


async def test_der_gemeinsame_heizkreis_meldet_seine_pumpe(hass, anlage_mit_raeumen):
    hass.session.texte["/120/10481/0/0/13922"] = "Ein"
    coordinator, sensoren, _ = await thermostate(hass, anlage_mit_raeumen)
    assert coordinator.discovered_uris["heizkreis_anforderung"] == "/120/10481/0/0/13922"
    assert sensoren["heizkreis_anforderung"].native_value == "Ein"
    assert coordinator.raum_heizkreis() == "hk1"


async def test_die_karte_bekommt_jeden_raum_mit_namen(hass, anlage_mit_raeumen, monkeypatch):
    await thermostate(hass, anlage_mit_raeumen)
    monkeypatch.setattr(
        raeume, "entitaeten",
        lambda hass, entry_id: {
            "raum1_temperatur": "sensor.a", "raum1_thermostat": "climate.a", "raum2_soll": "sensor.b",
            "heizkreis_vorlauf": "sensor.v", "heizkreis_anforderung": "sensor.p", "verbindung": "binary_sensor.v",
        },
    )
    assert raeume.anlage(hass, anlage_mit_raeumen) == {
        "eintrag": anlage_mit_raeumen.entry_id,
        "titel": "ETA Heizung",
        "raeume": [
            {"id": "raum1", "name": "Wohnen", "temperatur": "sensor.a", "thermostat": "climate.a"},
            {"id": "raum2", "name": "Essen", "soll": "sensor.b"},
        ],
        "vorlauf": "sensor.v",
        "pumpe": "sensor.p",
        "verbindung": "binary_sensor.v",
    }


async def test_ohne_raeume_gibt_es_nichts(hass, entry):
    await einrichten(hass, entry)
    assert raeume.anlage(hass, entry) is None


async def test_an_einer_alten_regelung_wird_der_sollwert_mit_ihrem_faktor_geschrieben(hass, anlage_mit_raeumen):
    coordinator, _, alle = await thermostate(hass, anlage_mit_raeumen)
    essen = alle["raum2_thermostat"]
    assert essen.supported_features == ClimateEntityFeature.TARGET_TEMPERATURE
    assert essen.current_temperature == 18.2 and essen.target_temperature == 20.0
    assert essen.hvac_action == HVACAction.HEATING
    assert alle["raum1_thermostat"].hvac_action == HVACAction.IDLE
    await essen.async_set_temperature(temperature=21.5)
    assert hass.session.gesetzte_werte == [(SOLL, "215")]
    assert essen.target_temperature == 21.5
    assert eintraege(hass)[-1]["message"].startswith("von 20 °C auf 21,5 °C gestellt")
    assert CONF_RAUM_SOLL_ABGELEHNT not in anlage_mit_raeumen.options


@pytest.mark.parametrize("wert", [9.5, 30.5, 200])
async def test_ausserhalb_des_bereichs_wird_nichts_geschrieben(hass, anlage_mit_raeumen, wert):
    _, _, alle = await thermostate(hass, anlage_mit_raeumen)
    with pytest.raises(HomeAssistantError, match="nur zwischen 10 und 30"):
        await alle["raum2_thermostat"].async_set_temperature(temperature=wert)
    assert hass.session.gesetzte_werte == []


async def test_ohne_einheit_wird_nicht_geschrieben(hass, anlage_mit_raeumen):
    coordinator, _, alle = await thermostate(hass, anlage_mit_raeumen)

    async def striche(uri):
        return {"text": "---", "roh": "0"}

    coordinator.client.async_get_rohwert = striche
    with pytest.raises(HomeAssistantError, match="gerade keinen Sollwert"):
        await alle["raum2_thermostat"].async_set_temperature(temperature=21)
    assert hass.session.gesetzte_werte == []


async def test_lehnt_die_alte_regelung_ab_bleibt_es_beim_anzeigen(hass, anlage_mit_raeumen):
    coordinator, _, alle = await thermostate(hass, anlage_mit_raeumen)
    essen = alle["raum2_thermostat"]
    hass.session.schreiben_erlaubt = False
    with pytest.raises(HomeAssistantError, match="lässt den Sollwert der Räume nicht verstellen"):
        await essen.async_set_temperature(temperature=21)
    assert essen.target_temperature == 20.0
    assert anlage_mit_raeumen.options[CONF_RAUM_SOLL_ABGELEHNT] is True
    for einer in (essen, alle["raum1_thermostat"]):
        assert einer.supported_features == ClimateEntityFeature(0), "die Heizung lehnt es für alle Räume ab"
    hass.session.schreiben_erlaubt = True
    _, _, nachher = await thermostate(hass, anlage_mit_raeumen)
    assert nachher["raum2_thermostat"].supported_features == ClimateEntityFeature(0), "auch nach einem Neustart"


@pytest.mark.parametrize("antwort", ["zeit", "bereich"])
async def test_ein_aussetzer_oder_eine_grenze_nimmt_das_verstellen_nicht_weg(hass, anlage_mit_raeumen, antwort):
    from eta_heating_ws.api import ETAAntwortError, ETAApiError

    coordinator, _, alle = await thermostate(hass, anlage_mit_raeumen)

    async def scheitert(uri, wert):
        raise ETAApiError("Zeitüberschreitung") if antwort == "zeit" else ETAAntwortError("abgelehnt: Value out of range")

    coordinator.client.async_set_value = scheitert
    with pytest.raises(HomeAssistantError):
        await alle["raum2_thermostat"].async_set_temperature(temperature=21)
    assert CONF_RAUM_SOLL_ABGELEHNT not in anlage_mit_raeumen.options
    assert alle["raum2_thermostat"].supported_features == ClimateEntityFeature.TARGET_TEMPERATURE


async def test_annahme_ohne_wirkung_zaehlt_als_ablehnung(hass, anlage_mit_raeumen, schnell):
    coordinator, _, alle = await thermostate(hass, anlage_mit_raeumen)
    essen = alle["raum2_thermostat"]

    async def nimmt_nur_an(uri, wert):
        return None

    coordinator.client.async_set_value = nimmt_nur_an
    await essen.async_set_temperature(temperature=22)
    assert essen.target_temperature == 22.0
    await essen._kontrolle
    assert essen.target_temperature == 20.0
    assert anlage_mit_raeumen.options[CONF_RAUM_SOLL_ABGELEHNT] is True
    assert "nicht übernommen" in eintraege(hass)[-1]["message"]


async def test_uebernimmt_sie_ihn_bleibt_das_verstellen(hass, anlage_mit_raeumen, schnell):
    _, _, alle = await thermostate(hass, anlage_mit_raeumen)
    essen = alle["raum2_thermostat"]
    await essen.async_set_temperature(temperature=22)
    await essen._kontrolle
    assert essen.target_temperature == 22.0 and essen._erwartet is None
    assert CONF_RAUM_SOLL_ABGELEHNT not in anlage_mit_raeumen.options


@pytest.mark.parametrize("schreibbar", [True, False])
async def test_eine_neue_regelung_sagt_selbst_ob_es_geht(hass, anlage_mit_raeumen, monkeypatch, schreibbar):
    async def version(self):
        return "1.2"

    monkeypatch.setattr("eta_heating_ws.api.ETAApiClient.async_get_api_version", version)
    hass.session.varinfo_unterstuetzt = True
    hass.session.schreibbar = schreibbar
    anlage_mit_raeumen.options = {CONF_RAUM_SOLL_ABGELEHNT: True}
    _, _, alle = await thermostate(hass, anlage_mit_raeumen)
    essen = alle["raum2_thermostat"]
    assert bool(essen.supported_features) is schreibbar
    if schreibbar:
        await essen.async_set_temperature(temperature=19)
        assert hass.session.gesetzte_werte == [(SOLL, "190")]


def test_raeume_werden_beim_aufraeumen_nicht_geloescht():
    """Ob es sie gibt, weiß nur die Anlage. Ein Aussetzer darf keine Entität löschen."""
    for key in ("raum1_temperatur", "raum16_zustand", "raum3_thermostat"):
        assert entitaet_vorgesehen(key, ["kessel"], True) is True


@pytest.mark.parametrize(
    ("gespeichert", "bloecke", "gefunden"),
    [
        ({"pufferflex": "PufferFlex"}, {"/120/10601": "Puf"}, "/120/10601"),
        ({"pufferflex": "Puffer"}, {"/120/10251": "Speicher"}, "/120/10251"),
        ({"pufferflex": "PufferFlex"}, {"/120/10601": "Puf", "/120/10602": "Puf 2"}, None),
        ({"pufferflex": "Mein Puffer"}, {"/120/10601": "Puf"}, None),
        ({"pufferflex": "PufferFlex", "pufferflex2": "PufferFlex 2"}, {"/120/10601": "Puf"}, None),
        ({"pufferflex": "PufferFlex", "pufferflex2": "PufferFlex 2"}, {"/120/10601": "PufferFlex", "/120/10602": "Oben"}, "/120/10602"),
        ({"kessel": "Kessel"}, {"/120/10601": "Puf"}, None),
        ({"lager": "Lager"}, {"/120/10201": "Silo"}, "/120/10201"),
    ],
)
def test_ein_umbenannter_block_wird_nur_gefunden_wenn_es_eindeutig_ist(gespeichert, bloecke, gefunden):
    fubs = [{"@uri": uri, "@name": name} for uri, name in bloecke.items()]
    letzte = list(gespeichert)[-1]
    treffer = _resolve_fubs_by_role(fubs, gespeichert).get(letzte)
    assert (treffer or {}).get("@uri") == gefunden


@pytest.mark.parametrize(("status", "bleibt"), [(400, True), (200, True)])
async def test_eine_grenze_nimmt_das_verstellen_auch_mit_http_400_nicht_weg(hass, anlage_mit_raeumen, status, bleibt):
    from .conftest import FakeResponse

    _, _, alle = await thermostate(hass, anlage_mit_raeumen)
    hass.session._wert_setzen = lambda url, daten: FakeResponse(
        '<eta version="1.0"><error uri="/user/var">Value out of range</error></eta>', status=status
    )
    with pytest.raises(HomeAssistantError, match="out of range"):
        await alle["raum2_thermostat"].async_set_temperature(temperature=21)
    assert (CONF_RAUM_SOLL_ABGELEHNT not in anlage_mit_raeumen.options) is bleibt


@pytest.mark.parametrize("wo", ["lesen", "lesen_unbekannt", "schreiben_500"])
async def test_nur_eine_antwort_auf_das_schreiben_zaehlt_als_ablehnung(hass, anlage_mit_raeumen, wo):
    """Ein Aussetzer beim Lesen davor oder eine Anlage, die gerade nicht kann, nimmt das Verstellen nicht weg."""
    from eta_heating_ws.api import ETAAntwortError, ETANotFoundError

    from .conftest import FakeResponse

    coordinator, _, alle = await thermostate(hass, anlage_mit_raeumen)

    async def liest_nicht(uri):
        raise ETAAntwortError("HTTP 503", 503) if wo == "lesen" else ETANotFoundError("nicht bekannt")

    if wo == "schreiben_500":
        hass.session._wert_setzen = lambda url, daten: FakeResponse("", status=500)
    else:
        coordinator.client.async_get_rohwert = liest_nicht
    hass.session.gesetzte_werte.clear()
    with pytest.raises(HomeAssistantError, match="konnte nicht gesetzt werden"):
        await alle["raum2_thermostat"].async_set_temperature(temperature=21)
    assert CONF_RAUM_SOLL_ABGELEHNT not in anlage_mit_raeumen.options
    assert alle["raum2_thermostat"].supported_features == ClimateEntityFeature.TARGET_TEMPERATURE
    assert hass.session.gesetzte_werte == []


@pytest.mark.parametrize(("abschnitt", "bleibt"), [("abfrage", True), ("schalten", False)])
def test_unter_schalten_speichern_bietet_das_verstellen_wieder_an(monkeypatch, abschnitt, bleibt):
    from eta_heating_ws import config_flow as modul

    monkeypatch.setattr(modul.ETAOptionsFlow, "_current", property(lambda self: {CONF_RAUM_SOLL_ABGELEHNT: True}))
    monkeypatch.setattr(modul.ETAOptionsFlow, "async_create_entry", lambda self, title, data: data)
    flow = modul.ETAOptionsFlow()
    flow._abschnitt = abschnitt
    assert (CONF_RAUM_SOLL_ABGELEHNT in flow._fertig({})) is bleibt
