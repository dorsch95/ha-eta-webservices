"""Holt die Daten für die Verbrauchsprognose und rechnet sie stündlich neu.

Die Tageswerte stammen aus der Langzeitstatistik von Home Assistant:
Stundenweise, wie viel der Verbrauchszähler zugelegt hat und wie warm es
draußen im Mittel war, siehe ETADataUpdateCoordinator.verbrauchszaehler. Die Statistik gibt es seit dem Einrichten der
Integration - die Prognose lernt deshalb sofort aus allem, was seitdem
angefallen ist, und nicht erst ab jetzt. Ist das Puffervolumen bekannt,
kommen die Stundenmittel der Pufferfühler dazu.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Callable

from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import prognose
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

LERNZEITRAUM = 730
"""So viele Tage zurück werden Werte aus der Statistik geholt."""

AKTUALISIERUNG = timedelta(hours=1)


def einzige_wetter_entitaet(hass: HomeAssistant) -> str | None:
    """Die Wetter-Entität, wenn es genau eine gibt.

    Bei mehreren ist nicht zu erraten, welche für den eigenen Ort gilt.
    """
    wetter = hass.states.async_entity_ids("weather")
    return wetter[0] if len(wetter) == 1 else None


def lokales_datum_aus_zeitstempel(zeit: float) -> date:
    return dt_util.as_local(dt_util.utc_from_timestamp(zeit)).date()


def lokale_stunde_aus_zeitstempel(zeit: float) -> tuple[date, int]:
    lokal = dt_util.as_local(dt_util.utc_from_timestamp(zeit))
    return lokal.date(), lokal.hour


def lokales_datum_aus_text(text) -> date | None:
    zeit = dt_util.parse_datetime(text) if isinstance(text, str) else None
    return dt_util.as_local(zeit).date() if zeit else None


async def async_stundenwerte(
    hass: HomeAssistant,
    verbrauch_id: str,
    temperatur_id: str,
    heute: date,
    puffer_ids: list[str] | tuple[str, ...] = (),
) -> tuple[list, list, list[list]]:
    """Stündlicher Zuwachs des Gesamtverbrauchs und Stundenmittel draußen.

    Dazu je Pufferfühler seine Stundenmittel, in der Reihenfolge von
    puffer_ids.
    """
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.statistics import (
        statistics_during_period,
    )

    beginn = dt_util.start_of_local_day(heute - timedelta(days=LERNZEITRAUM))
    daten = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        beginn,
        None,
        {verbrauch_id, temperatur_id, *puffer_ids},
        "hour",
        {"temperature": UnitOfTemperature.CELSIUS, "mass": "kg"},
        {"change", "mean"},
    )
    verbrauch = [(z["start"], z.get("change")) for z in daten.get(verbrauch_id, [])]
    temperatur = [(z["start"], z.get("mean")) for z in daten.get(temperatur_id, [])]
    puffer = [
        [(z["start"], z.get("mean")) for z in daten.get(puffer_id, [])]
        for puffer_id in puffer_ids
    ]
    return verbrauch, temperatur, puffer


async def async_vorhersage(hass: HomeAssistant, wetter_id: str | None) -> dict[date, float]:
    """Tagesmittel der Wettervorhersage, oder nichts.

    Nimmt die Tagesvorhersage, sonst die für Tag und Nacht, sonst die
    stündliche - je nachdem, was der Wetterdienst anbietet.
    """
    if not wetter_id or hass.states.get(wetter_id) is None:
        return {}
    fahrenheit = hass.config.units.temperature_unit == UnitOfTemperature.FAHRENHEIT
    for art in ("daily", "twice_daily", "hourly"):
        try:
            antwort = await hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": wetter_id, "type": art},
                blocking=True,
                return_response=True,
            )
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.debug("ETA Prognose: %s-Vorhersage von %s nicht verfügbar: %s", art, wetter_id, err)
            continue
        eintraege = ((antwort or {}).get(wetter_id) or {}).get("forecast") or []
        tage = prognose.tagesmittel_aus_vorhersage(
            eintraege, art, lokales_datum_aus_text, fahrenheit
        )
        if tage:
            return tage
    return {}


def tage_vorbereiten(
    verbrauch: list,
    temperatur: list,
    puffer: list[list],
    quellen: list[dict],
    heute: date,
    kwh_je_kg: float,
    puffer_jetzt: float | None,
) -> tuple[list[prognose.Tag], float, int]:
    """Macht aus den Stundenwerten die Lerntage, gleicht die Puffer aus.

    Liefert die Tage, was heute schon verbrannt ist, und wie viele Tage um
    die Wärme im Puffer ausgeglichen wurden. Läuft im Executor: Bei zwei
    Jahren Verlauf sind das über hunderttausend Zeitumrechnungen, die den
    Event Loop sonst jede Stunde spürbar anhielten.
    """
    tage = prognose.tage_aus_stunden(
        verbrauch, temperatur, lokales_datum_aus_zeitstempel, heute
    )
    heute_schon = sum(
        wert or 0.0
        for zeit, wert in verbrauch
        if lokales_datum_aus_zeitstempel(zeit) == heute
    )
    if not quellen or kwh_je_kg <= 0:
        return tage, heute_schon, 0
    je_puffer, start = [], 0
    for quelle in quellen:
        reihen = puffer[start:start + len(quelle["ids"])]
        start += len(quelle["ids"])
        je_puffer.append((
            prognose.puffer_tagesenden(reihen, lokale_stunde_aus_zeitstempel),
            quelle["volumen"] * prognose.WASSER_KWH_JE_LITER_KELVIN,
        ))
    energie = prognose.puffer_energie_enden(je_puffer)
    tage, puffer_tage = prognose.puffer_ausgleichen(tage, energie, 1.0, kwh_je_kg)
    gestern = energie.get(heute - timedelta(days=1))
    if gestern is not None and puffer_jetzt is not None:
        heute_schon -= (puffer_jetzt - gestern) / kwh_je_kg
    return tage, heute_schon, puffer_tage


class ETAPrognoseKoordinator(DataUpdateCoordinator[prognose.Ergebnis]):
    """Rechnet Verbrauchsprognose und Reichweite des Lagers.

    Scheitert etwas - kein Recorder, keine Vorhersage -, gibt es trotzdem
    ein Ergebnis mit einem verständlichen Status statt eines Fehlers.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry,
        haupt,
        wetter_wahl: str | None,
        statistik_ids: Callable[[], tuple[str | None, str | None]],
        puffer_quellen: Callable[[], list[dict]] = list,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_prognose",
            config_entry=entry,
            update_interval=AKTUALISIERUNG,
        )
        self.haupt = haupt
        self.wetter_wahl = wetter_wahl
        self.wetter_id: str | None = None
        self._statistik_ids = statistik_ids
        self._puffer_quellen = puffer_quellen
        self.puffer_tage = 0
        self._gegenrechnung_bis: tuple[date | None, float] | None = None
        self._gegenrechnung = None
        self.vorhersage_tage = 0
        self._gerechnet_mit: tuple[float | None, float | None] | None = None

    def _wetter(self) -> str | None:
        """Die gewählte Wetter-Entität; ohne Wahl die einzige, die es gibt.

        Ein leerer Eintrag heißt: bewusst keine Vorhersage.
        """
        if self.wetter_wahl is None:
            return einzige_wetter_entitaet(self.hass)
        return self.wetter_wahl or None

    def _zahl(self, key: str) -> float | None:
        wert = (self.haupt.data or {}).get(key)
        try:
            return float(wert.value) if wert is not None else None
        except (TypeError, ValueError):
            return None

    def _lager(self) -> tuple[float | None, float | None]:
        return self._zahl("lager_vorrat"), self._zahl("lager_warngrenze")

    def _asche_rest(self) -> float | None:
        """Wie viele kg Brennstoff noch verbrennen, bis die Aschebox geleert werden soll.

        Beides nennt die Anlage: den Verbrauch seit dem letzten Leeren und
        die eingestellte Menge, nach der sie das Leeren verlangt. Ist die
        schon erreicht, bleibt 0. Der Verlauf ist mit dem Faktor für
        Hackgut malgenommen, also auch dieser Rest - das Datum bleibt so,
        wie die Heizung zählt.
        """
        verbrauch, schwelle = self._zahl("aschebox_verbrauch"), self._zahl("aschebox_schwelle")
        if verbrauch is None or schwelle is None or schwelle <= 0:
            return None
        return max(0.0, schwelle - verbrauch) * self.haupt.verbrauch_faktor

    @callback
    def bestand_pruefen(self) -> None:
        """Rechnet gleich neu, wenn geliefert oder die Aschebox geleert wurde.

        Beides vergrößert einen Rest, mit dem zuletzt gerechnet wurde - den
        Vorrat im Lager oder den Platz in der Aschebox. Im Betrieb werden
        beide nur kleiner; dafür genügt die stündliche Rechnung.
        """
        if self._gerechnet_mit is None:
            return
        jetzt = (self._lager()[0], self._asche_rest())
        if any(
            neu is not None and (alt is None or neu > alt + 1)
            for neu, alt in zip(jetzt, self._gerechnet_mit)
        ):
            self._gerechnet_mit = jetzt
            self.config_entry.async_create_task(self.hass, self.async_request_refresh())

    def _puffer(self) -> list[dict]:
        """Die Puffer, deren Wärme ausgeglichen wird - mit bekanntem Volumen.

        Jeder Eintrag nennt die Statistik-IDs seiner Fühler ("ids"), ihre
        Schlüssel für die aktuellen Werte ("schluessel") und das Volumen.
        """
        return [q for q in self._puffer_quellen() if q.get("ids") and q.get("volumen")]

    def _puffer_jetzt(self, quellen: list[dict]) -> float | None:
        """Wärme in allen Puffern gerade eben (kWh), aus den Messwerten der Anlage."""
        summe = 0.0
        for quelle in quellen:
            werte = prognose.puffer_temperaturen(self.haupt.data, quelle["schluessel"])
            if not werte:
                return None
            summe += (
                sum(werte) / len(werte) * quelle["volumen"] * prognose.WASSER_KWH_JE_LITER_KELVIN
            )
        return summe

    async def _async_update_data(self) -> prognose.Ergebnis:
        heute = dt_util.now().date()
        verbrauch_id, temperatur_id = self._statistik_ids()
        if not verbrauch_id or not temperatur_id:
            return prognose.Ergebnis(status="wartet auf Gesamtverbrauch und Außentemperatur")
        quellen = self._puffer()
        puffer_ids = [i for quelle in quellen for i in quelle["ids"]]
        kwh_je_kg = getattr(self.haupt, "brennstoff_kwh_per_kg", 0.0) * prognose.KESSEL_WIRKUNGSGRAD
        try:
            verbrauch, temperatur, puffer = await async_stundenwerte(
                self.hass, verbrauch_id, temperatur_id, heute, puffer_ids
            )
        except (HomeAssistantError, KeyError, ValueError, RuntimeError) as err:
            _LOGGER.warning("ETA Prognose: Verlauf nicht lesbar: %s", err)
            return prognose.Ergebnis(status="Verlauf nicht lesbar")

        faktor = self.haupt.verbrauch_faktor
        verbrauch = [(zeit, None if kg is None else kg * faktor) for zeit, kg in verbrauch]
        tage, heute_schon, self.puffer_tage = await self.hass.async_add_executor_job(
            tage_vorbereiten,
            verbrauch,
            temperatur,
            puffer,
            quellen,
            heute,
            kwh_je_kg,
            self._puffer_jetzt(quellen),
        )
        self.wetter_id = self._wetter()
        vorhersage = await async_vorhersage(self.hass, self.wetter_id)
        self.vorhersage_tage = len(vorhersage)
        vorrat, grenze = self._lager()
        asche_rest = self._asche_rest()
        self._gerechnet_mit = (vorrat, asche_rest)

        letzter = tage[-1].datum if tage else None
        gegenrechnung = (
            self._gegenrechnung if (letzter, faktor) == self._gegenrechnung_bis else None
        )
        ergebnis = await self.hass.async_add_executor_job(
            prognose.berechnen,
            tage,
            heute,
            vorhersage,
            vorrat,
            grenze,
            heute_schon,
            gegenrechnung,
            asche_rest,
        )
        if ergebnis.bereit:
            self._gegenrechnung_bis = (letzter, faktor)
            self._gegenrechnung = (
                ergebnis.treffsicherheit,
                ergebnis.verglichene_tage,
                ergebnis.gestern_prognose,
                ergebnis.gestern_tatsaechlich,
            )
        return ergebnis
