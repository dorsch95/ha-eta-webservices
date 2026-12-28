"""Tests für die namensbasierte URI-Erkennung."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
import xmltodict

from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.bloecke import bloecke_im_menue, einrichtung, vorschlagen
from eta_heating_ws.const import SENSORS
from eta_heating_ws.uri_discovery import TWIN_SCHLUESSEL, async_discover_uris

from .conftest import FIXTURES, ohne_objekt


async def discover(hass, overrides=None):
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    return await async_discover_uris(client, overrides or {})


async def test_kernwerte_werden_gefunden(hass):
    uris, _ = await discover(hass)
    assert uris["kessel_temperatur"].startswith("/")
    assert "aussentemperatur" in uris
    assert uris["kessel_temperatur"] != uris["aussentemperatur"]


async def test_pufferfuehler_werden_durchnummeriert(hass):
    _, indices = await discover(hass)
    assert indices
    assert indices == sorted(indices)
    assert indices[0] == 1


async def test_umbenannter_funktionsblock_wird_gefunden(hass, menu_xml):
    hass.session.menu = menu_xml.replace('<fub uri="/264/10891" name="Kessel">', '<fub uri="/264/10891" name="Pelletskessel">')
    uris, _ = await discover(hass, {"kessel": "Pelletskessel"})
    assert "kessel_temperatur" in uris


async def test_falscher_fub_name_liefert_keine_kesselwerte(hass, menu_xml):
    hass.session.menu = menu_xml.replace('<fub uri="/264/10891" name="Kessel">', '<fub uri="/264/10891" name="Pelletskessel">')
    uris, _ = await discover(hass, {"kessel": "Kessel"})
    assert "kessel_temperatur" not in uris


async def test_heizkreis_mit_leerzeichen_trotz_vorbelegung(hass, menu_xml):
    """Das Display zeigt "HK 2", das Formular hat "HK2" gespeichert."""
    hass.session.menu = menu_xml.replace('name="HK2"', 'name="HK 2"')
    uris, _ = await discover(hass, {"hk": "HK1", "hk2": "HK2"})
    assert uris["heizkreis2_vorlauf"] == "/120/10102/0/11060/0"
    assert uris["heizkreis_vorlauf"].startswith("/120/10101/")


@pytest.mark.parametrize("name", ["HK", "HK1", "HK 1"])
async def test_erster_heizkreis_in_jeder_schreibweise(hass, menu_xml, name):
    hass.session.menu = menu_xml.replace(
        '<fub uri="/120/10101" name="HK">', f'<fub uri="/120/10101" name="{name}">'
    )
    uris, _ = await discover(hass, {"hk": "HK"})
    assert uris["heizkreis_vorlauf"] == "/120/10101/0/11060/0"


async def test_eigener_name_hat_keinen_ausweichnamen(hass, menu_xml):
    hass.session.menu = menu_xml.replace('name="HK2"', 'name="HK 2"')
    uris, _ = await discover(hass, {"hk2": "Wohnung"})
    assert "heizkreis2_vorlauf" not in uris


async def test_warmwasserspeicher_statt_frischwassermodul(hass, menu_xml):
    """Ein reiner Speicher heißt "WW", sein Fühler "Warmwasserspeicher"."""
    hass.session.menu = menu_xml.replace(
        '<fub uri="/79/10531" name="FWM">', '<fub uri="/79/10531" name="WW">'
    ).replace('name="Warmwasser">', 'name="Warmwasserspeicher">')
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    ueber_kennung = set()
    uris, _ = await async_discover_uris(client, {"fwm": "FWM"}, ueber_kennung)
    assert uris["fwm_warmwasser"] == "/79/10531/0/11148/0"
    assert "fwm_warmwasser" not in ueber_kennung


STUECKHOLZ_KESSEL = """<fub uri="/264/10301" name="Kessel">
<object uri="/264/10301/0/0/10990" name="Eingänge">
<object uri="/264/10301/0/11109/0" name="Kessel"/>
<object uri="/264/10301/0/11160/0" name="Rücklauf"/>
</object>
<object uri="/264/10301/0/0/12010" name="Zählerstände">
<object uri="/264/10301/0/0/12153" name="Volllaststunden"/>
</object>
<object uri="/264/10301/0/0/19402" name="Kessel">
<object uri="/264/10301/0/0/12000" name="Kessel-Zustand detailliert"/>
</object>
</fub>
"""
"""Der Stückholzteil eines SH TWIN: kein Verbrauch, kein Pelletsbehälter."""


def twin_menue(menu_xml):
    """Der Pelletkessel der Testanlage wird zum Block "Twin" am Stückholzkessel."""
    return menu_xml.replace(
        '<fub uri="/264/10891" name="Kessel">',
        STUECKHOLZ_KESSEL + '<fub uri="/264/10891" name="Twin">',
    )


async def test_twin_liefert_die_pelletwerte(hass, menu_xml):
    hass.session.menu = twin_menue(menu_xml)
    uris, _ = await discover(hass, {"kessel": "Kessel", "twin": "Twin"})
    assert uris["pellet_gesamtverbrauch"] == "/264/10891/0/0/12016"
    assert uris["pellet_tagesbehälter"] == "/264/10891/0/0/12011"
    assert uris["aschebox_verbrauch"] == "/264/10891/0/0/12013"
    assert uris["entaschung_verbrauch"] == "/264/10891/0/0/12012"
    assert uris["aschebox_schwelle"] == "/264/10891/0/0/12120"
    assert uris["kessel_temperatur"] == "/264/10301/0/11109/0"
    assert uris["kessel_zustand"] == "/264/10301/0/0/12000"


async def test_pelletteil_mit_den_menuepunkten_einer_gemeldeten_anlage(hass, menu_xml):
    """Der Block steht verkürzt in fixtures/fub_twin.xml und ist am Display umbenannt."""
    pelletteil = (FIXTURES / "fub_twin.xml").read_text(encoding="utf-8").replace('name="Twin"', 'name="Pellets"')
    hass.session.menu = re.sub(
        r'<fub uri="/264/10891" name="Kessel">.*?</fub>', STUECKHOLZ_KESSEL + pelletteil, menu_xml, flags=re.DOTALL
    ).replace("/264/10201", "/40/10211").replace('name="Lager"', 'name="Silo"')
    bloecke = bloecke_im_menue(xmltodict.parse(hass.session.menu))
    komponenten, namen, adressen = einrichtung(bloecke, vorschlagen(bloecke))
    assert {"kessel", "twin", "lager"} <= set(komponenten)

    uris, _ = await async_discover_uris(ETAApiClient(hass, hass.session, "192.0.2.10", 8080), namen, fub_adressen=adressen)

    assert {key: uris[key] for key in TWIN_SCHLUESSEL} == {
        "pellet_gesamtverbrauch": "/40/10401/0/0/12016",
        "pellet_tagesbehälter": "/40/10401/0/0/12011",
        "entaschung_verbrauch": "/40/10401/0/0/12012",
        "aschebox_verbrauch": "/40/10401/0/0/12013",
        "aschebox_schwelle": "/40/10401/0/0/12120",
    }
    assert uris["lager_vorrat"] == "/40/10211/0/0/12015"
    assert uris["kessel_temperatur"] == "/264/10301/0/11109/0"


@pytest.mark.parametrize(
    ("namen", "gefunden"),
    [({"sys": "Sys"}, True), ({}, True), ({"sys": "Draußen"}, False)],
    ids=["Standardname gespeichert", "nichts gespeichert", "eigener Name"],
)
async def test_aussentemperatur_auch_wenn_ihr_block_umbenannt_ist(hass, menu_xml, namen, gefunden):
    """Ein eigener Name gilt dagegen allein, wie bei allen anderen Teilen."""
    hass.session.menu = menu_xml.replace('name="Sys"', 'name="Technik"')
    assert hass.session.menu != menu_xml
    uris, _ = await discover(hass, namen)
    assert ("aussentemperatur" in uris) is gefunden


async def test_bei_zwei_umbenannten_bloecken_bleibt_die_aussentemperatur_offen(hass, menu_xml):
    block = re.search(r'<fub uri="[^"]*/10241" name="Sys">.*?</fub>', menu_xml, re.DOTALL).group(0)
    umbenannt = block.replace('name="Sys"', 'name="Technik"')
    hass.session.menu = menu_xml.replace(block, umbenannt + umbenannt.replace("/10241", "/10242").replace("Technik", "Modul"))
    uris, _ = await discover(hass, {"sys": "Sys"})
    assert "aussentemperatur" not in uris


async def test_ohne_twin_auswahl_keine_pelletwerte(hass, menu_xml):
    hass.session.menu = twin_menue(menu_xml)
    uris, _ = await discover(hass, {"kessel": "Kessel"})
    assert "pellet_gesamtverbrauch" not in uris
    assert "pellet_tagesbehälter" not in uris
    assert uris["kessel_temperatur"] == "/264/10301/0/11109/0"


async def test_twin_auswahl_ohne_twin_block_nimmt_den_kessel(hass):
    uris, _ = await discover(hass, {"kessel": "Kessel", "twin": "Twin"})
    assert uris["pellet_gesamtverbrauch"] == "/264/10891/0/0/12016"


SOLAR_ERTRAG = """<object uri="/120/10221/0/0/12379" name="Leistung">
<object uri="/120/10221/0/0/12349" name="Wärmemenge"/>
<object uri="/120/10221/0/0/12350" name="Ertrag heute"/>
<object uri="/120/10221/0/0/12769" name="Ertrag gestern"/>
</object>
"""
"""Der Zweig, den nur eine Solaranlage mit Wärmemengenmessung hat."""

SOLAR_AUSGAENGE = """<object uri="/120/10221/0/0/10991" name="Ausgänge">
<object uri="/120/10221/0/11142/0" name="Kollektorpumpe">
<object uri="/120/10221/0/11142/2001" name="Anforderung"/>
<object uri="/120/10221/0/11142/2002" name="Zustand"/>
</object>
</object>
"""
"""Die Ausgänge der Solaranlage, wie sie im Menübaum einer echten Anlage stehen."""


async def test_abgastemperatur_heisst_am_kessel_abgas_wendekammer(hass):
    """So steht der Fühler im Menübaum der echten Anlage unter "Eingänge"."""
    uris, _ = await discover(hass)
    assert uris["abgas_temperatur"] == "/264/10891/0/11693/0"


async def test_abgastemperatur_auch_unter_dem_namen_abgas(hass, menu_xml):
    hass.session.menu = menu_xml.replace(
        '<object uri="/264/10891/0/11693/0" name="Abgas Wendekammer">',
        '<object uri="/264/10891/0/11693/0" name="Abgas">',
    )
    uris, _ = await discover(hass)
    assert uris["abgas_temperatur"] == "/264/10891/0/11693/0"


async def test_kessel_ohne_abgasfuehler_bekommt_keinen_sensor(hass, entry, menu_xml):
    """Kein Platzhalter mit "-": Der Wert gehört nicht zu den Karten."""
    from eta_heating_ws.coordinator import build_sensor_defs

    hass.session.menu = ohne_objekt(menu_xml, "/264/10891/0/11693/0", "/264/10891/0/0/14741")
    uris, fuehler = await discover(hass)

    assert "abgas_temperatur" not in uris
    assert "abgas_temperatur" not in build_sensor_defs(uris, fuehler, ["kessel"])


async def test_volllaststunden_des_kessels(hass, menu_xml):
    """Am Display unter Kessel > Zählerstände - so steht es im Menübaum mehrerer Anlagen."""
    from eta_heating_ws.coordinator import build_sensor_defs

    hass.session.menu = menu_xml.replace(
        '<object uri="/264/10891/0/0/12016" name="Gesamtverbrauch"/>',
        '<object uri="/264/10891/0/0/12016" name="Gesamtverbrauch"/>'
        '<object uri="/264/10891/0/0/12153" name="Volllaststunden"/>'
        '<object uri="/264/10891/0/0/12404" name="Volllaststunden seit Wartung"/>',
    )
    uris, fuehler = await discover(hass)

    assert uris["kessel_volllaststunden"] == "/264/10891/0/0/12153"
    assert "kessel_volllaststunden" in build_sensor_defs(uris, fuehler, ["kessel"])


WAERME_UND_STROM = (
    '<object uri="/264/10891/14877/0/0" name="Wärmemessung">'
    '<object uri="/264/10891/14877/0/14131" name="Name des Wärmezählers"/>'
    '<object uri="/264/10891/14877/0/2287" name="Leistung"/>'
    '<object uri="/264/10891/14877/0/2273" name="Energie"/>'
    '<object uri="/264/10891/14877/0/2271" name="Vorlauf"/>'
    '<object uri="/264/10891/14877/0/12350" name="Ertrag heute"/>'
    '<object uri="/264/10891/14877/0/12769" name="Ertrag gestern"/>'
    "</object>"
    '<object uri="/264/10891/0/0/15133" name="elektrische Leistungsmessung">'
    '<object uri="/264/10891/0/0/14943" name="Gesamtenergie elektrisch Kessel"/>'
    '<object uri="/264/10891/0/0/14945" name="Gesamtenergie elektrisch Heizungsumfeld"/>'
    "</object>"
)
"""So stehen Wärmemessung und Strommessung im Menübaum der Anlage des Nutzers (ePE, Kessel > Zählerstände)."""


async def test_waerme_und_strom_am_kessel_werden_gefunden(hass, menu_xml):
    from eta_heating_ws.coordinator import build_sensor_defs

    hass.session.menu = menu_xml.replace(
        '<object uri="/264/10891/0/0/12016" name="Gesamtverbrauch"/>',
        '<object uri="/264/10891/0/0/12016" name="Gesamtverbrauch"/>' + WAERME_UND_STROM,
    )
    uris, fuehler = await discover(hass)

    assert uris["kessel_waermeleistung"] == "/264/10891/14877/0/2287"
    assert uris["kessel_waermemenge"] == "/264/10891/14877/0/2273"
    assert uris["kessel_ertrag_heute"] == "/264/10891/14877/0/12350"
    assert uris["kessel_strom"] == "/264/10891/0/0/14943"
    assert uris["umfeld_strom"] == "/264/10891/0/0/14945"
    defs = build_sensor_defs(uris, fuehler, ["kessel"])
    for key in ("kessel_waermeleistung", "kessel_waermemenge", "kessel_ertrag_heute", "kessel_strom", "umfeld_strom"):
        assert key in defs, key


async def test_strom_und_waerme_nehmen_eine_passende_einheit_der_anlage(hass, entry):
    """Meldet die Anlage Wh, gilt Wh - eine unpassende Einheit ersetzt die feste nicht."""
    from eta_heating_ws.sensor import ETAMeasurementSensor

    from .test_sensors import setup_integration

    coordinator, _ = await setup_integration(hass, entry)
    info = {**SENSORS["kessel_strom"]}
    coordinator.data["kessel_strom"] = SimpleNamespace(is_text=False, unit="Wh", value=1.0, dec_places=0)
    assert ETAMeasurementSensor(coordinator, "kessel_strom", info).native_unit_of_measurement == "Wh"
    coordinator.data["kessel_strom"] = SimpleNamespace(is_text=False, unit="%", value=1.0, dec_places=0)
    assert ETAMeasurementSensor(coordinator, "kessel_strom", info).native_unit_of_measurement == "kWh"


@pytest.mark.parametrize(
    ("energie", "leistung", "ertrag"),
    [("1234", 0.0, 7.0), ("xxx", None, None)],
    ids=["misst seine Wärme", "ohne Wärmemessung"],
)
async def test_leistung_und_ertrag_hinter_xxx_gelten_nur_mit_waermemessung(hass, entry, menu_xml, energie, leistung, ertrag):
    """Misst der Kessel seine Wärme, blendet die Heizung beide nur aus. Ohne Messung zeigt sie auch die Energie als "xxx"."""
    from .test_sensors import setup_integration

    zaehler = "/264/10891/14877/0"
    hass.session.menu = menu_xml.replace(
        '<object uri="/264/10891/0/0/12016" name="Gesamtverbrauch"/>',
        '<object uri="/264/10891/0/0/12016" name="Gesamtverbrauch"/>' + WAERME_UND_STROM,
    )
    hass.session.werte |= {
        f"{zaehler}/2273": {"value": "1234", "str_value": energie, "unit": "" if energie == "xxx" else "kWh"},
        f"{zaehler}/2287": {"value": "0", "str_value": "xxx", "unit": ""},
        f"{zaehler}/12350": {"value": "7", "str_value": "xxx", "unit": ""},
    }
    coordinator, _ = await setup_integration(hass, entry)
    for _ in range(2):
        assert coordinator.data["kessel_waermeleistung"].display == leistung
        assert coordinator.data["kessel_ertrag_heute"].display == ertrag
        assert coordinator.data["kessel_waermemenge"].display == (None if energie == "xxx" else 1234.0)
        await coordinator.async_refresh()
    assert coordinator.sensor_status("kessel_waermeleistung") == ("ok" if leistung == 0 else "kein_messwert")


async def test_ohne_waerme_und_strommessung_keine_sensoren(hass):
    """Ältere Anlagen messen weder Strom noch Wärme - dann gibt es dafür nichts, auch keinen Platzhalter."""
    from eta_heating_ws.coordinator import build_sensor_defs

    uris, fuehler = await discover(hass)
    defs = build_sensor_defs(uris, fuehler, ["kessel"])

    for key in ("kessel_waermeleistung", "kessel_waermemenge", "kessel_ertrag_heute", "kessel_strom", "umfeld_strom"):
        assert key not in uris, key
        assert key not in defs, key


async def test_kessel_ohne_volllaststunden_bekommt_keinen_sensor(hass):
    from eta_heating_ws.coordinator import build_sensor_defs

    uris, fuehler = await discover(hass)

    assert "kessel_volllaststunden" not in uris
    assert "kessel_volllaststunden" not in build_sensor_defs(uris, fuehler, ["kessel"])


async def test_solarwerte_werden_gefunden(hass):
    uris, _ = await discover(hass)
    assert uris["solar_kollektor"] == "/120/10221/0/11139/0"
    assert uris["solar_leistung"] == "/120/10221/0/0/12379"
    assert uris["solar_waermemenge"] == "/120/10221/0/0/12349"
    assert uris["solar_ertrag_heute"] == "/120/10221/0/0/12350"
    assert uris["solar_ertrag_gestern"] == "/120/10221/0/0/12769"


async def test_ohne_waermemengenmessung_bleiben_kollektor_zustand_und_pumpe(hass, menu_xml):
    """Ohne Wärmemengenmessung entstehen weder Leistung noch Erträge (Issue 13)."""
    assert SOLAR_ERTRAG in menu_xml
    hass.session.menu = menu_xml.replace(SOLAR_ERTRAG, "")
    uris, _ = await discover(hass)
    assert uris["solar_kollektor"] == "/120/10221/0/11139/0"
    assert sorted(key for key in uris if key.startswith("solar_")) == [
        "solar_kollektor",
        "solar_pumpe",
        "solar_zustand",
    ]


async def test_kollektorpumpe_und_solar_zustand_werden_gefunden(hass):
    """Die Pumpe meldet ihre Anforderung, der Zustand steht unter "Solaranlage"."""
    uris, _ = await discover(hass)
    assert uris["solar_pumpe"] == "/120/10221/0/11142/2001"
    assert uris["solar_zustand"] == "/120/10221/0/0/12183"


async def test_solar_zustand_einer_aelteren_regelung(hass, menu_xml):
    """Eine Regelung von 2017 führt den Zustand als "Zustand" gleich im Block Solar.

    Dieselbe Kennung 12183, aber ein anderer Name und kein Zweig
    "Solaranlage" - gefunden wird er über die Kennung. Ausgänge hat der
    Block dort nicht, statt der Anforderung der Kollektorpumpe zählt ihre
    Drehzahl.
    """
    assert SOLAR_AUSGAENGE in menu_xml
    hass.session.menu = (
        menu_xml.replace(SOLAR_AUSGAENGE, "")
        .replace('<object uri="/120/10221/0/0/19408" name="Solaranlage">', "")
        .replace(
            '<object uri="/120/10221/0/0/12183" name="Solar-Zustand detailliert"/>',
            '<object uri="/120/10221/0/0/12183" name="Zustand">',
        )
    )
    ueber_kennung: set = set()
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    uris, _ = await async_discover_uris(client, {}, ueber_kennung)
    assert uris["solar_zustand"] == "/120/10221/0/0/12183"
    assert "solar_zustand" in ueber_kennung
    assert uris["solar_pumpe"] == "/120/10221/0/0/12278"
    assert "solar_pumpe" in ueber_kennung


async def test_kollektorpumpe_mit_ausgaengen_nur_ueber_ihre_anforderung(hass, menu_xml):
    """Den gleichnamigen Eintrag in "Solaranlage" führt eine neuere Anlage auch ohne Pumpe unter "Ausgänge"."""
    ohne_pumpe = SOLAR_AUSGAENGE.replace("/0/11142/", "/0/19999/").replace('name="Kollektorpumpe"', 'name="Andere"')
    assert ohne_pumpe != SOLAR_AUSGAENGE
    hass.session.menu = menu_xml.replace(SOLAR_AUSGAENGE, ohne_pumpe)
    uris, _ = await discover(hass)
    assert "solar_pumpe" not in uris
    assert uris["solar_zustand"] == "/120/10221/0/0/12183"


async def test_umbenannter_solar_funktionsblock(hass, menu_xml):
    hass.session.menu = menu_xml.replace(
        '<fub uri="/120/10221" name="Solar">', '<fub uri="/120/10221" name="Sonne">'
    )
    uris, _ = await discover(hass, {"solar": "Sonne"})
    assert "solar_kollektor" in uris


async def test_ertragszweig_wird_auch_verschachtelt_gefunden(hass, menu_xml):
    """Liegt der Ertragszweig tiefer im Menü, greift die Suche nach Namen."""
    verschachtelt = (
        '<object uri="/120/10221/0/0/13000" name="Sonstiges">\n'
        + SOLAR_ERTRAG
        + "</object>\n"
    )
    hass.session.menu = menu_xml.replace(SOLAR_ERTRAG, verschachtelt)
    uris, _ = await discover(hass)
    assert uris["solar_waermemenge"] == "/120/10221/0/0/12349"
    assert uris["solar_ertrag_gestern"] == "/120/10221/0/0/12769"


KESSEL_LEISTUNG = """<object uri="/264/10891/0/0/12379" name="Leistung">
<object uri="/264/10891/0/0/12349" name="Wärmemenge"/>
<object uri="/264/10891/0/0/12350" name="Ertrag heute"/>
<object uri="/264/10891/0/0/12769" name="Ertrag gestern"/>
</object>
"""
"""Denselben Zweig gibt es auch an anderen Funktionsblöcken."""


async def test_leistung_anderer_funktionsbloecke_wird_nicht_verwechselt(hass, menu_xml):
    """Auch die Namenssuche darf den Solar-Funktionsblock nicht verlassen."""
    hass.session.menu = menu_xml.replace(
        '<fub uri="/264/10891" name="Kessel">',
        '<fub uri="/264/10891" name="Kessel">\n' + KESSEL_LEISTUNG,
        1,
    )
    uris, _ = await discover(hass)
    for key in ("solar_leistung", "solar_waermemenge", "solar_ertrag_heute"):
        assert uris[key].startswith("/120/10221/"), (key, uris[key])


async def test_namenssuche_bleibt_im_solar_funktionsblock(hass, menu_xml):
    """Der Solarzweig liegt verschachtelt, der Kessel hat einen eigenen.

    Das ist der Fall, in dem eine Suche über den bloßen Namen sonst den
    falschen Funktionsblock erwischt: Der feste Pfad greift bei Solar
    nicht mehr, und "Wärmemenge" steht gleichzeitig am Kessel.
    """
    menu = menu_xml.replace(
        '<fub uri="/264/10891" name="Kessel">',
        '<fub uri="/264/10891" name="Kessel">\n' + KESSEL_LEISTUNG,
        1,
    )
    verschachtelt = (
        '<object uri="/120/10221/0/0/13000" name="Sonstiges">\n'
        + SOLAR_ERTRAG
        + "</object>\n"
    )
    hass.session.menu = menu.replace(SOLAR_ERTRAG, verschachtelt, 1)

    uris, _ = await discover(hass)
    assert uris["solar_waermemenge"] == "/120/10221/0/0/12349"
    assert uris["solar_ertrag_heute"] == "/120/10221/0/0/12350"
    assert uris["solar_ertrag_gestern"] == "/120/10221/0/0/12769"


async def test_umbenannte_solaranlage_mit_fremder_leistung(hass, menu_xml):
    """Heißt der FUB anders, zählt allein der im Setup eingetragene Name."""
    menu = menu_xml.replace(
        '<fub uri="/264/10891" name="Kessel">',
        '<fub uri="/264/10891" name="Kessel">\n' + KESSEL_LEISTUNG,
        1,
    )
    hass.session.menu = menu.replace(
        '<fub uri="/120/10221" name="Solar">',
        '<fub uri="/120/10221" name="Solarthermie Dach">',
        1,
    )

    ohne_angabe, _ = await discover(hass)
    assert not [key for key in ohne_angabe if key.startswith("solar_")]

    mit_angabe, _ = await discover(hass, {"solar": "Solarthermie Dach"})
    assert mit_angabe["solar_kollektor"] == "/120/10221/0/11139/0"
    assert mit_angabe["solar_waermemenge"] == "/120/10221/0/0/12349"


ECHTE_PFADE = {
    "aschebox_verbrauch": "/264/10891/0/0/12013",
    "entaschung_verbrauch": "/264/10891/0/0/12012",
    "pellet_tagesbehälter": "/264/10891/0/0/12011",
    "aschebox_schwelle": "/264/10891/0/0/12120",
}
"""Adressen, die an einer echten Anlage bestätigt wurden.

Die drei Verbrauchszähler lagen im Code unter "Ausgänge >
Zählerstände". An der Anlage stehen sie unter "Kessel > Entaschung"
beziehungsweise "Kessel > Pelletsbehälter" - der Pelletverbrauch und
damit das Energie-Dashboard blieben deshalb leer. Aufgefallen ist es
erst an einem Menübaum aus dem Feld, weil die Attrappe die Zähler
versehentlich an beiden Stellen führte.
"""


@pytest.mark.parametrize("key, uri", sorted(ECHTE_PFADE.items()))
async def test_zaehler_liegen_unter_kessel(hass, key, uri):
    uris, _ = await discover(hass)
    assert uris.get(key) == uri


async def test_zaehler_werden_nicht_ueber_ausgaenge_gefunden(hass, menu_xml):
    """Unter "Ausgänge" stehen sie an einer echten Anlage nicht."""
    assert 'name="Zählerstände"' in menu_xml
    ausgaenge = menu_xml[menu_xml.index('name="Ausgänge"') :]
    ausgaenge = ausgaenge[: ausgaenge.index("</object>")]
    assert "Verbrauch seit" not in ausgaenge


async def test_mit_passenden_namen_wird_keine_kennung_gebraucht(hass):
    """An der echten Anlage findet der Namenspfad alles selbst."""
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    ueber_kennung: set = set()
    await async_discover_uris(client, {}, ueber_kennung)
    assert ueber_kennung == set()


ENGLISCH = {
    'name="Kessel">': 'name="Boiler">',
    'name="Eingänge"': 'name="Inputs"',
    'name="Ausgänge"': 'name="Outputs"',
    'name="Zählerstände"': 'name="Counters"',
    'name="Gesamtverbrauch"': 'name="Total consumed"',
    'name="Kesseldruck"': 'name="Boiler pressure"',
    'name="Leistung"': 'name="Output"',
    'name="Wärmemenge"': 'name="Heat amount"',
    'name="Ertrag heute"': 'name="Yield today"',
    'name="Ertrag gestern"': 'name="Yield yesterday"',
    'name="Vorrat"': 'name="Stock"',
    'name="Heizen Taste"': 'name="Heating button"',
}
"""Einige Namen so, wie eine Anlage mit englischem Display sie meldet."""


async def test_andere_display_sprache_wird_ueber_kennungen_gefunden(hass, menu_xml):
    """Findet der Namenspfad nichts, hilft die Kennung im selben Block.

    Den Funktionsblock selbst trägt der Nutzer beim Einrichten ein - hier
    "Boiler" statt "Kessel".
    """
    for deutsch, englisch in ENGLISCH.items():
        menu_xml = menu_xml.replace(deutsch, englisch)
    hass.session.menu = menu_xml
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    ueber_kennung: set = set()
    uris, _ = await async_discover_uris(client, {"kessel": "Boiler"}, ueber_kennung)

    assert uris["kessel_temperatur"] == "/264/10891/0/11109/0"
    assert uris["kessel_druck"] == "/264/10891/0/0/12180"
    assert uris["pellet_gesamtverbrauch"] == "/264/10891/0/0/12016"
    assert uris["solar_waermemenge"] == "/120/10221/0/0/12349"
    assert uris["lager_vorrat"] == "/264/10201/0/0/12015"
    assert {"kessel_temperatur", "kessel_druck", "solar_ertrag_heute"} <= ueber_kennung


async def test_kennung_bleibt_im_eigenen_funktionsblock(hass, menu_xml):
    """Heizkreis 2 darf nie den Vorlauf von Heizkreis 1 bekommen."""
    hass.session.menu = menu_xml.replace(
        '<object uri="/120/10102/0/11060/0" name="Vorlauf"/>', ""
    )
    uris, _ = await discover(hass)

    assert "heizkreis2_vorlauf" not in uris
    assert uris["heizkreis_vorlauf"] == "/120/10101/0/11060/0"


async def test_tasten_werden_nie_ueber_kennungen_gefunden(hass, menu_xml):
    """Schreibende Objekte nur über ihren Namen - so wie bisher."""
    hass.session.menu = menu_xml.replace('name="Heizen Taste"', 'name="Heating button"')
    uris, _ = await discover(hass)

    assert "heizkreis_betriebsart_heizen" not in uris
    assert "heizkreis_betriebsart_automatik" in uris


def test_kennungen_gehoeren_zu_gesuchten_messwerten():
    from eta_heating_ws.uri_discovery import DISCOVERY_PATHS, KENNUNGEN, SWITCH_ROLES

    assert set(KENNUNGEN) <= set(DISCOVERY_PATHS)
    assert not set(KENNUNGEN) & set(SWITCH_ROLES)
    for kennung in KENNUNGEN.values():
        assert kennung.count("/") == 2 and all(t.isdigit() for t in kennung.split("/"))


async def test_kennungen_passen_zum_echten_menuebaum(hass):
    """Jede Kennung stimmt mit dem, was der Namenspfad an der Anlage findet."""
    from eta_heating_ws.uri_discovery import KENNUNGEN

    uris, _ = await discover(hass)
    for key, kennung in KENNUNGEN.items():
        if key in uris:
            assert uris[key].endswith("/" + kennung), key


PVM = "/168/10961"
"""Der Funktionsblock des PV-Heizmoduls im Test-Menübaum."""


async def test_pv_heizmodul_werte_werden_gefunden(hass):
    uris, _ = await discover(hass)
    assert uris["pvm_heizstab"] == f"{PVM}/0/0/14120"
    assert uris["pvm_temperatur_oben"] == f"{PVM}/0/11718/0"
    assert uris["pvm_temperatur_mitte"] == f"{PVM}/0/11719/0"
    assert uris["pvm_temperatur_unten"] == f"{PVM}/0/11720/0"
    assert uris["pvm_zustand"] == f"{PVM}/0/0/15219"
    assert uris["pvm_gesamtenergie"] == f"{PVM}/0/0/15500"
    assert uris["pvm_ertrag_heute"] == f"{PVM}/0/0/12350"
    assert uris["pvm_ertrag_gestern"] == f"{PVM}/0/0/12769"


async def test_ertrag_von_solar_und_pv_heizmodul_bleibt_getrennt(hass):
    """Beide Blöcke führen "Ertrag heute" - jeder bekommt seinen eigenen."""
    uris, _ = await discover(hass)
    assert uris["solar_ertrag_heute"].startswith("/120/10221/")
    assert uris["pvm_ertrag_heute"].startswith(f"{PVM}/")


async def test_pv_heizmodul_ohne_funktionsblock_liefert_nichts(hass, menu_xml):
    hass.session.menu = menu_xml.replace(
        f'<fub uri="{PVM}" name="PVM">', f'<fub uri="{PVM}" name="Heizstab Keller">'
    )
    uris, _ = await discover(hass)
    assert not [key for key in uris if key.startswith("pvm_")]
    assert uris["solar_ertrag_heute"].startswith("/120/10221/")


async def test_pv_heizmodul_heizstab_notfalls_ueber_die_kennung(hass, menu_xml):
    hass.session.menu = menu_xml.replace('name="Heizstab"/>', 'name="Heizstab Leistung"/>')
    client = ETAApiClient(hass, hass.session, "192.0.2.10", 8080)
    ueber_kennung: set = set()
    uris, _ = await async_discover_uris(client, {}, ueber_kennung)
    assert uris["pvm_heizstab"] == f"{PVM}/0/0/14120"
    assert ueber_kennung == {"pvm_heizstab"}


async def test_pv_heizmodul_bekommt_nichts_zum_schreiben(hass):
    """Die Überschussreserve ist einstellbar - die Integration fasst sie nicht an."""
    uris, _ = await discover(hass)
    assert f"{PVM}/0/0/15200" not in uris.values()
    assert not [key for key, uri in uris.items() if uri.startswith(f"{PVM}/") and not key.startswith("pvm_")]
