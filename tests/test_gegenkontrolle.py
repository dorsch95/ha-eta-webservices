"""Nach jedem Schaltbefehl wird nachgelesen, was die Anlage wirklich meldet."""

from __future__ import annotations

import pytest

from eta_heating_ws import button as button_platform
from eta_heating_ws import select as select_platform
from eta_heating_ws import switch as switch_platform
from eta_heating_ws.api import ETAApiError

from .test_logbuch import eintraege
from .test_sensors import setup_integration

EIN, AUS = "950", "949"


@pytest.fixture(autouse=True)
def kurze_fristen(monkeypatch, ohne_nachlesen) -> None:
    monkeypatch.setattr(switch_platform, "NACHLESEN", (0.01, 0.02, 0.05, 0.08))
    monkeypatch.setattr(switch_platform, "VERWERFEN_FRUEHESTENS", 0.05)
    monkeypatch.setattr(switch_platform, "HINWEIS_DAUER", 0)


async def entitaet(hass, entry, plattform, schluessel):
    await setup_integration(hass, entry)
    alle: list = []
    await plattform.async_setup_entry(hass, entry, alle.extend)
    eine = next(e for e in alle if e.translation_key == schluessel)
    eine.hass = hass
    eine.stand = []
    eine.async_write_ha_state = lambda: eine.stand.append(
        (getattr(eine, "is_on", None), (eine.extra_state_attributes or {}).get("nicht_uebernommen"))
    )
    hass.session.gesetzte_werte.clear()
    return eine


@pytest.fixture
async def kessel(hass, entry):
    return await entitaet(hass, entry, switch_platform, "kessel_schalter")


def abgelehnt(hass) -> list[str]:
    return [e["message"] for e in eintraege(hass) if "nicht übernommen" in e["message"]]


async def test_ein_angenommener_befehl_bleibt_stehen(hass, kessel):
    await kessel.async_turn_off()
    await kessel._kontrolle
    assert kessel.is_on is False and kessel._erwartet is None
    assert not any(hinweis for _, hinweis in kessel.stand)
    assert abgelehnt(hass) == []
    assert hass.session.gesetzte_werte == [(kessel._uri, AUS)], "beim Nachlesen wird nie geschrieben"


async def test_springt_die_taste_zurueck_steht_sie_sofort_wieder_richtig_da(hass, kessel, monkeypatch):
    """So macht es ein Stückholzkessel, solange das Holz brennt."""
    monkeypatch.setattr(switch_platform, "VERWERFEN_FRUEHESTENS", 100)
    lesen = kessel.coordinator.async_nachlesen
    gelesen: list = []

    async def springt(uris, dazu=()):
        gelesen.append(uris)
        if len(gelesen) == 2:
            hass.session.geschrieben[kessel._uri] = EIN
        return await lesen(uris, dazu)

    kessel.coordinator.async_nachlesen = springt
    await kessel.async_turn_off()
    assert kessel.is_on is False
    await kessel._kontrolle
    assert len(gelesen) == 2, "danach ist es entschieden"
    assert (True, True) in kessel.stand, "Karte: Taste steht auf Ein, mit Hinweis"
    assert kessel.stand[-1] == (True, False), "der Hinweis geht wieder weg"
    assert abgelehnt(hass) == ["steht an der Heizung auf Ein, der Befehl wurde nicht übernommen"]
    assert hass.session.gesetzte_werte == [(kessel._uri, AUS)]


async def test_eine_traege_anlage_bekommt_die_volle_frist(hass, kessel):
    """Vorher steht der gewünschte Zustand da, danach der wirkliche."""
    hass.session.traege = True
    await kessel.async_turn_off()
    await kessel._kontrolle
    vor_dem_urteil = kessel.stand[: kessel.stand.index((True, False))]
    assert vor_dem_urteil and all(an is False for an, _ in vor_dem_urteil)
    assert kessel.is_on is True
    assert len(abgelehnt(hass)) == 1


async def test_ohne_antwort_der_anlage_wird_nichts_behauptet(hass, kessel):
    async def stumm(uris):
        return {}

    kessel.coordinator.client.async_get_values = stumm
    await kessel.async_turn_off()
    await kessel._kontrolle
    assert kessel.is_on is False
    assert abgelehnt(hass) == [] and not any(hinweis for _, hinweis in kessel.stand)


async def test_ein_neuer_befehl_beendet_die_alte_kontrolle(hass, kessel):
    await kessel.async_turn_off()
    alte = kessel._kontrolle
    await kessel.async_turn_on()
    await kessel._kontrolle
    assert alte.cancelled() or alte.cancelling()
    assert kessel.is_on is True
    assert abgelehnt(hass) == []


async def test_entfernt_man_den_schalter_endet_das_nachlesen(hass, kessel):
    await kessel.async_turn_off()
    aufgabe = kessel._kontrolle
    await kessel.async_will_remove_from_hass()
    assert kessel._kontrolle is None
    assert aufgabe.cancelling() or aufgabe.cancelled()


async def test_die_betriebsart_wird_ebenso_nachgelesen(hass, entry):
    auswahl = await entitaet(hass, entry, select_platform, "heizkreis_betriebsart")
    davor = auswahl.current_option
    hass.session.traege = True
    neu = next(option for option in auswahl.options if option not in (davor, "aus"))
    await auswahl.async_select_option(neu)
    assert auswahl.current_option == neu
    await auswahl._kontrolle
    assert auswahl.current_option == davor
    assert len(abgelehnt(hass)) == 1


async def test_ein_teil_der_tasten_ergibt_keine_betriebsart(hass, entry):
    auswahl = await entitaet(hass, entry, select_platform, "heizkreis_betriebsart")
    uris = auswahl._nachzulesen()
    assert len(uris) > 1
    voll = auswahl.coordinator.client.async_get_values

    async def lueckenhaft(gefragt):
        werte = await voll(gefragt)
        werte.popitem()
        return werte

    auswahl.coordinator.client.async_get_values = lueckenhaft
    assert await auswahl.coordinator.async_nachlesen(uris) is False


async def test_die_entaschentaste_zeigt_wieder_den_wirklichen_stand(hass, entry):
    """Ohne Eintrag im Logbuch: Nach dem Entaschen stellt die Anlage die Taste selbst zurück."""
    knopf = await entitaet(hass, entry, button_platform, "kessel_entaschen")
    await knopf.async_press()
    hass.session.geschrieben[knopf._definition["uri"]] = knopf._definition["aus_roh"]
    assert knopf.vorgemerkt is True
    await knopf._kontrolle
    assert knopf.vorgemerkt is False
    assert abgelehnt(hass) == []


async def test_ein_abgelehnter_befehl_startet_kein_nachlesen(hass, kessel):
    async def lehnt_ab(uri, wert):
        raise ETAApiError("abgelehnt")

    kessel.coordinator.client.async_set_value = lehnt_ab
    with pytest.raises(Exception, match="nicht angenommen"):
        await kessel.async_turn_off()
    assert kessel._kontrolle is None
    assert kessel.is_on is True


@pytest.mark.parametrize(
    ("plattform", "schluessel", "befehl"),
    [(switch_platform, "kessel_schalter", "async_turn_off"), (button_platform, "kessel_entaschen", "async_press")],
)
async def test_der_zustand_des_kessels_kommt_gleich_mit(hass, entry, plattform, schluessel, befehl):
    """Er sagt, wie der Kessel auf den Befehl reagiert."""
    eine = await entitaet(hass, entry, plattform, schluessel)
    await getattr(eine, befehl)()
    hass.session.kessel_zustand = "Glutabbrand da ausgeschaltet"
    assert eine.coordinator.data["kessel_zustand"].text != "Glutabbrand da ausgeschaltet"
    await eine._kontrolle
    assert eine.coordinator.data["kessel_zustand"].text == "Glutabbrand da ausgeschaltet"


async def test_ohne_antwort_zum_zustand_zaehlt_trotzdem_die_taste(hass, kessel):
    voll = kessel.coordinator.client.async_get_values

    async def ohne_zustand(uris):
        return {key: wert for key, wert in (await voll(uris)).items() if key != "kessel_zustand"}

    kessel.coordinator.client.async_get_values = ohne_zustand
    hass.session.traege = True
    await kessel.async_turn_off()
    await kessel._kontrolle
    assert kessel.is_on is True
    assert len(abgelehnt(hass)) == 1
