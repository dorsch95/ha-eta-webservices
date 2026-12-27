"""Die Verbrauchskorrektur eines Pelletkessels: stellbar, aber nur so, wie die Anlage es selbst zulässt.

Der Menüpunkt stammt aus dem Menübaum einer echten Anlage
(fixtures/menu_epe.xml). Einheit, Skalierung und Grenzen sind dort nicht
überliefert. Die Zahlen hier sind deshalb erfunden, und die Integration
übernimmt sie immer von der Anlage.
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import HomeAssistantError

import eta_heating_ws
from eta_heating_ws import number as number_platform
from eta_heating_ws import sensor as sensor_platform

from .conftest import FIXTURES, FakeConfigEntry
from .test_hackgut import HACKGUT, menu_hackgut

URI = "/264/10891/0/0/14937"
VERSTAERKUNG = "/264/10891/0/0/12069"
KEY = "kessel_verbrauchskorrektur_stellen"


def beschreibung(schreibbar=1, faktor=10, stellen=1, einheit="%", grenzen=(500, 1500)) -> str:
    unten, oben = (
        f"<{name}>{roh}</{name}>" if roh is not None else "" for name, roh in zip(("min", "max"), grenzen)
    )
    return (
        f'<eta version="1.0"><varInfo uri="/u"><variable uri="/u" name="Verbrauchskorrektur" unit="{einheit}" '
        f'fullName="Kessel &gt; Einschub &gt; Verbrauchskorrektur" decPlaces="{stellen}" scaleFactor="{faktor}" '
        f'advTextOffset="0" isWritable="{schreibbar}"><type>DEFAULT</type>'
        f"<validValues>{unten}{oben}</validValues></variable></varInfo></eta>"
    )


@pytest.fixture
def pellets(hass):
    hass.session.menu = (FIXTURES / "menu_epe.xml").read_text(encoding="utf-8")
    hass.session.werte[URI] = {"value": "1000", "str_value": "100,0", "unit": "%", "scale": "10"}
    hass.session.varinfos[URI] = beschreibung()
    hass.session.varinfos[VERSTAERKUNG] = beschreibung()
    return FakeConfigEntry(
        data={"host": "192.0.2.10", "port": 8080, "components": ["kessel", "lager"], "fehlende_ausblenden": True}
    )


async def zahlen_von(hass, eintrag):
    assert await eta_heating_ws.async_setup_entry(hass, eintrag)
    zahlen: list = []
    await number_platform.async_setup_entry(hass, eintrag, zahlen.extend)
    for zahl in zahlen:
        zahl.async_write_ha_state = lambda: None
    return {zahl.translation_key: zahl for zahl in zahlen}


async def test_einheit_schritt_und_grenzen_kommen_von_der_anlage(hass, pellets):
    zahl = (await zahlen_von(hass, pellets))[KEY]
    assert zahl.native_value == 100
    assert (zahl.native_unit_of_measurement, zahl.native_step) == ("%", 0.1)
    assert (zahl.native_min_value, zahl.native_max_value) == (50, 150)
    assert zahl.entity_id == "number.eta_heizung_verbrauchskorrektur"
    assert zahl.extra_state_attributes == {"gespeichert": "Anlage"}


async def test_geschrieben_wird_der_rohwert_und_nur_an_diese_adresse(hass, pellets):
    zahl = (await zahlen_von(hass, pellets))[KEY]
    hass.session.gesetzte_werte.clear()
    await zahl.async_set_native_value(104.5)
    assert hass.session.gesetzte_werte == [(URI, "1045")]
    for falsch in (49, 151):
        with pytest.raises(HomeAssistantError):
            await zahl.async_set_native_value(falsch)
    assert len(hass.session.gesetzte_werte) == 1


async def test_ein_faktor_mit_kleinen_schritten_springt_nach_dem_stellen_nicht_zurueck(hass, pellets):
    """Bei einem Faktor um 1 liegen alter und neuer Wert nah beieinander."""
    hass.session.varinfos[URI] = beschreibung(faktor=100, stellen=2, einheit="", grenzen=(50, 200))
    hass.session.werte[URI] = {"value": "100", "str_value": "1,00", "unit": "", "scale": "100"}
    zahl = (await zahlen_von(hass, pellets))[KEY]
    assert (zahl.native_unit_of_measurement, zahl.native_step) == (None, 0.01)
    hass.session.traege = True
    await zahl.async_set_native_value(1.13)
    zahl._handle_coordinator_update()
    assert zahl.native_value == 1.13, "die Anlage meldet noch 1,00"


async def test_ganze_schritte_wenn_das_display_keine_nachkommastellen_zeigt(hass, pellets):
    hass.session.varinfos[URI] = beschreibung(faktor=10, stellen=0)
    assert (await zahlen_von(hass, pellets))[KEY].native_step == 1


@pytest.mark.parametrize(
    "varinfo",
    [
        beschreibung(schreibbar=0),
        beschreibung(grenzen=(None, 1500)),
        beschreibung(grenzen=(500, None)),
        beschreibung(grenzen=(0, 0)),
    ],
)
async def test_ohne_schreibrecht_oder_grenzen_gibt_es_kein_feld(hass, pellets, varinfo):
    hass.session.varinfos[URI] = varinfo
    assert KEY not in await zahlen_von(hass, pellets)


async def test_ohne_den_menuepunkt_gibt_es_kein_feld(hass, pellets):
    hass.session.menu = hass.session.menu.replace('name="Verbrauchskorrektur"', 'name="Etwas anderes"')
    assert KEY not in await zahlen_von(hass, pellets), "auch die Kennung allein genügt nicht"


async def test_die_brennstoffverstaerkung_daneben_wird_nie_angeboten(hass, pellets):
    zahlen = await zahlen_von(hass, pellets)
    assert VERSTAERKUNG not in {d["uri"] for d in pellets.runtime_data.zahl_defs.values()}
    assert not [key for key in zahlen if "verstaerkung" in key]


async def test_sie_steht_nur_im_zahlenfeld_nicht_noch_einmal_als_sensor(hass, pellets):
    await zahlen_von(hass, pellets)
    sensoren: list = []
    await sensor_platform.async_setup_entry(hass, pellets, sensoren.extend)
    assert not [s for s in sensoren if "verbrauchskorrektur" in s.unique_id]


async def test_am_hackgutkessel_gibt_es_nur_den_korrekturfaktor(hass, pellets):
    hass.session.menu = menu_hackgut(
        HACKGUT.replace("</fub>", '<object uri="/40/10561/0/0/14937" name="Verbrauchskorrektur"/></fub>')
    )
    hass.session.varinfos["/40/10561/0/0/14937"] = beschreibung()
    pellets.data["components"] = ["kessel"]
    zahlen = await zahlen_von(hass, pellets)
    assert "hackgut_korrektur" in zahlen and KEY not in zahlen
