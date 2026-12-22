"""Heizsaison-Rückblick: Pellets und Kosten je Saison, Vergleich zum Vorjahr.

Eine Heizsaison läuft vom 1. Juli bis zum 30. Juni, ein volles Jahr mit
dem Warmwasser im Sommer. Gerechnet wird aus der Langzeitstatistik von
Home Assistant: je Tag der Zuwachs des Gesamtverbrauchs und das Mittel
der Außentemperatur. Deshalb gibt es auch die vergangene Saison, sofern
Home Assistant die beiden Werte damals schon aufgezeichnet hat.

Der Vergleich rechnet die Kälte heraus. Ein kalter Winter braucht mehr
Pellets, ohne dass die Heizung schlechter arbeitet. Je Tag zählen die
Heizgradtage nach VDI 3807: unter 15 °C Tagesmittel die Differenz zu
20 °C. Verglichen werden die Pellets je Heizgradtag seit Saisonbeginn mit
denselben Tagen der Vorsaison. Plus heißt: mehr Pellets je kalten Tag
als im Vorjahr.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable

from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SAISON_BEGINN_MONAT = 7
"""Im Juli beginnt eine neue Heizsaison, am ersten Tag."""

HEIZGRENZE = 15.0
"""Unter diesem Tagesmittel draußen zählt ein Tag als Heiztag, nach VDI 3807."""

RAUMTEMPERATUR = 20.0
"""Gegen diese Raumtemperatur zählen die Heizgradtage eines Heiztags."""

MINDEST_GRADTAGE = 100.0
"""So viele Heizgradtage braucht der Vergleich in beiden Zeiträumen.

Im Sommer und Frühherbst gibt es kaum Heiztage; die Pellets gehen dann
fast nur ins Warmwasser, und ein Verhältnis je Gradtag sagte nichts.
"""

AKTUALISIERUNG = timedelta(hours=1)
"""So oft rechnet der Rückblick neu - die Statistik wächst stündlich."""


def saison_beginn(tag: date) -> date:
    """Der erste Tag der Heizsaison, in der dieser Tag liegt."""
    jahr = tag.year if tag.month >= SAISON_BEGINN_MONAT else tag.year - 1
    return date(jahr, SAISON_BEGINN_MONAT, 1)


def saison_name(beginn: date) -> str:
    """Die Saison als Text, etwa "2025/26"."""
    return f"{beginn.year}/{(beginn.year + 1) % 100:02d}"


def heizgradtage(tagesmittel: float) -> float:
    """Die Heizgradtage eines Tages, nach VDI 3807 mit 20 °C innen und 15 °C Heizgrenze."""
    return RAUMTEMPERATUR - tagesmittel if tagesmittel < HEIZGRENZE else 0.0


def _vorjahrestag(tag: date) -> date:
    """Derselbe Tag ein Jahr früher - der 29. Februar wird zum 28."""
    try:
        return tag.replace(year=tag.year - 1)
    except ValueError:
        return tag.replace(year=tag.year - 1, day=28)


@dataclass
class Rueckblick:
    """Was der Rückblick an einem Tag ergibt. None heißt: dafür reicht die Statistik nicht."""

    saison: str
    vorsaison: str
    verbrauch: float | None = None
    verbrauch_vorsaison: float | None = None
    vorsaison_vollstaendig: bool = False
    verbrauch_vorjahr_bis_heute: float | None = None
    gradtage: float | None = None
    gradtage_vorjahr: float | None = None
    vergleich: float | None = None
    daten_ab: date | None = None
    details: dict = field(default_factory=dict)


def rueckblick(
    verbrauch: dict[date, float],
    temperatur: dict[date, float],
    heute: date,
) -> Rueckblick:
    """Rechnet Saison, Vorsaison und Vergleich aus Tageswerten.

    verbrauch: je Tag der Zuwachs des Gesamtverbrauchs in kg. temperatur:
    je Tag das Mittel draußen in °C. heute zählt mit, so weit er schon
    gelaufen ist.

    Die Vorsaison gilt als vollständig, wenn die Statistik spätestens an
    ihrem ersten Tag beginnt. Der Vergleich braucht für alle verglichenen
    Tage beider Zeiträume Verbrauch und Temperatur und in beiden
    MINDEST_GRADTAGE.
    """
    beginn = saison_beginn(heute)
    vorbeginn = _vorjahrestag(beginn)
    vorjahr_heute = _vorjahrestag(heute)
    ergebnis = Rueckblick(saison=saison_name(beginn), vorsaison=saison_name(vorbeginn))
    if not verbrauch:
        return ergebnis
    ergebnis.daten_ab = min(verbrauch)

    def summe(werte: dict[date, float], von: date, bis: date) -> float:
        return sum(wert for tag, wert in werte.items() if von <= tag <= bis)

    ergebnis.verbrauch = round(summe(verbrauch, beginn, heute), 1)
    if any(vorbeginn <= tag < beginn for tag in verbrauch):
        ergebnis.verbrauch_vorsaison = round(summe(verbrauch, vorbeginn, beginn - timedelta(days=1)), 1)
        ergebnis.vorsaison_vollstaendig = ergebnis.daten_ab <= vorbeginn
    if ergebnis.daten_ab > vorbeginn:
        return ergebnis

    ergebnis.verbrauch_vorjahr_bis_heute = round(summe(verbrauch, vorbeginn, vorjahr_heute), 1)
    tage = [beginn + timedelta(days=i) for i in range((heute - beginn).days + 1)]
    vortage = [_vorjahrestag(tag) for tag in tage]
    if not all(tag in temperatur for tag in tage + vortage):
        return ergebnis
    gradtage = sum(heizgradtage(temperatur[tag]) for tag in tage)
    gradtage_vorjahr = sum(heizgradtage(temperatur[tag]) for tag in vortage)
    ergebnis.gradtage = round(gradtage, 1)
    ergebnis.gradtage_vorjahr = round(gradtage_vorjahr, 1)
    if gradtage < MINDEST_GRADTAGE or gradtage_vorjahr < MINDEST_GRADTAGE:
        return ergebnis
    je_gradtag = ergebnis.verbrauch / gradtage
    je_gradtag_vorjahr = ergebnis.verbrauch_vorjahr_bis_heute / gradtage_vorjahr
    if je_gradtag_vorjahr <= 0:
        return ergebnis
    ergebnis.vergleich = round((je_gradtag / je_gradtag_vorjahr - 1) * 100, 1)
    ergebnis.details = {
        "kg_je_gradtag": round(je_gradtag, 2),
        "kg_je_gradtag_vorjahr": round(je_gradtag_vorjahr, 2),
    }
    return ergebnis


def _tag(beginn) -> date:
    """Der lokale Tag, an dem ein Statistikeintrag beginnt - als Zahl oder als Zeitpunkt."""
    zeit = dt_util.utc_from_timestamp(beginn) if isinstance(beginn, (int, float)) else beginn
    return dt_util.as_local(zeit).date()


async def async_tageswerte(
    hass: HomeAssistant, verbrauch_id: str, temperatur_id: str | None, ab: datetime
) -> tuple[dict[date, float], dict[date, float]]:
    """Je Tag der Zuwachs des Gesamtverbrauchs und das Mittel draußen, aus der Langzeitstatistik."""
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.statistics import statistics_during_period

    ids = {verbrauch_id} | ({temperatur_id} if temperatur_id else set())
    daten = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        ab,
        None,
        ids,
        "day",
        {"temperature": UnitOfTemperature.CELSIUS, "mass": "kg"},
        {"change", "mean"},
    )
    verbrauch = {
        _tag(z["start"]): z["change"]
        for z in daten.get(verbrauch_id, [])
        if z.get("change") is not None
    }
    temperatur = {
        _tag(z["start"]): z["mean"]
        for z in daten.get(temperatur_id, [])
        if z.get("mean") is not None
    } if temperatur_id else {}
    return verbrauch, temperatur


class ETASaisonKoordinator(DataUpdateCoordinator[Rueckblick]):
    """Rechnet den Heizsaison-Rückblick stündlich neu, siehe rueckblick."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry,
        statistik_ids: Callable[[], tuple[str | None, str | None]],
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_saison",
            config_entry=entry,
            update_interval=AKTUALISIERUNG,
        )
        self._statistik_ids = statistik_ids

    async def _async_update_data(self) -> Rueckblick:
        heute = dt_util.now().date()
        verbrauch_id, temperatur_id = self._statistik_ids()
        if verbrauch_id is None:
            return rueckblick({}, {}, heute)
        ab = dt_util.start_of_local_day(_vorjahrestag(saison_beginn(heute)))
        try:
            verbrauch, temperatur = await async_tageswerte(
                self.hass, verbrauch_id, temperatur_id, ab
            )
        except Exception as err:
            _LOGGER.debug("ETA Saison: Statistik nicht lesbar: %s", err)
            return rueckblick({}, {}, heute)
        return rueckblick(verbrauch, temperatur, heute)
