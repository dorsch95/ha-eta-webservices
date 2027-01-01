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
als im Vorjahr. Reicht die Aufzeichnung nicht bis zum Beginn der
Vorsaison zurück, beginnt der Vergleich am ersten Tag, den es in beiden
Saisons gibt.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable

from homeassistant.const import UnitOfTemperature, UnitOfVolume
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

MINDEST_TAGE = 14
"""So viele Tage braucht der Vergleich mit dem Vorjahr.

Der heutige Tag zählt nur, so weit er schon gelaufen ist, der im Vorjahr
ganz. In den ersten Tagen entschiede das über das Ergebnis.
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


def _folgejahrestag(tag: date) -> date:
    """Derselbe Tag ein Jahr später - der 29. Februar wird zum 1. März."""
    try:
        return tag.replace(year=tag.year + 1)
    except ValueError:
        return date(tag.year + 1, 3, 1)


def vergleichsbeginn(daten_ab: date, beginn: date) -> date:
    """Ab diesem Tag der Saison gibt es denselben Tag auch in der Vorsaison.

    Reicht die Aufzeichnung bis zum Beginn der Vorsaison zurück, ist das
    der Saisonbeginn. Sonst zählt der Tag nach dem ersten aufgezeichneten:
    Der erste begann mitten am Tag und ist nur zum Teil erfasst. In der
    ersten Saison mit Aufzeichnung liegt das Ergebnis erst in der nächsten.
    """
    if daten_ab <= _vorjahrestag(beginn):
        return beginn
    return _folgejahrestag(daten_ab + timedelta(days=1))


@dataclass
class Rueckblick:
    """Was der Rückblick an einem Tag ergibt. None heißt: dafür reicht die Statistik nicht.

    vergleich_ab ist der erste verglichene Tag dieser Saison, siehe
    vergleichsbeginn. verbrauch_vergleich und verbrauch_vorjahr_bis_heute
    gelten von dort bis heute, ebenso die Gradtage und der Vergleich.
    """

    saison: str
    vorsaison: str
    verbrauch: float | None = None
    verbrauch_vorsaison: float | None = None
    vorsaison_vollstaendig: bool = False
    vergleich_ab: date | None = None
    verbrauch_vergleich: float | None = None
    verbrauch_vorjahr_bis_heute: float | None = None
    gradtage: float | None = None
    gradtage_vorjahr: float | None = None
    vergleich: float | None = None
    daten_ab: date | None = None
    details: dict = field(default_factory=dict)
    monate: list[dict] = field(default_factory=list)


def monatswerte(
    verbrauch: dict[date, float], temperatur: dict[date, float], heute: date
) -> list[dict]:
    """Die zwölf Monate der Saison ab Juli, daneben dieselben Monate der Vorsaison.

    Je Monat der Pelletverbrauch in kg und das Mittel draußen in °C. None
    heißt: Aus diesem Monat gibt es keinen einzigen Tag - er liegt vor der
    Aufzeichnung oder noch in der Zukunft. Der laufende Monat ist erst zum
    Teil vorbei; vorjahr_bis_heute und temperatur_vorjahr_bis_heute nennen
    für ihn die Werte des Vorjahresmonats bis zum selben Tag, bei allen
    anderen fehlen sie. vorjahr_unvollstaendig steht an dem Monat, in dem
    die Aufzeichnung erst nach dem Ersten begann: Die Karte vergleicht ihn
    nicht, ein ganzer Monat stünde sonst neben einem halben.
    """

    def monat(werte: dict[date, float], jahr: int, nummer: int, bis: date | None = None) -> list[float]:
        return [
            wert
            for tag, wert in werte.items()
            if (tag.year, tag.month) == (jahr, nummer) and (bis is None or tag <= bis)
        ]

    def summe(werte: list[float]) -> float | None:
        return round(sum(werte), 1) if werte else None

    def mittel(werte: list[float]) -> float | None:
        return round(sum(werte) / len(werte), 1) if werte else None

    beginn = saison_beginn(heute)
    ab = min(verbrauch, default=None)
    ergebnis = []
    for versatz in range(12):
        nummer = (SAISON_BEGINN_MONAT - 1 + versatz) % 12 + 1
        jahr = beginn.year + (nummer < SAISON_BEGINN_MONAT)
        eintrag = {
            "monat": nummer,
            "verbrauch": summe(monat(verbrauch, jahr, nummer, heute)),
            "vorjahr": summe(monat(verbrauch, jahr - 1, nummer)),
            "temperatur": mittel(monat(temperatur, jahr, nummer, heute)),
            "temperatur_vorjahr": mittel(monat(temperatur, jahr - 1, nummer)),
        }
        if (jahr, nummer) == (heute.year, heute.month):
            bis = _vorjahrestag(heute)
            eintrag["vorjahr_bis_heute"] = summe(monat(verbrauch, jahr - 1, nummer, bis))
            eintrag["temperatur_vorjahr_bis_heute"] = mittel(
                monat(temperatur, jahr - 1, nummer, bis)
            )
        if ab is not None and ab.day > 1 and (ab.year, ab.month) == (jahr - 1, nummer):
            eintrag["vorjahr_unvollstaendig"] = True
        ergebnis.append(eintrag)
    return ergebnis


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
    ihrem ersten Tag beginnt. Der Vergleich mit dem Vorjahr beginnt am
    ersten Tag, den es in beiden Saisons gibt, und braucht MINDEST_TAGE.
    Witterungsbereinigt braucht er dazu für alle Tage beider Zeiträume die
    Temperatur und in beiden MINDEST_GRADTAGE.
    """
    beginn = saison_beginn(heute)
    vorbeginn = _vorjahrestag(beginn)
    vorjahr_heute = _vorjahrestag(heute)
    ergebnis = Rueckblick(saison=saison_name(beginn), vorsaison=saison_name(vorbeginn))
    if not verbrauch:
        return ergebnis
    ergebnis.daten_ab = min(verbrauch)
    ergebnis.monate = monatswerte(verbrauch, temperatur, heute)

    def summe(werte: dict[date, float], von: date, bis: date) -> float:
        return sum(wert for tag, wert in werte.items() if von <= tag <= bis)

    ergebnis.verbrauch = round(summe(verbrauch, beginn, heute), 1)
    if any(vorbeginn <= tag < beginn for tag in verbrauch):
        ergebnis.verbrauch_vorsaison = round(summe(verbrauch, vorbeginn, beginn - timedelta(days=1)), 1)
        ergebnis.vorsaison_vollstaendig = ergebnis.daten_ab <= vorbeginn
    ab = vergleichsbeginn(ergebnis.daten_ab, beginn)
    if (heute - ab).days + 1 < MINDEST_TAGE:
        return ergebnis

    ergebnis.vergleich_ab = ab
    ergebnis.verbrauch_vergleich = round(summe(verbrauch, ab, heute), 1)
    ergebnis.verbrauch_vorjahr_bis_heute = round(
        summe(verbrauch, _vorjahrestag(ab), vorjahr_heute), 1
    )

    def zeitraum(von: date, bis: date) -> list[date]:
        return [von + timedelta(days=i) for i in range((bis - von).days + 1)]

    tage, vortage = zeitraum(ab, heute), zeitraum(_vorjahrestag(ab), vorjahr_heute)
    if not all(tag in temperatur for tag in tage + vortage):
        return ergebnis
    gradtage = sum(heizgradtage(temperatur[tag]) for tag in tage)
    gradtage_vorjahr = sum(heizgradtage(temperatur[tag]) for tag in vortage)
    ergebnis.gradtage = round(gradtage, 1)
    ergebnis.gradtage_vorjahr = round(gradtage_vorjahr, 1)
    if gradtage < MINDEST_GRADTAGE or gradtage_vorjahr < MINDEST_GRADTAGE:
        return ergebnis
    je_gradtag = ergebnis.verbrauch_vergleich / gradtage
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
        {"temperature": UnitOfTemperature.CELSIUS, "mass": "kg", "volume": UnitOfVolume.CUBIC_METERS},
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
        faktor: Callable[[], float] = lambda: 1.0,
    ) -> None:
        """faktor: womit jeder Tagesverbrauch malgenommen wird, siehe ETADataUpdateCoordinator.verbrauch_faktor."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_saison",
            config_entry=entry,
            update_interval=AKTUALISIERUNG,
        )
        self._statistik_ids = statistik_ids
        self._faktor = faktor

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
        faktor = self._faktor()
        return rueckblick({tag: kg * faktor for tag, kg in verbrauch.items()}, temperatur, heute)
