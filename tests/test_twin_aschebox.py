"""Der Aschebox-Plan am SH TWIN.

Zum Leeren müssen beide Brenner aus sein. Ausschalten lässt sich nur der
Pelletteil, auf den Stückholzkessel muss der Plan warten. Er schreibt
deshalb nie eine Taste des Stückholzkessels.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from eta_heating_ws import aschebox
from eta_heating_ws.api import ETAApiClient
from eta_heating_ws.const import SWITCHES

from .conftest import FakeConfigEntry
from .test_aschebox import abfrage, ausfuehren
from .test_aschebox import aufbauen as einrichten
from .test_fehlende_werte import _eintraege
from .test_sensors import setup_integration
from .test_twin import BLOCK, STUECKHOLZTEIL, twin

__all__ = ["twin"]

SCHALTER, ENTASCHEN = f"{BLOCK}/0/0/12080", f"{BLOCK}/0/0/12112"
GEBLAESE, EINSCHUB = f"{BLOCK}/0/0/12165", f"{BLOCK}/0/0/12007"
ANTRIEB, BOX = f"{BLOCK}/0/11048/0", f"{BLOCK}/0/11034/0"
EIGENER_ZUSTAND = f"{BLOCK}/0/0/12000"
ZUSTAND_DARUEBER = f"{BLOCK}/0/0/19402"
SEIT_ENTASCHUNG, SEIT_LEEREN = f"{BLOCK}/0/0/12012", f"{BLOCK}/0/0/12013"
AUS, EIN = "949", "950"


def zahl(hass, uri: str, wert: int, einheit: str = "") -> None:
    hass.session.werte[uri] = {"value": str(wert), "str_value": str(wert), "unit": einheit}


def text(hass, uri: str, wort: str) -> None:
    hass.session.werte.pop(uri, None)
    hass.session.texte[uri] = wort


async def aufbauen(hass, twin, uhr):
    """Beide Brenner sind aus, der Pelletteil ist aber eingeschaltet.

    Seinen eigenen Zustand führt die Anlage nur, wenn der Test ihn setzt.
    """
    if ZUSTAND_DARUEBER not in hass.session.texte:
        hass.session.menu = hass.session.menu.replace(f'"{ZUSTAND_DARUEBER}"', f'"{BLOCK}/0/0/19999"')
    for uri in (GEBLAESE, EINSCHUB):
        zahl(hass, uri, 0)
    zahl(hass, SEIT_ENTASCHUNG, 80, "kg")
    zahl(hass, SEIT_LEEREN, 900, "kg")
    text(hass, ANTRIEB, "Halt")
    text(hass, BOX, "Ja")
    hass.session.kessel_zustand = "Bereit"
    coordinator, plan = await einrichten(hass, twin)
    hass.session.gesetzte_werte.clear()
    return coordinator, plan


async def abschalten(hass, plan, uhr, stand, stunden: int = 3) -> None:
    await plan.planen(uhr.jetzt + timedelta(hours=stunden))
    uhr.jetzt = plan.abschalten_um
    await ausfuehren(hass, stand)


async def warten(coordinator, plan, uhr, minuten: int, zustand=None, schritt: int = 5) -> None:
    """Lässt die Zeit in kleinen Schritten vergehen, wie es die Abfragen tun."""
    for _ in range(0, minuten, schritt):
        uhr.weiter(minutes=schritt)
        await abfrage(coordinator, plan, zustand)


async def bis_zum_leeren(hass, coordinator, plan, uhr, stand) -> None:
    await abschalten(hass, plan, uhr, stand)
    await warten(coordinator, plan, uhr, 25, "Bereit")
    assert plan.phase == "entaschen"
    text(hass, ANTRIEB, "Vor")
    await warten(coordinator, plan, uhr, 10)
    text(hass, ANTRIEB, "Halt")
    await warten(coordinator, plan, uhr, 25)
    assert plan.phase == "leeren"


async def test_ganzer_ablauf(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    assert isinstance(plan, aschebox.TwinPlan)
    ziel = uhr.jetzt + timedelta(hours=3)
    await plan.planen(ziel)
    assert plan.abschalten_um == ziel - timedelta(hours=1), "beim ersten Mal eine Stunde"
    assert "Der Pelletbrenner geht um" in aschebox_ohne_hass.meldungen[-1]
    assert "kein Holz mehr nachlegen" in aschebox_ohne_hass.meldungen[-1]
    assert hass.session.gesetzte_werte == [], "geplant ist noch nichts geschaltet"

    uhr.jetzt = plan.abschalten_um
    zahl(hass, GEBLAESE, 900)
    hass.session.kessel_zustand = "Pellet Betrieb"
    await ausfuehren(hass, aschebox_ohne_hass)
    assert hass.session.gesetzte_werte == [(SCHALTER, AUS)]
    assert plan.phase == "glutabbrand"

    await warten(coordinator, plan, uhr, 10, "Glutabbrand da ausgeschaltet")
    zahl(hass, GEBLAESE, 0)
    await warten(coordinator, plan, uhr, 15, "Ausgeschaltet")
    assert plan.phase == "glutabbrand", "erst nach einer Viertelstunde Ruhe"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "entaschen"
    assert hass.session.gesetzte_werte[1:] == [(ENTASCHEN, "1803")], "die Taste des Pelletteils"

    text(hass, ANTRIEB, "Vor")
    await warten(coordinator, plan, uhr, 10)
    text(hass, ANTRIEB, "Halt")
    await warten(coordinator, plan, uhr, 15)
    assert plan.phase == "entaschen", "auch danach eine Viertelstunde"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "leeren"
    meldung = aschebox_ohne_hass.meldungen[-1]
    assert "kann jetzt geleert werden" in meldung and "am Display prüfen, dass beide Brenner aus sind" in meldung
    assert "nicht zu sehen" not in meldung
    assert plan.gelernt == timedelta(minutes=60)

    text(hass, BOX, "Nein")
    await warten(coordinator, plan, uhr, 10)
    assert plan.phase == "leeren", "solange sie draußen ist, bleibt er aus"
    text(hass, BOX, "Ja")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)
    assert "Aschebox geleert, der Pelletbrenner ist wieder eingeschaltet" in aschebox_ohne_hass.meldungen[-1]
    assert not [uri for uri, _ in hass.session.gesetzte_werte if uri.startswith(STUECKHOLZTEIL)]


async def test_solange_holz_brennt_wartet_er_und_sagt_es_zur_gewuenschten_zeit(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    meldungen = len(aschebox_ohne_hass.meldungen)
    await warten(coordinator, plan, uhr, 50, "Heizen")
    assert len(aschebox_ohne_hass.meldungen) == meldungen
    await warten(coordinator, plan, uhr, 8 * 60, "Heizen", schritt=20)
    assert "noch nicht beide Brenner aus" in aschebox_ohne_hass.meldungen[-1]
    assert len(aschebox_ohne_hass.meldungen) == meldungen + 1, "nur einmal"
    await warten(coordinator, plan, uhr, 60, "Ausbrand")
    assert plan.phase == "glutabbrand"
    assert hass.session.gesetzte_werte == [(SCHALTER, AUS)], "der Stückholzkessel wird nie bedient"
    await warten(coordinator, plan, uhr, 20, "Bereit")
    assert plan.phase == "entaschen"


@pytest.mark.parametrize("signal", [GEBLAESE, EINSCHUB])
async def test_bereit_allein_genuegt_nicht_solange_der_pelletteil_arbeitet(hass, twin, uhr, aschebox_ohne_hass, signal):
    """Der Zustand könnte nur den Stückholzkessel meinen."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    zahl(hass, signal, 40)
    await warten(coordinator, plan, uhr, 55, "Bereit")
    assert plan.phase == "glutabbrand"
    zahl(hass, signal, 0)
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "glutabbrand"
    await warten(coordinator, plan, uhr, 15)
    assert plan.phase == "entaschen"


async def test_nach_einer_stunde_bereit_zaehlt_ein_signal_nicht_mehr_das_nie_null_wird(hass, twin, uhr, aschebox_ohne_hass):
    """Sonst bliebe der Pelletbrenner aus, und das Haus würde kalt."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    zahl(hass, GEBLAESE, 7)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 60, "Bereit")
    assert plan.phase == "glutabbrand"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "entaschen"


async def test_ein_kurzes_bereit_zaehlt_nicht(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    for _ in range(4):
        await warten(coordinator, plan, uhr, 10, "Bereit")
        await warten(coordinator, plan, uhr, 5, "Glutabbrand")
    assert plan.phase == "glutabbrand"


async def test_war_der_pelletbrenner_schon_aus_bleibt_er_es(hass, twin, uhr, aschebox_ohne_hass):
    hass.session.geschrieben[SCHALTER] = AUS
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    assert "bleibt der Pelletbrenner aus, so wie vor dem Plan" in aschebox_ohne_hass.meldungen[-1]
    zahl(hass, SEIT_LEEREN, 0, "kg")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert "bleibt aus, so wie vor dem Plan" in aschebox_ohne_hass.meldungen[-1]
    assert SCHALTER not in [uri for uri, _ in hass.session.gesetzte_werte]


async def test_ohne_antwort_auf_die_frage_nach_der_taste_wird_nicht_geschaltet(hass, twin, uhr, aschebox_ohne_hass):
    _, plan = await aufbauen(hass, twin, uhr)
    hass.session.fail_uris.add(SCHALTER)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    assert plan.phase == "aus"
    assert "Pelletbrenner ließ sich nicht ausschalten" in aschebox_ohne_hass.meldungen[-1]
    assert hass.session.gesetzte_werte == []


@pytest.mark.parametrize("beleg", ["zustand", "antrieb", "zaehler"])
async def test_ein_beleg_fuer_die_entaschung_genuegt(hass, twin, uhr, aschebox_ohne_hass, beleg):
    """Welchen davon ein TWIN liefert, ist nicht bekannt."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    assert plan.phase == "entaschen"
    if beleg == "antrieb":
        text(hass, ANTRIEB, "Vor")
    if beleg == "zaehler":
        zahl(hass, SEIT_ENTASCHUNG, 0, "kg")
    await warten(coordinator, plan, uhr, 5, "Entaschen" if beleg == "zustand" else "Bereit")
    text(hass, ANTRIEB, "Halt")
    await warten(coordinator, plan, uhr, 10, "Bereit")
    assert plan.phase == "entaschen", "noch keine Viertelstunde Ruhe"
    await warten(coordinator, plan, uhr, 10)
    assert plan.phase == "leeren"
    assert "nicht zu sehen" not in aschebox_ohne_hass.meldungen[-1]


async def test_laeuft_der_antrieb_sofort_an_gilt_das_nicht_als_ruhe(hass, twin, uhr, aschebox_ohne_hass, monkeypatch):
    """Nach dem Drücken wird neu abgefragt. Der Ruhewert muss von davor stammen."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    schreiben = coordinator.client.async_set_value

    async def mit_wirkung(uri, roh):
        await schreiben(uri, roh)
        if (uri, roh) == (ENTASCHEN, "1803"):
            text(hass, ANTRIEB, "Vor")
            zahl(hass, SEIT_ENTASCHUNG, 0, "kg")

    monkeypatch.setattr(coordinator.client, "async_set_value", mit_wirkung)
    monkeypatch.setattr(coordinator, "async_request_refresh", coordinator.async_refresh)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    assert plan.phase == "entaschen"
    await warten(coordinator, plan, uhr, 10)
    text(hass, ANTRIEB, "Halt")
    await warten(coordinator, plan, uhr, 20)
    assert plan.phase == "leeren"
    assert "nicht zu sehen" not in aschebox_ohne_hass.meldungen[-1]


async def test_ohne_beleg_erst_nach_einer_stunde_und_mit_hinweis(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    await warten(coordinator, plan, uhr, 55)
    assert plan.phase == "entaschen"
    await warten(coordinator, plan, uhr, 10)
    assert plan.phase == "leeren"
    assert "Die Entaschung war nicht zu sehen" in aschebox_ohne_hass.meldungen[-1]
    assert plan.gelernt is None


async def test_ein_antrieb_der_nie_mehr_ruht_haelt_den_plan_nicht_auf(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    text(hass, ANTRIEB, "Verriegelt")
    await warten(coordinator, plan, uhr, 60)
    assert plan.phase == "entaschen"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "leeren"


@pytest.mark.parametrize("ruhe", ["Halt (end)", "Halt (kurz)", "Halt (ohne Endschalter)", "Halt (verriegelt)", "Aus", "fertig"])
async def test_nach_dem_lauf_ruht_der_antrieb_auch_mit_anderen_worten(hass, twin, uhr, aschebox_ohne_hass, ruhe):
    """Sonst hielte der Plan ihn für noch in Bewegung und wartete eine Dreiviertelstunde zu lange."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    text(hass, ANTRIEB, "Zurück")
    await warten(coordinator, plan, uhr, 5)
    text(hass, ANTRIEB, ruhe)
    await warten(coordinator, plan, uhr, 15)
    assert plan.phase == "entaschen"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "leeren"
    assert "nicht zu sehen" not in aschebox_ohne_hass.meldungen[-1]


@pytest.mark.parametrize("wort", ["Halt (ohne Endschalter)", "Halt (verriegelt)", "Halt (Sicherung defekt)", "Fehler (gehen)", "Fehler (kommen)", "Keine Klemme zugewiesen", "Klemme nicht verfügbar"])
async def test_ein_anderes_wort_fuer_stillstand_ist_keine_entaschung(hass, twin, uhr, aschebox_ohne_hass, wort):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    text(hass, ANTRIEB, wort)
    await warten(coordinator, plan, uhr, 55)
    assert plan.phase == "entaschen"
    await warten(coordinator, plan, uhr, 10)
    assert plan.phase == "leeren"
    assert "Die Entaschung war nicht zu sehen" in aschebox_ohne_hass.meldungen[-1]


@pytest.mark.parametrize("wort", ["Verriegelt", "Sicherung defekt", "Keine Klemme zugewiesen", "Klemme nicht verfügbar"])
async def test_was_nur_den_schalter_an_der_aschebox_betrifft_heisst_nicht_herausgenommen(hass, twin, uhr, aschebox_ohne_hass, wort):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    text(hass, BOX, wort)
    await warten(coordinator, plan, uhr, 30)
    text(hass, BOX, "Ja")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "leeren", "geleert hat sie niemand"
    assert (SCHALTER, EIN) not in hass.session.gesetzte_werte


async def test_unbekannte_worte_des_schalters_zaehlen_im_vergleich(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    text(hass, BOX, "Geschlossen")
    await coordinator.async_refresh()
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    text(hass, BOX, "Offen")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "leeren"
    text(hass, BOX, "Geschlossen")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)


ZUSTAENDE = {
    "aus": ("Ausgeschaltet", "Bereit"),
    "brennt": (
        "Füllen gestoppt wegen Zündung", "Heizversuch", "Zünden", "Heizen", "Glutabbrand",
        "Glutabbrand da ausgeschaltet", "Glutabbrand wegen Störung", "Glutabbrand wegen Verriegelung",
        "Heizen Start", "Anheizen", "Pellet Betrieb", "Heizen, Vorbereitung auf Messung",
        "Heizen, Teillastmessung durchführen", "Heizen, Nennlastmessung durchführen", "Ausbrand",
        "Umschaltung auf Stückholzbetrieb",
    ),
    "entascht": (
        "Glutabbrand wegen Entaschung", "Füllen gestoppt wegen Entaschung", "Entaschen",
        "Vorbereiten auf Entaschung",
    ),
    "störung": ("Störung", "Störung beim Entaschen"),
    "ungewiss": (
        "Klappe Öffnen", "Pelletsbehälter auffüllen", "Glutabbrand weil Aschebox fehlt",
        "Aschebox fehlt", "Verriegelt", "Lambdasonde kalibrieren", "Vorwärmen", "Stoker leeren",
        "Füllen", "Isoliertür geöffnet", "Verzögerungszeit abwarten", "Übertemperatur",
        "Vorbereitung", "Durchlüften", "Wartung",
    ),
}
"""Alle Zustände, die eine echte Anlage für ihren Kessel führt, und was der Plan daraus schließt."""


async def test_jeder_zustand_des_kessels_ist_eingeordnet(hass, twin, uhr, aschebox_ohne_hass):
    _, plan = await aufbauen(hass, twin, uhr)
    for lage, worte in ZUSTAENDE.items():
        for wort in worte:
            assert plan._lage(wort.casefold()) == lage, wort
    assert plan._lage(None) == "ungewiss"


async def test_die_umschaltung_auf_stueckholz_zaehlt_als_feuer(hass, twin, uhr, aschebox_ohne_hass):
    """Dabei glüht der Pelletteil aus. Wer jetzt leert, holt heiße Asche heraus."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 5, "Umschaltung auf Stückholzbetrieb")
    assert plan.phase == "glutabbrand"
    assert "Bitte die Aschebox noch nicht leeren" in aschebox_ohne_hass.meldungen[-1]


@pytest.fixture
def mit_eigenem_zustand(hass, twin):
    """Eine Anlage, die auch für den Pelletteil einen Zustand führt. Solange das Holz brennt, ist er verriegelt."""
    hass.session.menu = hass.session.menu.replace(
        f'<object uri="{SCHALTER}"',
        f'<object uri="{EIGENER_ZUSTAND}" name="Kessel-Zustand detailliert" /><object uri="{SCHALTER}"',
    )
    text(hass, EIGENER_ZUSTAND, "Verriegelt")
    return twin


async def test_der_eigene_zustand_des_pelletteils_wird_gelesen(hass, mit_eigenem_zustand, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, mit_eigenem_zustand, uhr)
    assert coordinator.discovered_uris["twin_zustand"] == EIGENER_ZUSTAND
    assert coordinator.discovered_uris["kessel_zustand"].startswith(STUECKHOLZTEIL)
    for wort in ZUSTAENDE["aus"] + ("Verriegelt",):
        text(hass, EIGENER_ZUSTAND, wort)
        await coordinator.async_refresh()
        assert plan._lage("bereit") == "aus", wort
        assert plan._lage("heizen") == "brennt", "das Holz"
    for lage in ("brennt", "entascht", "störung"):
        for wort in ZUSTAENDE[lage]:
            text(hass, EIGENER_ZUSTAND, wort)
            await coordinator.async_refresh()
            assert plan._lage("bereit") == lage, wort


async def test_glueht_nur_der_pelletteil_aus_wird_gewartet(hass, mit_eigenem_zustand, uhr, aschebox_ohne_hass):
    """Der Kessel meldet "Bereit", kein Gebläse läuft. Auch nach einer Stunde zählt dann, was der Pelletteil sagt."""
    coordinator, plan = await aufbauen(hass, mit_eigenem_zustand, uhr)
    text(hass, EIGENER_ZUSTAND, "Glutabbrand da ausgeschaltet")
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 90, "Bereit")
    assert plan.phase == "glutabbrand"
    text(hass, EIGENER_ZUSTAND, "Ausgeschaltet")
    await warten(coordinator, plan, uhr, 20)
    assert plan.phase == "entaschen"
    text(hass, EIGENER_ZUSTAND, "Entaschen")
    await warten(coordinator, plan, uhr, 90)
    assert plan.phase == "entaschen", "solange er entascht, bleibt die Aschebox drin"
    text(hass, EIGENER_ZUSTAND, "Ausgeschaltet")
    await warten(coordinator, plan, uhr, 20)
    assert plan.phase == "leeren"
    assert "nicht zu sehen" not in aschebox_ohne_hass.meldungen[-1]
    text(hass, EIGENER_ZUSTAND, "Aschebox fehlt")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "leeren"
    text(hass, EIGENER_ZUSTAND, "Ausgeschaltet")
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert "Aschebox geleert" in aschebox_ohne_hass.meldungen[-1]


async def test_abgebrochen_wartet_die_taste_auf_den_eigenen_zustand(hass, mit_eigenem_zustand, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, mit_eigenem_zustand, uhr)
    text(hass, EIGENER_ZUSTAND, "Ausgeschaltet")
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    assert plan.phase == "entaschen"
    text(hass, EIGENER_ZUSTAND, "Entaschen")
    await warten(coordinator, plan, uhr, 5)
    await plan.abbrechen()
    await warten(coordinator, plan, uhr, 10, schritt=2)
    assert (ENTASCHEN, "1802") not in hass.session.gesetzte_werte
    text(hass, EIGENER_ZUSTAND, "Bereit")
    await warten(coordinator, plan, uhr, 6, schritt=2)
    assert hass.session.gesetzte_werte[-1] == (ENTASCHEN, "1802")


@pytest.mark.parametrize(("wort", "minuten"), [("Störung", 5), ("Wartung", 125)])
async def test_auch_der_eigene_zustand_kann_den_plan_beenden(hass, mit_eigenem_zustand, uhr, aschebox_ohne_hass, wort, minuten):
    """Sagt er nichts Eindeutiges, bliebe sonst der Pelletbrenner einen Tag lang aus."""
    coordinator, plan = await aufbauen(hass, mit_eigenem_zustand, uhr)
    text(hass, EIGENER_ZUSTAND, "Ausgeschaltet")
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    text(hass, EIGENER_ZUSTAND, wort)
    await warten(coordinator, plan, uhr, minuten, "Bereit")
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)


async def test_eine_stoerung_beendet_den_plan_und_schaltet_wieder_ein(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 5, "Störung")
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte == [(SCHALTER, AUS), (SCHALTER, EIN)]
    assert "meldet eine Störung. Der Pelletbrenner ist wieder eingeschaltet" in aschebox_ohne_hass.meldungen[-1]


async def test_ein_zustand_der_nichts_sagt_beendet_ihn_nach_zwei_stunden(hass, twin, uhr, aschebox_ohne_hass):
    """Brennt dann gar nichts, kühlt das Haus aus."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 120, "Verriegelt")
    assert plan.phase == "glutabbrand"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)


async def test_wer_immer_weiter_nachlegt_bekommt_nach_einem_tag_den_pelletbrenner_zurueck(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 23 * 60, "Heizen", schritt=30)
    assert plan.phase == "glutabbrand"
    await warten(coordinator, plan, uhr, 60, schritt=30)
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)
    assert "Nach 24 Stunden waren noch nicht beide Brenner aus" in aschebox_ohne_hass.meldungen[-1]


async def test_wird_vor_dem_leeren_wieder_angeheizt_gilt_die_meldung_nicht_mehr(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 5, "Anheizen")
    assert plan.phase == "glutabbrand"
    assert "Bitte die Aschebox noch nicht leeren" in aschebox_ohne_hass.meldungen[-1]
    await warten(coordinator, plan, uhr, 3 * 60, "Heizen", schritt=20)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    assert plan.phase == "entaschen"
    assert [wert for uri, wert in hass.session.gesetzte_werte if uri == ENTASCHEN].count("1803") == 2


async def test_nach_dem_leeren_darf_angeheizt_werden(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    zahl(hass, SEIT_LEEREN, 0, "kg")
    await warten(coordinator, plan, uhr, 5, "Anheizen")
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)


async def test_niemand_leert_nach_zwei_stunden_geht_er_wieder_an(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 120)
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)
    assert "nicht geleert - der Pelletbrenner ist nach 2 Stunden wieder eingeschaltet" in aschebox_ohne_hass.meldungen[-1]


async def test_eine_box_die_zwei_stunden_fehlt_beendet_den_plan(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    text(hass, BOX, "Nein")
    await warten(coordinator, plan, uhr, 120)
    assert plan.phase == "leeren"
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert "seit 2 Stunden nicht eingesetzt" in aschebox_ohne_hass.meldungen[-1]
    assert hass.session.gesetzte_werte[-1] == (SCHALTER, EIN)


@pytest.mark.parametrize("schritt", ["glutabbrand", "entaschen", "leeren"])
async def test_von_hand_eingeschaltet_endet_der_plan(hass, twin, uhr, aschebox_ohne_hass, schritt):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    if schritt == "leeren":
        await bis_zum_leeren(hass, coordinator, plan, uhr, aschebox_ohne_hass)
    else:
        await abschalten(hass, plan, uhr, aschebox_ohne_hass)
        await warten(coordinator, plan, uhr, 20 if schritt == "entaschen" else 5, "Bereit")
    assert plan.phase == schritt
    geschrieben = len([uri for uri, _ in hass.session.gesetzte_werte if uri == SCHALTER])
    hass.session.geschrieben[SCHALTER] = EIN
    await warten(coordinator, plan, uhr, 5)
    assert plan.phase == "aus"
    assert "Der Pelletbrenner wurde wieder eingeschaltet" in aschebox_ohne_hass.meldungen[-1]
    assert len([uri for uri, _ in hass.session.gesetzte_werte if uri == SCHALTER]) == geschrieben


@pytest.mark.parametrize(("vorher", "danach"), [(EIN, EIN), (AUS, None)])
async def test_abbrechen_stellt_her_was_vorher_war(hass, twin, uhr, aschebox_ohne_hass, vorher, danach):
    hass.session.geschrieben[SCHALTER] = vorher
    _, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    hass.session.gesetzte_werte.clear()
    await plan.abbrechen()
    assert plan.phase == "aus"
    assert hass.session.gesetzte_werte == ([(SCHALTER, danach)] if danach else [])


async def test_abgebrochen_wird_die_entaschung_nicht_unterbrochen(hass, twin, uhr, aschebox_ohne_hass):
    """Die Taste geht erst zurück, wenn der Antrieb steht. Der Kessel meldet währenddessen nur "Bereit"."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    text(hass, ANTRIEB, "Vor")
    await warten(coordinator, plan, uhr, 5)
    await plan.abbrechen()
    assert plan.phase == "aus"
    await warten(coordinator, plan, uhr, 10, schritt=2)
    assert (ENTASCHEN, "1802") not in hass.session.gesetzte_werte
    text(hass, ANTRIEB, "Halt")
    await warten(coordinator, plan, uhr, 6, schritt=2)
    assert hass.session.gesetzte_werte[-1] == (ENTASCHEN, "1802")


async def test_nach_einem_neustart_zaehlt_die_ruhe_neu(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 10, "Bereit")
    neu = aschebox.TwinPlan(hass, coordinator)
    await neu.laden()
    assert neu.phase == "glutabbrand"
    uhr.weiter(hours=5)
    await abfrage(coordinator, neu, "Bereit")
    assert neu.phase == "glutabbrand", "was in der Zwischenzeit war, weiß niemand"
    await warten(coordinator, neu, uhr, 15)
    assert neu.phase == "entaschen"


async def test_ein_plan_aus_der_zeit_davor_endet_mit_einer_meldung(hass, twin, uhr, aschebox_ohne_hass):
    """Bis 0.34.1 schaltete er den Stückholzkessel aus. Den schaltet dieser Plan nicht."""
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await plan._speicher.async_save({"gelernt": 1500, "plan": {"phase": "glutabbrand", "abgeschaltet_um": uhr.jetzt.isoformat()}})
    neu = aschebox.TwinPlan(hass, coordinator)
    await neu.laden()
    assert neu.phase == "aus"
    assert "Bitte den Kessel selbst wieder einschalten" in aschebox_ohne_hass.meldungen[-1]
    assert hass.session.gesetzte_werte == []


@pytest.mark.parametrize(("war_aus", "meldet"), [(False, True), (True, False)])
async def test_ein_verwaister_plan_nennt_den_pelletbrenner(hass, twin, uhr, aschebox_ohne_hass, monkeypatch, war_aus, meldet):
    if war_aus:
        hass.session.geschrieben[SCHALTER] = AUS
    _, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    meldungen = len(aschebox_ohne_hass.meldungen)

    async def keine_antwort(self, uri):
        return None

    monkeypatch.setattr(ETAApiClient, "async_get_varinfo", keine_antwort)
    _eintraege(hass, twin, "aschebox_leeren_um", "aschebox_plan", "aschebox_plan_abbrechen")
    coordinator, _ = await setup_integration(hass, FakeConfigEntry(dict(twin.data), dict(twin.options)))
    assert coordinator.aschebox is None
    assert (len(aschebox_ohne_hass.meldungen) > meldungen) is meldet
    if meldet:
        assert "Bitte den Pelletbrenner selbst wieder einschalten" in aschebox_ohne_hass.meldungen[-1]
    assert len(hass.entity_registry.eintraege) == 3, "ein Aussetzer nimmt nichts aus dem Register"


async def test_mit_viel_holz_wird_keine_dauer_gelernt(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 4 * 60, "Heizen", schritt=20)
    await warten(coordinator, plan, uhr, 20, "Bereit")
    zahl(hass, SEIT_ENTASCHUNG, 0, "kg")
    await warten(coordinator, plan, uhr, 25)
    assert plan.phase == "leeren"
    assert plan.gelernt is None


async def test_ohne_eigene_ein_aus_taste_gibt_es_keinen_plan(hass, twin):
    from .conftest import ohne_objekt

    hass.session.menu = ohne_objekt(hass.session.menu, SCHALTER)
    coordinator, _ = await setup_integration(hass, twin)
    assert coordinator.aschebox is None


async def test_nur_lesbar_gibt_es_keinen_plan(hass, twin):
    hass.session.nur_lesen = True
    coordinator, _ = await setup_integration(hass, twin)
    assert coordinator.pelletteil_def is None
    assert coordinator.aschebox is None


@pytest.mark.parametrize("key", ["kessel_zustand", "aschebox_verbrauch", "entaschung_verbrauch", "twin_einschub", "twin_zustand"])
async def test_nach_von_hand_zugeordneten_werten_schaltet_er_nicht(hass, twin, key):
    import eta_heating_ws

    coordinator, _ = await setup_integration(hass, twin)
    assert eta_heating_ws._aschebox_moeglich(coordinator) is True
    coordinator.von_hand.add(key)
    assert eta_heating_ws._aschebox_moeglich(coordinator) is False


async def test_die_kesselsperre_verlaesst_sich_nicht_auf_ihn(hass, twin, uhr, aschebox_ohne_hass):
    """Sie bedient die Taste des Stückholzkessels, und die schaltet am Ende niemand sonst ein."""
    _, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    assert plan.phase == "glutabbrand"
    assert plan.haelt_kessel_aus is False


async def test_was_er_schaltet_steht_im_logbuch(hass, twin, uhr, aschebox_ohne_hass):
    from .test_logbuch import eintraege

    _, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await plan.abbrechen()
    zeilen = [f"{eintrag['name']} {eintrag['message']}" for eintrag in eintraege(hass)]
    assert zeilen[-2:] == [
        "Pelletbrenner von Ein auf Aus gestellt – Aschebox-Plan",
        "Pelletbrenner von Aus auf Ein gestellt – Aschebox-Plan",
    ]


async def test_der_pelletbrenner_hat_seinen_eigenen_schalter(hass, twin):
    """Beim Einrichten wird nichts geschrieben, und jeder Schalter bedient nur seine eigene Taste."""
    from eta_heating_ws import switch as switch_platform

    coordinator, nach_name = await setup_integration(hass, twin)
    assert hass.session.gesetzte_werte == []
    schalter: list = []
    await switch_platform.async_setup_entry(hass, twin, schalter.extend)
    nach_schluessel = {s.translation_key: s for s in schalter}
    pellets, holz = nach_schluessel["twin_schalter"], nach_schluessel["kessel_schalter"]
    assert pellets.entity_id == "switch.eta_heizung_pelletbrenner"
    for einer in (pellets, holz):
        einer.hass = hass
        einer.async_write_ha_state = lambda: None
    definition = coordinator.pelletteil_def
    assert definition["uri"] == SCHALTER
    await pellets.async_turn_off()
    await holz.async_turn_off()
    adressen = [uri for uri, _ in hass.session.gesetzte_werte]
    assert adressen == [SCHALTER, coordinator.switch_defs["kessel_schalter"]["uri"]]
    assert hass.session.gesetzte_werte[0][1] == definition["aus_roh"]

    assert coordinator.sensor_defs["twin_schalter"]["platform"] == "switch"
    assert coordinator.sensor_defs["twin_zustand"]["uri"] == ZUSTAND_DARUEBER
    assert [s for s in nach_name.values() if (s.unique_id or "").endswith("twin_zustand")], "er ist auch ein Sensor"
    for key in ("twin_geblaese", "twin_entaschung", "twin_aschebox"):
        assert coordinator.sensor_defs[key]["platform"] == "plan"
        assert not [s for s in nach_name.values() if (s.unique_id or "").endswith(key)]


async def test_schaltet_ihn_jemand_waehrend_des_plans_ein_endet_der_plan(hass, twin, uhr, aschebox_ohne_hass):
    """Der Schalter in Home Assistant wirkt wie die Taste am Display."""
    from eta_heating_ws import switch as switch_platform

    coordinator, plan = await aufbauen(hass, twin, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    schalter: list = []
    await switch_platform.async_setup_entry(hass, twin, schalter.extend)
    pellets = next(s for s in schalter if s.translation_key == "twin_schalter")
    pellets.hass = hass
    pellets.async_write_ha_state = lambda: None
    await pellets.async_turn_on()
    uhr.weiter(minutes=15)
    await abfrage(coordinator, plan)
    assert plan.phase == "aus"



@pytest.fixture
def mit_zustand_darueber(hass, twin):
    """So führt ihn die gemeldete Anlage, von der das Menü stammt: nur im Menüpunkt darüber."""
    text(hass, ZUSTAND_DARUEBER, "Bereit")
    return twin


async def test_bei_pellet_betrieb_entscheidet_der_pelletteil(hass, mit_zustand_darueber, uhr, aschebox_ohne_hass):
    """"Pellet Betrieb" heißt nur, dass kein Holz brennt. So stand es dort auch, während der Pelletteil entaschte."""
    coordinator, plan = await aufbauen(hass, mit_zustand_darueber, uhr)
    assert coordinator.discovered_uris["twin_zustand"] == ZUSTAND_DARUEBER
    for wort, lage in (
        ("Ausgeschaltet", "aus"), ("Bereit", "aus"), ("Entaschen", "entascht"), ("Startvorgang", "brennt"),
        ("Heizen", "brennt"), ("Abstellen", "brennt"), ("Glutabbrand", "brennt"), ("Störung", "störung"),
        ("Etwas Neues", "ungewiss"),
    ):
        text(hass, ZUSTAND_DARUEBER, wort)
        await coordinator.async_refresh()
        assert plan._lage("pellet betrieb") == lage, wort
        assert plan._lage("heizen") in ("brennt", "entascht", "störung"), "das Holz"


async def test_bleibt_pellet_betrieb_stehen_laeuft_der_plan_trotzdem_durch(
    hass, mit_zustand_darueber, uhr, aschebox_ohne_hass
):
    coordinator, plan = await aufbauen(hass, mit_zustand_darueber, uhr)
    text(hass, ZUSTAND_DARUEBER, "Heizen")
    hass.session.kessel_zustand = "Pellet Betrieb"
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    text(hass, ZUSTAND_DARUEBER, "Glutabbrand")
    await warten(coordinator, plan, uhr, 40, "Pellet Betrieb")
    assert plan.phase == "glutabbrand"
    text(hass, ZUSTAND_DARUEBER, "Ausgeschaltet")
    await warten(coordinator, plan, uhr, 20, "Pellet Betrieb")
    assert plan.phase == "entaschen"
    text(hass, ZUSTAND_DARUEBER, "Entaschen")
    await warten(coordinator, plan, uhr, 10, "Pellet Betrieb")
    text(hass, ZUSTAND_DARUEBER, "Ausgeschaltet")
    await warten(coordinator, plan, uhr, 20, "Pellet Betrieb")
    assert plan.phase == "leeren"
    await warten(coordinator, plan, uhr, 30, "Pellet Betrieb")
    assert plan.phase == "leeren", "das ist kein neues Feuer"
    await warten(coordinator, plan, uhr, 5, "Heizen")
    assert plan.phase == "glutabbrand", "Holz dagegen schon"


async def test_ohne_eigenen_zustand_zaehlen_taste_einschub_und_geblaese(hass, twin, uhr, aschebox_ohne_hass):
    coordinator, plan = await aufbauen(hass, twin, uhr)
    hass.session.kessel_zustand = "Pellet Betrieb"
    await coordinator.async_refresh()
    assert plan._lage("pellet betrieb") == "brennt", "die Taste steht auf Ein"
    zahl(hass, GEBLAESE, 900)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await warten(coordinator, plan, uhr, 90, "Pellet Betrieb")
    assert plan.phase == "glutabbrand", "das Gebläse läuft noch"
    assert plan._lage("pellet betrieb") == "brennt"
    zahl(hass, GEBLAESE, 0)
    await warten(coordinator, plan, uhr, 20, "Pellet Betrieb")
    assert plan.phase == "entaschen"


async def test_bei_pellet_betrieb_zaehlt_das_geblaese_immer(hass, mit_zustand_darueber, uhr, aschebox_ohne_hass):
    """Sonst gälte der Stückholzteil nach einer Stunde als aus, obwohl dort noch etwas glüht."""
    coordinator, plan = await aufbauen(hass, mit_zustand_darueber, uhr)
    zahl(hass, GEBLAESE, 900)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    text(hass, ZUSTAND_DARUEBER, "Ausgeschaltet")
    await warten(coordinator, plan, uhr, 120, "Pellet Betrieb")
    assert plan.phase == "glutabbrand"
    await warten(coordinator, plan, uhr, 65, "Bereit")
    assert plan.phase == "entaschen", "meldet der Kessel selbst Bereit, genügt das wie bisher"


async def test_ist_der_eigene_zustand_nicht_mehr_lesbar_gilt_pellet_betrieb_als_feuer(
    hass, mit_zustand_darueber, uhr, aschebox_ohne_hass, monkeypatch
):
    coordinator, plan = await aufbauen(hass, mit_zustand_darueber, uhr)
    assert plan._lage("pellet betrieb") == "aus"
    monkeypatch.setattr(coordinator, "sensor_status", lambda key: "nicht_erreichbar")
    assert plan._lage("pellet betrieb") == "brennt"


async def test_ein_alter_eigener_zustand_gilt_nie_als_aus(
    hass, mit_zustand_darueber, uhr, aschebox_ohne_hass, monkeypatch
):
    """Kam er zuletzt nicht mehr an, steht dort noch das letzte Wort. Darauf baut der Plan nicht."""
    coordinator, plan = await aufbauen(hass, mit_zustand_darueber, uhr)
    await abschalten(hass, plan, uhr, aschebox_ohne_hass)
    await coordinator.async_refresh()
    assert plan._pelletteil_steht()
    assert plan._lage("pellet betrieb") == "aus" and plan._lage("bereit") == "aus"
    monkeypatch.setattr(coordinator, "sensor_status", lambda key: "nicht_erreichbar" if key == "twin_zustand" else "ok")
    assert plan._lage("pellet betrieb") == "ungewiss" and plan._lage("bereit") == "ungewiss"
    assert plan._lage("heizen") == "brennt"
