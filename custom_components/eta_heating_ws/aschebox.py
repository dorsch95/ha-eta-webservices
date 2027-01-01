"""Aschebox-Plan: Kessel rechtzeitig aus, entaschen, danach wieder ein.

Die Aschebox darf nur bei ausgeschaltetem Kessel abgenommen werden. Der
Nutzer wählt, wann er sie leeren will. So viel früher schaltet der Plan
den Kessel über seine Ein/Aus-Taste ab, dass Glutabbrand und Entaschung
bis dahin durch sind:

1. "geplant": Warten auf den Zeitpunkt zum Abschalten.
2. "glutabbrand": Kessel ist aus, die Glut brennt ab. Manche Kessel
   entaschen danach von selbst.
3. "entaschen": Sobald der Kessel "Bereit" oder "Ausgeschaltet" meldet,
   drückt der Plan die Entaschentaste - immer, auch nach einer Entaschung
   von selbst, damit auch der Rest der Asche herauskommt.
4. "leeren": Die Entaschung ist durch, eine Meldung sagt, dass die
   Aschebox geleert werden kann. Wird sie abgenommen und wieder
   eingesetzt, schaltet der Plan den Kessel wieder ein.

Die Dauer vom Abschalten bis zum Ende der Entaschung wird gemessen und
beim nächsten Mal genommen, mit ASCHEBOX_AUFSCHLAG obendrauf. Der Plan
übersteht einen Neustart von Home Assistant.

Schaltet jemand den Kessel wieder ein, endet der Plan - in jedem Schritt.
Endet er im Schritt "entaschen" vorzeitig, durch Abbrechen oder weil der
Kessel eingeschaltet wurde, steht die Entaschentaste noch auf "Ein". Sie
wird dann wie sonst erst zurückgestellt, wenn die Entaschung durch ist,
siehe AscheboxPlan._taste_nachholen.

Am SH TWIN gehört die Aschebox zum Pelletteil, zum Leeren müssen aber
beide Brenner aus sein. Dort läuft der Plan etwas anders, siehe TwinPlan.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import logbuch
from .api import ETAApiError
from .const import ALTE_DOMAIN, ASCHEBOX_AUFSCHLAG, ASCHEBOX_DAUER_ANFANG, DOMAIN, KESSEL_TASTE, TWIN_TASTE

_LOGGER = logging.getLogger(__name__)

EREIGNIS = f"{DOMAIN}_aschebox"
"""Wird bei jedem Schritt ausgelöst - etwa für eine Nachricht aufs Handy."""

ALTES_EREIGNIS = f"{ALTE_DOMAIN}_aschebox"
"""Der Name bis 0.25; kommt zusätzlich, damit Automatisierungen von damals
weiterlaufen."""

KEIN_FEUER = {"bereit", "ausgeschaltet"}
"""So meldet sich der Kessel, wenn Glutabbrand bzw. Entaschung durch sind."""

ENTASCHT_GERADE = {
    "entaschen",
    "vorbereiten auf entaschung",
    "glutabbrand wegen entaschung",
    "füllen gestoppt wegen entaschung",
}
"""Kessel-Zustände, an denen man sieht, dass die Entaschung läuft."""

BOX_FEHLT = {"aschebox fehlt", "glutabbrand weil aschebox fehlt"}
"""So meldet der Kessel eine abgenommene Aschebox."""

ANLAUFZEIT = timedelta(minutes=1)
"""So lange nach einem Schaltbefehl zählt der gemeldete Zustand noch nicht.

Die Anlage übernimmt einen Befehl nicht sofort in ihre Antworten.
"""

ENTASCHEN_HOECHSTENS = timedelta(minutes=20)
"""Zeigt sich die Entaschung so lange nicht, gilt sie trotzdem als durch."""

LEEREN_HOECHSTENS = timedelta(hours=2)
"""So lange wartet der Plan auf das Leeren, dann geht der Kessel wieder an.

Im Winter soll das Haus nicht auskühlen, nur weil niemand zur Aschebox
kam. Solange die Anlage "Aschebox fehlt" meldet, wartet er weiter.
"""

VERWERFEN_NACH = timedelta(hours=1)
"""Lag die gewünschte Zeit beim Neustart schon so lange zurück, entfällt der Plan."""

LAEUFT = ("glutabbrand", "entaschen", "leeren")
"""In diesen Schritten hat der Plan den Kessel ausgeschaltet."""

BLEIBT_GESPERRT = (
    "Der Kessel bleibt aus, weil er gesperrt ist - er geht wieder an, sobald die Sperre endet."
)
"""So endet eine Meldung, wenn der Plan den Kessel der Kesselsperre überlässt."""

TASTE_AUFGEBEN_NACH = timedelta(hours=2)
"""So lange nach dem Drücken wird versucht, die Entaschentaste nachträglich zurückzustellen."""

TWIN_RUHE = timedelta(minutes=15)
"""Am SH TWIN: So lange müssen beide Brenner am Stück aus sein, vor dem Entaschen und danach noch einmal.

Nicht jede Anlage führt für den Pelletteil einen eigenen Zustand. Ein
kurzer Blick auf den des Kessels genügt deshalb nicht.
"""

TWIN_BEREIT = timedelta(hours=1)
"""Am SH TWIN: Meldet der Kessel so lange am Stück "Bereit" oder "Ausgeschaltet", genügt das allein.

So lange nach dem Abschalten glüht nichts mehr. Sonst bliebe der
Pelletbrenner aus, wenn an einer Anlage etwa das Abgasgebläse nie 0
meldet.
"""

TWIN_ENTASCHEN_HOECHSTENS = timedelta(hours=1)
"""Am SH TWIN: Zeigt sich die Entaschung so lange nicht, gilt sie trotzdem als durch."""

TWIN_UNGEWISS_HOECHSTENS = timedelta(hours=2)
"""Am SH TWIN: Sagt der Zustand so lange weder, dass es brennt, noch, dass es aus ist, endet der Plan.

Dann ist womöglich gar kein Brenner in Betrieb, und das Haus kühlt aus.
"""

TWIN_WARTEN_HOECHSTENS = timedelta(hours=24)
"""Am SH TWIN: So lange wartet der Plan höchstens darauf, dass das Holz verbraucht ist."""

TWIN_LERNEN_BIS = timedelta(minutes=90)
"""Am SH TWIN: Dauerte es länger, hat Holz gebrannt. Das sagt nichts über das nächste Mal."""

BRENNT = ("heiz", "zünd", "startvorgang", "glut", "ausbrand", "abstellen", "pellet betrieb", "umschaltung auf stückholz")
"""Woran man einem Zustand des Kessels ansieht, dass Feuer brennt oder glüht.

Bei der Umschaltung auf Stückholz glüht der Pelletteil aus, während das
Holz anbrennt.
"""

PELLET_BETRIEB = "pellet betrieb"
"""So meldet sich der Stückholzteil eines SH TWIN, wenn er nicht mit Holz heizt.

Ob der Pelletbrenner gerade brennt, sagt das nicht: Eine gemeldete Anlage
nannte es auch, während er ausgeschaltet war und entaschte.
"""

PELLETTEIL_AUS = KEIN_FEUER | {"verriegelt"}
"""So meldet sich der Pelletteil eines SH TWIN, wenn er nicht arbeitet.

"Verriegelt" steht dort an einer gemeldeten Anlage, solange das Holz brennt.
"""

ANTRIEB_RUHT = {
    "aus",
    "halt",
    "halt (ohne endschalter)",
    "halt (end)",
    "halt (kurz)",
    "halt (verriegelt)",
    "halt (sicherung defekt)",
    "fertig",
    "wartungsposition",
    "fehler (gehen)",
    "fehler (kommen)",
    "keine klemme zugewiesen",
    "klemme nicht verfügbar",
}
"""So meldet sich der Antrieb der Entaschung am SH TWIN, wenn er steht.

Aus der Liste seiner Zustände an einer gemeldeten Anlage. Nach dem Lauf
steht dort womöglich ein anderes dieser Worte als davor. Auch bei einem
Fehler steht er, als Entaschung zählt das nicht.
"""

BOX_HERAUSGENOMMEN = {
    "nein": True,
    "ja": False,
    "verriegelt": False,
    "sicherung defekt": False,
    "keine klemme zugewiesen": False,
    "klemme nicht verfügbar": False,
}
"""Was der Schalter an der Aschebox eines SH TWIN über sie sagt, aus der Liste einer gemeldeten Anlage.

"Ja" steht dort bei eingesetzter Aschebox. Die übrigen Worte betreffen
nur den Schalter selbst.
"""

VERWAIST_HOECHSTENS = timedelta(days=1)
"""So lange wartet ein Plan, der nicht weiterlaufen kann, auf einen Start, bei dem es wieder geht."""

_SPEICHER_VERSION = 1


def _zeit(text: str | None) -> datetime | None:
    return dt_util.parse_datetime(text) if text else None


def _text(zeit: datetime | None) -> str | None:
    return zeit.isoformat() if zeit else None


def speicher(hass: HomeAssistant, entry_id: str, domain: str = DOMAIN) -> Store:
    """Wo sich der Plan über einen Neustart hinweg merkt, was er gelernt hat."""
    return Store(hass, _SPEICHER_VERSION, f"{domain}.aschebox_{entry_id}")


async def verwaisten_plan_melden(hass: HomeAssistant, entry_id: str) -> None:
    """Meldet einen Plan, der den Kessel ausgeschaltet hat und nicht weiterlaufen kann.

    Der Plan läuft nur, wenn Kessel-Schalter und Entaschentaste beim Start
    bestätigt sind. Fehlt das nach einem Neustart mitten im Plan, bliebe
    der Kessel aus, ohne dass es jemand merkt. Der Plan bleibt gespeichert
    und läuft beim nächsten Start weiter, bei dem die Anlage wieder
    antwortet - höchstens VERWAIST_HOECHSTENS lang, danach wird er
    verworfen.
    """
    lager = speicher(hass, entry_id)
    gespeichert = await lager.async_load() or {}
    plan = gespeichert.get("plan") or {}
    if plan.get("phase") not in LAEUFT:
        return
    if plan.get("war_aus"):
        await lager.async_save({**gespeichert, "plan": {"phase": "aus"}})
        return
    geraet, schalter = ("Pelletbrenner", "Ein/Aus-Taste") if plan.get("twin") else ("Kessel", "Kessel-Schalter")
    abgeschaltet = _zeit(plan.get("abgeschaltet_um"))
    endgueltig = abgeschaltet is None or dt_util.utcnow() - abgeschaltet > VERWAIST_HOECHSTENS
    nachricht = (
        f"Der Aschebox-Plan hat den {geraet} ausgeschaltet, kann aber nicht weiterlaufen: "
        + (
            f"{schalter} oder Entaschentaste stehen nicht mehr zur Verfügung. "
            "Der Plan ist beendet."
            if endgueltig
            else f"Die Anlage hat {schalter} oder Entaschentaste beim Start nicht bestätigt."
        )
        + f" Bitte den {geraet} selbst wieder einschalten."
    )
    _LOGGER.warning("ETA: %s", nachricht)
    persistent_notification.async_create(
        hass, nachricht, title="ETA Heizung: Aschebox", notification_id=f"{DOMAIN}_aschebox_{entry_id}"
    )
    if endgueltig:
        await lager.async_save({**gespeichert, "plan": {"phase": "aus"}})


class AscheboxPlan:
    """Führt den Plan Schritt für Schritt, angestoßen von jeder Abfrage."""

    geraet = "Kessel"
    """Was der Plan aus- und wieder einschaltet, so steht es in seinen Meldungen."""

    taste_ein_aus = KESSEL_TASTE
    bleibt_aus = BLEIBT_GESPERRT
    """So endet eine Meldung, wenn es am Ende ausgeschaltet bleibt."""

    hinweis_geplant = ""
    """Was die Meldung nach dem Planen zusätzlich sagt."""

    anfangsdauer = timedelta(seconds=ASCHEBOX_DAUER_ANFANG)
    """So lange vor der gewünschten Zeit schaltet der erste Plan ab."""

    entaschen_hoechstens = ENTASCHEN_HOECHSTENS
    lernen_bis: timedelta | None = None
    """Eine längere Dauer wird nicht gelernt."""

    def __init__(self, hass: HomeAssistant, coordinator) -> None:
        self.hass = hass
        self.coordinator = coordinator
        entry_id = coordinator.config_entry.entry_id
        self._speicher = speicher(hass, entry_id)
        self._meldung_id = f"{DOMAIN}_aschebox_{entry_id}"
        self._daten: dict = {"phase": "aus"}
        self._gelernt: float | None = None
        self._zuhoerer: list[Callable[[], None]] = []
        self._abbestellen: list[Callable[[], None]] = []
        self._zeitgeber: Callable[[], None] | None = None
        self._sperre = asyncio.Lock()

    @property
    def phase(self) -> str:
        return self._daten.get("phase", "aus")

    @property
    def haelt_kessel_aus(self) -> bool:
        """Ob der Plan den Kessel ausgeschaltet hat und ihn an seinem Ende wieder einschaltet."""
        return self.phase in LAEUFT

    def haelt_aus(self, taste: str) -> bool:
        """Dasselbe für eine bestimmte Ein/Aus-Taste, für die Kesselsperre."""
        return taste == KESSEL_TASTE and self.haelt_kessel_aus

    async def einschalten_uebernehmen(self) -> None:
        """Die Kesselsperre endet, während der Plan läuft: Am Ende schaltet er selbst ein. Das tut er hier immer."""

    @property
    def _kesselsperre(self):
        """Die Sperre für die Taste, die dieser Plan bedient, falls es sie gibt."""
        sperre = self.coordinator.kesselsperre
        return None if sperre is None else sperre.teil(self.taste_ein_aus)

    @property
    def ziel(self) -> datetime | None:
        """Wann der Nutzer die Aschebox leeren will."""
        return _zeit(self._daten.get("ziel"))

    @property
    def abschalten_um(self) -> datetime | None:
        return _zeit(self._daten.get("abschalten_um"))

    @property
    def dauer(self) -> timedelta:
        """Wie lange vor der gewünschten Zeit der Kessel ausgeht."""
        if self._gelernt is None:
            return self.anfangsdauer
        return timedelta(seconds=self._gelernt + ASCHEBOX_AUFSCHLAG)

    @property
    def gelernt(self) -> timedelta | None:
        """Wie lange Glutabbrand und Entaschung zuletzt gedauert haben."""
        return None if self._gelernt is None else timedelta(seconds=self._gelernt)

    def zuhoeren(self, rueckruf: Callable[[], None]) -> Callable[[], None]:
        """Meldet jede Änderung des Plans, etwa an die Entitäten."""
        self._zuhoerer.append(rueckruf)
        return lambda: self._zuhoerer.remove(rueckruf)

    async def laden(self) -> None:
        """Holt Plan und gelernte Dauer aus dem Speicher."""
        gespeichert = await self._speicher.async_load() or {}
        self._gelernt = gespeichert.get("gelernt")
        self._daten = gespeichert.get("plan") or {"phase": "aus"}
        if self.phase == "geplant":
            ziel = self.ziel
            if ziel is None or ziel + VERWERFEN_NACH < dt_util.utcnow():
                _LOGGER.info("ETA: Aschebox-Plan für %s ist abgelaufen, verworfen", ziel)
                self._daten = self._aus()
                await self._sichern()

    def starten(self) -> None:
        """Hört auf jede Abfrage und plant den Zeitpunkt zum Abschalten."""
        self._abbestellen.append(self.coordinator.async_add_listener(self._abgefragt))
        if self.phase == "geplant":
            self._zeitgeber_stellen()

    def stoppen(self) -> None:
        for abbestellen in self._abbestellen:
            abbestellen()
        self._abbestellen.clear()
        self._zeitgeber_loeschen()

    async def planen(self, ziel: datetime) -> None:
        """Legt fest, wann die Aschebox geleert werden soll.

        Solange der Kessel noch nicht ausgeschaltet wurde, lässt sich die
        Zeit ändern. Liegt der Zeitpunkt zum Abschalten schon zurück, geht
        der Kessel sofort aus - leeren lässt sich dann etwas später.
        """
        if self.phase not in ("aus", "geplant"):
            raise HomeAssistantError(
                "Der Aschebox-Plan läuft schon - erst abbrechen, dann neu planen"
            )
        ziel = dt_util.as_utc(ziel)
        if ziel <= dt_util.utcnow():
            raise HomeAssistantError("Die Zeit zum Leeren muss in der Zukunft liegen")
        self._daten = {
            **self._aus(),
            **self._kennzeichen(),
            "phase": "geplant",
            "ziel": _text(ziel),
            "abschalten_um": _text(ziel - self.dauer),
        }
        await self._sichern()
        self._zeitgeber_stellen()
        self._melden(
            f"Aschebox leeren geplant: Der {self.geraet} geht um "
            f"{self._uhrzeit(self.abschalten_um)} aus.{self.hinweis_geplant}"
        )

    def _kennzeichen(self) -> dict:
        """Was der gespeicherte Plan zusätzlich über sich weiß."""
        return {}

    async def abbrechen(self) -> None:
        """Beendet den Plan. Hat er den Kessel ausgeschaltet, geht er vorher wieder an.

        Lässt sich der Kessel gerade nicht einschalten, bleibt der Plan
        bestehen - sonst wäre der Kessel aus und niemand schaltete ihn mehr
        ein. Der Knopf meldet den Fehler und lässt sich erneut drücken.
        Ein gesperrter Kessel bleibt aus, siehe _wieder_einschalten.
        """
        async with self._sperre:
            phase = self.phase
            eingeschaltet = phase in LAEUFT and await self._wieder_einschalten()
            self._zeitgeber_loeschen()
            self._daten = self._aus()
            await self._sichern()
            if eingeschaltet:
                self._melden(f"Aschebox-Plan abgebrochen, der {self.geraet} ist wieder eingeschaltet.")
            elif phase in LAEUFT:
                self._melden(f"Aschebox-Plan abgebrochen. {self.bleibt_aus}")
            else:
                self._melden("Aschebox-Plan abgebrochen.")

    def _zeitgeber_stellen(self) -> None:
        self._zeitgeber_loeschen()
        zeitpunkt = self.abschalten_um
        if zeitpunkt is None:
            return
        if zeitpunkt <= dt_util.utcnow():
            self.hass.async_create_task(self._abschalten())
            return
        self._zeitgeber = async_track_point_in_utc_time(
            self.hass, self._zeit_erreicht, zeitpunkt
        )

    def _zeitgeber_loeschen(self) -> None:
        if self._zeitgeber is not None:
            self._zeitgeber()
            self._zeitgeber = None

    @callback
    def _zeit_erreicht(self, _jetzt: datetime) -> None:
        self._zeitgeber = None
        self.hass.async_create_task(self._abschalten())

    async def _abschalten(self) -> None:
        async with self._sperre:
            if self.phase != "geplant":
                return
            try:
                await self._kessel(ein=False)
            except HomeAssistantError as err:
                self._daten = self._aus()
                await self._sichern()
                self._melden(f"Aschebox-Plan abgebrochen: {self.geraet} ließ sich nicht ausschalten ({err}).")
                return
            self._daten.update(
                phase="glutabbrand", abgeschaltet_um=_text(dt_util.utcnow())
            )
            await self._sichern()
            self._melden(self._text_ausgeschaltet())

    def _text_ausgeschaltet(self) -> str:
        return "Kessel ausgeschaltet, die Glut brennt ab. Danach wird entascht."

    @callback
    def _abgefragt(self) -> None:
        """Ein Schritt je voller Abfrage - die schnelle Gruppe treibt den Plan nicht."""
        if (self.phase in LAEUFT or "taste" in self._daten) and self.coordinator.volle_abfrage:
            self.hass.async_create_task(self.weiter())

    async def weiter(self) -> None:
        """Ein Schritt nach jeder Abfrage der Anlage."""
        if self._sperre.locked():
            return
        async with self._sperre:
            zustand = self._kessel_zustand()
            jetzt = dt_util.utcnow()
            if "taste" in self._daten:
                await self._taste_nachholen(zustand, jetzt)
            if self.phase == "glutabbrand":
                await self._nach_glutabbrand(zustand, jetzt)
            elif self.phase == "entaschen":
                await self._nach_entaschen(zustand, jetzt)
            elif self.phase == "leeren":
                await self._nach_leeren(zustand, jetzt)

    async def _nach_glutabbrand(self, zustand: str | None, jetzt: datetime) -> None:
        abgeschaltet = _zeit(self._daten.get("abgeschaltet_um")) or jetzt
        if jetzt - abgeschaltet < ANLAUFZEIT:
            return
        if self._von_hand_eingeschaltet():
            await self._beenden(f"Aschebox-Plan beendet: Der {self.geraet} wurde wieder eingeschaltet.")
            return
        if zustand not in KEIN_FEUER:
            return
        try:
            await self._taste(self.coordinator.entaschen_def["ein_roh"])
        except HomeAssistantError as err:
            _LOGGER.warning("ETA: Entaschentaste nicht gedrückt, neuer Versuch: %s", err)
            return
        self._daten.pop("taste", None)
        self._daten.update(phase="entaschen", gedrueckt_um=_text(jetzt), entascht=False)
        await self._sichern()
        self._melden("Glutabbrand fertig, der Kessel entascht.")

    async def _nach_entaschen(self, zustand: str | None, jetzt: datetime) -> None:
        if self._von_hand_eingeschaltet():
            await self._beenden(f"Aschebox-Plan beendet: Der {self.geraet} wurde wieder eingeschaltet.")
            return
        if zustand in ENTASCHT_GERADE:
            if not self._daten.get("entascht"):
                self._daten["entascht"] = True
                await self._sichern()
            return
        gedrueckt = _zeit(self._daten.get("gedrueckt_um")) or jetzt
        if jetzt - gedrueckt < ANLAUFZEIT or zustand not in KEIN_FEUER:
            return
        if not self._daten.get("entascht") and jetzt - gedrueckt < ENTASCHEN_HOECHSTENS:
            return
        await self._zum_leeren(jetzt)

    async def _zum_leeren(self, jetzt: datetime) -> None:
        """Die Entaschung ist durch: Taste zurückstellen, Dauer lernen, Bescheid geben."""
        if not await self._taste_zuruecksetzen():
            self._daten["taste"] = {"gedrueckt_um": self._daten.get("gedrueckt_um"), "entascht": True}
        abgeschaltet = _zeit(self._daten.get("abgeschaltet_um"))
        if (
            abgeschaltet is not None
            and self._daten.get("entascht")
            and (self.lernen_bis is None or jetzt - abgeschaltet <= self.lernen_bis)
        ):
            self._gelernt = (jetzt - abgeschaltet).total_seconds()
        zaehler = self.coordinator.zahl("aschebox_verbrauch")
        self._daten.update(
            phase="leeren", leeren_seit=_text(jetzt), box_raus=False, zaehler=zaehler
        )
        await self._sichern()
        hinweis = "" if self._daten.get("entascht") else " (Die Entaschung war nicht zu sehen.)"
        self._melden(f"{self._text_leeren()}{hinweis}")

    def _text_leeren(self) -> str:
        sperre = self._kesselsperre
        danach = (
            "bleibt der Kessel aus, bis seine Sperre endet."
            if sperre is not None and sperre.gesperrt
            else "geht der Kessel wieder an."
        )
        return f"Die Aschebox kann jetzt geleert werden. Ist sie wieder eingesetzt, {danach}"

    def _zaehler_zurueck(self, key: str, vorher: float | None) -> bool:
        """Ist dieser Zähler seither deutlich gefallen, also auf 0 gegangen?"""
        jetzt = self.coordinator.zahl(key)
        return bool(vorher) and jetzt is not None and jetzt < vorher / 2

    async def _nach_leeren(self, zustand: str | None, jetzt: datetime) -> None:
        if self._von_hand_eingeschaltet():
            await self._beenden(f"Aschebox-Plan beendet: Der {self.geraet} wurde wieder eingeschaltet.")
            return
        if zustand in BOX_FEHLT:
            if not self._daten.get("box_raus"):
                self._daten["box_raus"] = True
                await self._sichern()
            return
        zurueckgesetzt = self._zaehler_zurueck("aschebox_verbrauch", self._daten.get("zaehler"))
        seit = _zeit(self._daten.get("leeren_seit")) or jetzt
        zu_lange = jetzt - seit >= LEEREN_HOECHSTENS
        if not (self._daten.get("box_raus") or zurueckgesetzt or zu_lange):
            return
        try:
            eingeschaltet = await self._wieder_einschalten()
        except HomeAssistantError as err:
            _LOGGER.warning("ETA: %s nicht eingeschaltet, neuer Versuch: %s", self.geraet, err)
            return
        stunden = int(LEEREN_HOECHSTENS.total_seconds() // 3600)
        if zu_lange and not (self._daten.get("box_raus") or zurueckgesetzt):
            if eingeschaltet:
                await self._beenden(
                    f"Die Aschebox wurde nicht geleert - der {self.geraet} ist nach "
                    f"{stunden} Stunden wieder eingeschaltet."
                )
            else:
                await self._beenden(
                    f"Die Aschebox wurde in {stunden} Stunden nicht geleert, der Plan ist "
                    f"beendet. {self.bleibt_aus}"
                )
        elif eingeschaltet:
            await self._beenden(f"Aschebox geleert, der {self.geraet} ist wieder eingeschaltet.")
        else:
            await self._beenden(f"Aschebox geleert. {self.bleibt_aus}")

    async def _beenden(self, nachricht: str) -> None:
        self._daten = self._aus()
        await self._sichern()
        self._melden(nachricht)

    def _aus(self) -> dict:
        """Der Plan ohne Vorhaben - samt dem Vermerk, dass die Entaschentaste noch zurückzustellen ist.

        Der Vermerk entsteht, wenn der Plan im Schritt "entaschen" endet,
        und bleibt stehen, bis _taste_nachholen ihn erledigt hat.
        """
        if self.phase == "entaschen":
            return {
                "phase": "aus",
                "taste": {
                    "gedrueckt_um": self._daten.get("gedrueckt_um"),
                    "entascht": bool(self._daten.get("entascht")),
                },
            }
        if "taste" in self._daten:
            return {"phase": "aus", "taste": self._daten["taste"]}
        return {"phase": "aus"}

    async def _taste_nachholen(self, zustand: str | None, jetzt: datetime) -> None:
        """Stellt die Entaschentaste zurück, nachdem der Plan im Schritt "entaschen" geendet hat.

        Wie im Plan selbst erst, wenn die Entaschung durch ist: Der Kessel
        hat sie gezeigt und zeigt sie nicht mehr, oder es ist
        entaschen_hoechstens vergangen. Mitten in der Entaschung wird die
        Taste nie zurückgestellt - als Entaschung zählt jeder Zustand, der
        davon spricht, und solange der Kessel keinen Zustand meldet, wird
        gewartet. Danach muss er ANLAUFZEIT lang ohne Entaschung bleiben.
        Nimmt die Anlage das Zurückstellen nicht an, folgt bei der nächsten
        Abfrage ein neuer Versuch, bis TASTE_AUFGEBEN_NACH.
        """
        offen = self._daten["taste"]
        gedrueckt = _zeit(offen.get("gedrueckt_um"))
        if gedrueckt is None:
            gedrueckt = jetzt
            offen["gedrueckt_um"] = _text(jetzt)
        zu_alt = jetzt - gedrueckt >= TASTE_AUFGEBEN_NACH
        if zustand is None or zustand in ENTASCHT_GERADE or "entasch" in zustand:
            vorher = dict(offen)
            if zustand is not None:
                offen["entascht"] = True
            offen.pop("ruhig_seit", None)
            if zu_alt:
                self._daten.pop("taste", None)
            if zu_alt or offen != vorher:
                await self._sichern()
            return
        if jetzt - gedrueckt < ANLAUFZEIT:
            return
        if not offen.get("entascht") and jetzt - gedrueckt < self.entaschen_hoechstens:
            return
        ruhig_seit = _zeit(offen.get("ruhig_seit"))
        if ruhig_seit is None:
            offen["ruhig_seit"] = _text(jetzt)
            await self._sichern()
            return
        if jetzt - ruhig_seit < ANLAUFZEIT:
            return
        if await self._taste_zuruecksetzen() or zu_alt:
            self._daten.pop("taste", None)
            await self._sichern()

    def _wort(self, key: str) -> str | None:
        """Was die Anlage hier meldet, zum Vergleichen klein geschrieben."""
        wert = (self.coordinator.data or {}).get(key)
        if wert is None or not wert.text:
            return None
        return wert.text.strip().casefold()

    def _kessel_zustand(self) -> str | None:
        return self._wort("kessel_zustand")

    def _von_hand_eingeschaltet(self) -> bool:
        """Meldet die Anlage den Kessel an, hat ihn jemand eingeschaltet."""
        definition = self.coordinator.switch_defs.get("kessel_schalter")
        wert = (self.coordinator.data or {}).get("kessel_schalter")
        if definition is None or wert is None or not wert.text:
            return False
        return wert.text.strip() == definition["ein_text"]

    async def _kessel(self, ein: bool) -> None:
        """Schaltet den Kessel und sagt es der Kesselsperre, die dieselbe Taste bedient.

        Das Einschalten erfährt die Sperre schon vor dem Schreiben: Sperrt
        sie, während der Befehl noch unterwegs ist, rechnet sie mit einem
        eingeschalteten Kessel und schaltet ihn danach selbst wieder aus,
        statt ihn für ausgeschaltet zu halten. Das Ausschalten erfährt sie
        erst, wenn die Anlage es angenommen hat - sonst verließe sie sich
        auf ein Ausschalten, das vielleicht scheitert, und schaltete selbst
        nicht aus.
        """
        definition = self.coordinator.switch_defs["kessel_schalter"]
        sperre = self._kesselsperre
        marke = sperre.befohlen(True) if sperre is not None and ein else None
        try:
            await self._senden(definition["uri"], definition["ein_roh" if ein else "aus_roh"])
        except HomeAssistantError:
            if marke is not None:
                sperre.befehl_verworfen(marke)
            raise
        logbuch.kessel_geschaltet(
            self.coordinator.hass, self.coordinator.config_entry.entry_id, ein, "plan"
        )
        if sperre is not None and not ein:
            sperre.befohlen(False)
        await self.coordinator.async_request_refresh()

    async def _wieder_einschalten(self) -> bool:
        """Schaltet den Kessel am Ende des Plans wieder ein - außer er ist gesperrt.

        Hält "Kessel sperren" oder der Fremderzeuger ihn gesperrt, bleibt
        er aus, und das Freigeben schaltet ihn ein, siehe
        switch.Kesselsperre. Gibt zurück, ob eingeschaltet wurde.
        """
        sperre = self._kesselsperre
        if sperre is not None and sperre.gesperrt:
            sperre.einschalten_uebernehmen()
            return False
        await self._kessel(ein=True)
        return True

    async def _taste(self, roh: str) -> None:
        """Schreibt die Entaschentaste. Das Drücken kommt ins Logbuch, das Zurückstellen nicht."""
        await self._schreiben(self.coordinator.entaschen_def["uri"], roh)
        if roh == self.coordinator.entaschen_def["ein_roh"]:
            logbuch.entaschen_gedrueckt(self.coordinator.hass, self.coordinator.config_entry.entry_id)

    async def _taste_zuruecksetzen(self) -> bool:
        """Steht die Entaschentaste noch auf "Ein", zurück auf "Aus".

        Gibt zurück, ob sie danach auf "Aus" steht - also auch dann, wenn
        nichts zu schreiben war.
        """
        definition = self.coordinator.entaschen_def
        wert = (self.coordinator.data or {}).get("kessel_entaschen")
        if wert is None or (wert.text or "").strip() != definition["ein_text"]:
            return True
        try:
            await self._taste(definition["aus_roh"])
        except HomeAssistantError as err:
            _LOGGER.warning("ETA: Entaschentaste nicht zurückgestellt: %s", err)
            return False
        return True

    async def _senden(self, uri: str, roh: str) -> None:
        try:
            await self.coordinator.client.async_set_value(uri, roh)
        except ETAApiError as err:
            raise HomeAssistantError(str(err)) from err

    async def _schreiben(self, uri: str, roh: str) -> None:
        await self._senden(uri, roh)
        await self.coordinator.async_request_refresh()

    async def _sichern(self) -> None:
        await self._speicher.async_save({"gelernt": self._gelernt, "plan": self._daten})
        for rueckruf in list(self._zuhoerer):
            rueckruf()

    def _uhrzeit(self, zeit: datetime | None) -> str:
        return dt_util.as_local(zeit).strftime("%H:%M") if zeit else "?"

    def _melden(self, nachricht: str) -> None:
        """Meldung in Home Assistant und ein Ereignis für Automatisierungen."""
        _LOGGER.info("ETA: %s", nachricht)
        persistent_notification.async_create(
            self.hass, nachricht, title="ETA Heizung: Aschebox", notification_id=self._meldung_id
        )
        daten = {
            "phase": self.phase,
            "nachricht": nachricht,
            "ziel": _text(self.ziel),
            "config_entry_id": self.coordinator.config_entry.entry_id,
        }
        for ereignis in (EREIGNIS, ALTES_EREIGNIS):
            self.hass.bus.async_fire(ereignis, daten)


class TwinPlan(AscheboxPlan):
    """Der Plan am SH TWIN.

    Die Aschebox gehört dort zum Pelletteil, zum Leeren müssen aber beide
    Brenner aus sein. Ausgeschaltet wird nur der Pelletteil. Der
    Stückholzkessel lässt sich nicht ausschalten, er brennt, bis sein Holz
    verbraucht ist. Der Plan wartet darauf und bedient ihn nie.

    Als aus gelten beide erst, wenn der Kessel "Bereit" oder "Ausgeschaltet"
    meldet, bei "Pellet Betrieb" der Pelletteil, siehe _stueckholzteil, der Einschub auf 0 % steht und das Abgasgebläse steht,
    TWIN_RUHE lang am Stück. Das Gebläse teilen sich beide Brenner, es
    läuft also auch für das Holz. Führt die Anlage für den Pelletteil einen
    eigenen Zustand, muss auch er passen, siehe _lage. Die Zustände allein
    genügen nach TWIN_BEREIT, außer bei "Pellet Betrieb".

    Die Entaschung zeigt sich an einem der Zustände, am Antrieb oder am
    Verbrauch seit der letzten Entaschung, der dabei auf 0 geht. Nicht jede
    Anlage liefert alles davon, deshalb genügt eines. Dass die Aschebox
    herausgenommen ist, sagt der Schalter an ihr.

    War der Pelletteil schon vor dem Plan aus, bleibt er es auch danach.
    """

    geraet = "Pelletbrenner"
    taste_ein_aus = TWIN_TASTE
    hinweis_geplant = (
        " Zum Leeren muss auch der Stückholzkessel ausgebrannt sein. "
        "Bitte rechtzeitig kein Holz mehr nachlegen."
    )
    anfangsdauer = timedelta(hours=1)
    entaschen_hoechstens = TWIN_ENTASCHEN_HOECHSTENS
    lernen_bis = TWIN_LERNEN_BIS

    @property
    def bleibt_aus(self) -> str:
        sperre = self._kesselsperre
        if sperre is not None and sperre.gesperrt:
            return "Der Pelletbrenner bleibt aus, bis die Kesselsperre endet."
        return "Der Pelletbrenner bleibt aus, so wie vor dem Plan."

    @property
    def haelt_kessel_aus(self) -> bool:
        """Nie: Dieser Plan bedient die Taste des Kessels nicht, sondern die des Pelletteils."""
        return False

    def haelt_aus(self, taste: str) -> bool:
        return taste == TWIN_TASTE and self.phase in LAEUFT

    async def einschalten_uebernehmen(self) -> None:
        """Vor dem Plan war der Pelletteil nur wegen der Sperre aus. Sie ist vorbei, also geht er am Ende an."""
        if self._daten.get("war_aus"):
            self._daten["war_aus"] = False
            await self._sichern()

    async def laden(self) -> None:
        """Holt den Plan aus dem Speicher.

        Bis 0.34.1 schaltete der Plan auch am SH TWIN den Stückholzkessel
        aus. Lief so einer gerade, endet er hier mit einer Meldung.
        """
        await super().laden()
        self._neu_beobachten()
        if self.phase in LAEUFT and not self._daten.get("twin"):
            self._daten = {"phase": "aus"}
            await self._sichern()
            self._melden(
                "Der Aschebox-Plan einer früheren Version ist beendet. Er hatte den Kessel "
                "ausgeschaltet. Bitte den Kessel selbst wieder einschalten."
            )

    def _kennzeichen(self) -> dict:
        return {"twin": True}

    def _aus(self) -> dict:
        """Wie sonst. Ist die Entaschentaste noch zurückzustellen, bleibt auch der Ruhewert des Antriebs gemerkt."""
        daten = super()._aus()
        if "taste" in daten:
            daten["antrieb_ruhe"] = self._daten.get("antrieb_ruhe")
        return daten

    async def _taste_nachholen(self, zustand: str | None, jetzt: datetime) -> None:
        """Wie sonst. Dass der Pelletteil noch entascht, zeigt aber womöglich nur sein Antrieb."""
        if zustand is not None and self._entascht_gerade(zustand):
            zustand = "entaschen"
        zustand = self._stueckholzteil(zustand)
        await super()._taste_nachholen(zustand, jetzt)

    def _text_ausgeschaltet(self) -> str:
        anfang = "Der Pelletbrenner war schon aus." if self._daten.get("war_aus") else "Pelletbrenner ausgeschaltet."
        return f"{anfang} Sobald beide Brenner aus sind, wird entascht. Bitte kein Holz nachlegen."

    def _text_leeren(self) -> str:
        sperre = self._kesselsperre
        if sperre is not None and sperre.gesperrt:
            danach = "bleibt der Pelletbrenner aus, bis die Kesselsperre endet."
        elif self._daten.get("war_aus"):
            danach = "bleibt der Pelletbrenner aus, so wie vor dem Plan."
        else:
            danach = "geht der Pelletbrenner wieder an."
        return (
            "Die Aschebox kann jetzt geleert werden. Bitte vorher am Display prüfen, dass "
            f"beide Brenner aus sind. Ist sie wieder eingesetzt, {danach}"
        )

    def _anzeige(self, key: str) -> float | str | None:
        """Was die Anlage hier gerade meldet, ob Zahl oder Text."""
        wert = (self.coordinator.data or {}).get(key)
        return None if wert is None else wert.display

    def _anders(self, key: str, gemerkt: str) -> bool:
        """Meldet die Anlage hier etwas anderes als das, was sich der Plan gemerkt hat?"""
        vorher, jetzt = self._daten.get(gemerkt), self._anzeige(key)
        return vorher is not None and jetzt is not None and jetzt != vorher

    def _stueckholzteil(self, zustand: str | None) -> str | None:
        """Der Zustand des Kessels, nur auf den Stückholzteil bezogen.

        Bei PELLET_BETRIEB brennt dort kein Holz. Ob der Pelletteil
        brennt, sagt dann sein eigener Zustand. Führt die Anlage keinen,
        gilt er als aus, wenn seine Taste auf Aus steht und weder Einschub
        noch Gebläse laufen. Sonst bleibt es bei PELLET_BETRIEB, und das
        zählt als Feuer.
        """
        if zustand != PELLET_BETRIEB:
            return zustand
        eigener = self._wort("twin_zustand") is not None and (
            self.coordinator.sensor_status("twin_zustand") == "ok"
        )
        return "bereit" if eigener or self._pelletteil_steht() else zustand

    def _pelletteil_steht(self) -> bool:
        """Ist der Pelletteil ausgeschaltet, ohne dass noch etwas an ihm läuft?"""
        taste = (self.coordinator.data or {}).get(TWIN_TASTE)
        return (
            taste is not None
            and (taste.text or "").strip() == self.coordinator.pelletteil_def["aus_text"]
            and all(self.coordinator.zahl(key) == 0 for key in ("twin_einschub", "twin_geblaese"))
        )

    def _lage(self, zustand: str | None) -> str:
        """Was beide Brenner zusammen melden: "aus", "brennt", "entascht", "störung" oder "ungewiss".

        zustand ist der des Kessels. Führt die Anlage für den Pelletteil
        einen eigenen, zählt er genauso: Aus sind beide nur, wenn keiner
        etwas anderes sagt. Kam der eigene zuletzt nicht mehr an, gilt
        sein alter Wert nicht als aus.
        """
        zustand = self._stueckholzteil(zustand)
        pelletteil = self._wort("twin_zustand")
        veraltet = pelletteil is not None and self.coordinator.sensor_status("twin_zustand") != "ok"
        worte = [wort for wort in (zustand, pelletteil) if wort]
        if any(wort.startswith("störung") for wort in worte):
            return "störung"
        if any("entasch" in wort for wort in worte):
            return "entascht"
        if any(self._brennt(wort) for wort in worte):
            return "brennt"
        if zustand in KEIN_FEUER and not veraltet and (pelletteil is None or pelletteil in PELLETTEIL_AUS):
            return "aus"
        return "ungewiss"

    def _entascht_gerade(self, zustand: str | None) -> bool:
        """Läuft die Entaschung? Das zeigt ein Zustand oder der Antrieb, solange er sich bewegt.

        Meldet der Antrieb ein unbekanntes Wort, bewegt er sich, wenn es
        ein anderes ist als vor dem Drücken der Taste.
        """
        if self._lage(zustand) == "entascht":
            return True
        return self._wort("twin_entaschung") not in ANTRIEB_RUHT and self._anders(
            "twin_entaschung", "antrieb_ruhe"
        )

    def _box_herausgenommen(self) -> bool:
        """Ist die Aschebox laut Heizung draußen?

        Meldet der Schalter an ihr ein unbekanntes Wort, ist sie es, wenn
        es ein anderes ist als beim Abschalten.
        """
        if self._wort("twin_zustand") in BOX_FEHLT:
            return True
        draussen = BOX_HERAUSGENOMMEN.get(self._wort("twin_aschebox"))
        return self._anders("twin_aschebox", "box_drin") if draussen is None else draussen

    def _kessel_zustand(self) -> str | None:
        """Der Zustand des Kessels, aber nur, solange die Anlage ihn auch meldet."""
        if (
            not self.coordinator.last_update_success
            or self.coordinator.sensor_status("kessel_zustand") == "nicht_erreichbar"
        ):
            return None
        return super()._kessel_zustand()

    def _neu_beobachten(self) -> None:
        """Vergisst, seit wann Ruhe herrscht: nach einem Neustart und nach dem Drücken der Taste."""
        for merker in ("bereit_seit", "ruhig_seit", "ungewiss_seit"):
            self._daten.pop(merker, None)

    async def _seit(self, merker: str, gilt: bool, jetzt: datetime) -> timedelta:
        """Wie lange etwas schon ohne Unterbrechung gilt. Merkt sich den Beginn."""
        beginn = _zeit(self._daten.get(merker))
        if gilt and beginn is not None:
            return jetzt - beginn
        if gilt:
            self._daten[merker] = _text(jetzt)
        if gilt or self._daten.pop(merker, None):
            await self._sichern()
        return timedelta(0)

    async def _lange_genug_aus(self, zustand: str | None, jetzt: datetime, laeuft: bool = False) -> bool:
        """Sind beide Brenner lange genug aus? laeuft: Der Pelletteil arbeitet noch, etwa beim Entaschen.

        Bei PELLET_BETRIEB genügen die Zustände allein nie: Ob am
        Stückholzteil noch etwas glüht, zeigt dann nur das Gebläse.
        """
        bereit = self._lage(zustand) == "aus"
        laeuft = laeuft or any(
            (self.coordinator.zahl(key) or 0) > 0 for key in ("twin_einschub", "twin_geblaese")
        )
        nur_zustand = await self._seit("bereit_seit", bereit and zustand != PELLET_BETRIEB, jetzt)
        alles = await self._seit("ruhig_seit", bereit and not laeuft, jetzt)
        return alles >= TWIN_RUHE or nur_zustand >= TWIN_BEREIT

    def _von_hand_eingeschaltet(self) -> bool:
        wert = (self.coordinator.data or {}).get("twin_schalter")
        return wert is not None and (wert.text or "").strip() == self.coordinator.pelletteil_def["ein_text"]

    async def _kessel(self, ein: bool) -> None:
        """Schaltet den Pelletteil. Ist er schon aus, wird nichts geschrieben, und der Plan merkt es sich."""
        definition = self.coordinator.pelletteil_def
        if not ein:
            try:
                wert = await self.coordinator.client.async_get_value(definition["uri"])
            except ETAApiError as err:
                raise HomeAssistantError(str(err)) from err
            self._daten.update(war_aus=False, box_drin=self._anzeige("twin_aschebox"))
            if (wert.text or "").strip() == definition["aus_text"]:
                self._daten["war_aus"] = True
                return
        sperre = self._kesselsperre
        marke = sperre.befohlen(True) if sperre is not None and ein else None
        try:
            await self._senden(definition["uri"], definition["ein_roh" if ein else "aus_roh"])
        except HomeAssistantError:
            if marke is not None:
                sperre.befehl_verworfen(marke)
            raise
        logbuch.pelletbrenner_geschaltet(
            self.coordinator.hass, self.coordinator.config_entry.entry_id, ein
        )
        if sperre is not None and not ein:
            sperre.befohlen(False)
        await self.coordinator.async_request_refresh()

    async def _wieder_einschalten(self) -> bool:
        """Schaltet den Pelletteil am Ende wieder ein, außer er war schon vor dem Plan aus oder ist gesperrt."""
        if self._daten.get("war_aus"):
            return False
        sperre = self._kesselsperre
        if sperre is not None and sperre.gesperrt:
            sperre.einschalten_uebernehmen()
            return False
        await self._kessel(ein=True)
        return True

    @staticmethod
    def _brennt(zustand: str | None) -> bool:
        return zustand is not None and zustand not in BOX_FEHLT and any(wort in zustand for wort in BRENNT)

    async def _vorzeitig_zu_ende(self, zustand: str | None, jetzt: datetime) -> bool:
        """Endet der Plan hier? Von Hand eingeschaltet, bei einer Störung und wenn es zu lange dauert."""
        if self._von_hand_eingeschaltet():
            await self._beenden(f"Aschebox-Plan beendet: Der {self.geraet} wurde wieder eingeschaltet.")
            return True
        seit = _zeit(self._daten.get("abgeschaltet_um")) or jetzt
        lage = self._lage(zustand)
        if lage == "störung":
            grund = "Der Kessel meldet eine Störung."
        elif await self._seit("ungewiss_seit", lage == "ungewiss", jetzt) >= TWIN_UNGEWISS_HOECHSTENS:
            grund = "Am Zustand des Kessels ist nicht zu erkennen, ob beide Brenner aus sind."
        elif jetzt - seit >= TWIN_WARTEN_HOECHSTENS:
            stunden = int(TWIN_WARTEN_HOECHSTENS.total_seconds() // 3600)
            grund = f"Nach {stunden} Stunden waren noch nicht beide Brenner aus."
        else:
            return False
        try:
            eingeschaltet = await self._wieder_einschalten()
        except HomeAssistantError as err:
            _LOGGER.warning("ETA: %s nicht eingeschaltet, neuer Versuch: %s", self.geraet, err)
            return True
        danach = "Der Pelletbrenner ist wieder eingeschaltet." if eingeschaltet else self.bleibt_aus
        await self._beenden(f"Aschebox-Plan beendet: {grund} {danach}")
        return True

    async def _nach_glutabbrand(self, zustand: str | None, jetzt: datetime) -> None:
        """Wartet, bis beide Brenner aus sind, und drückt dann die Entaschentaste des Pelletteils.

        Was Antrieb und Zähler in Ruhe melden, merkt er sich vor dem
        Drücken: Danach läuft die Entaschung womöglich schon.
        """
        abgeschaltet = _zeit(self._daten.get("abgeschaltet_um")) or jetzt
        if jetzt - abgeschaltet < ANLAUFZEIT or await self._vorzeitig_zu_ende(zustand, jetzt):
            return
        if not await self._lange_genug_aus(zustand, jetzt):
            if self.ziel is not None and jetzt >= self.ziel and not self._daten.get("vertroestet"):
                self._daten["vertroestet"] = True
                await self._sichern()
                self._melden(
                    "Die Aschebox lässt sich noch nicht leeren, es sind noch nicht beide Brenner aus. "
                    "Der Plan wartet. Bitte kein Holz nachlegen."
                )
            return
        in_ruhe = {
            "zaehler_entaschung": self.coordinator.zahl("entaschung_verbrauch"),
            "antrieb_ruhe": self._anzeige("twin_entaschung"),
        }
        try:
            await self._taste(self.coordinator.entaschen_def["ein_roh"])
        except HomeAssistantError as err:
            _LOGGER.warning("ETA: Entaschentaste nicht gedrückt, neuer Versuch: %s", err)
            return
        self._daten.pop("taste", None)
        self._neu_beobachten()
        self._daten.update(
            phase="entaschen", gedrueckt_um=_text(jetzt), entascht=False, **in_ruhe
        )
        await self._sichern()
        self._melden("Beide Brenner sind aus, jetzt wird entascht.")

    async def _nach_entaschen(self, zustand: str | None, jetzt: datetime) -> None:
        """Wartet, bis die Entaschung zu sehen war und danach wieder Ruhe ist."""
        if await self._vorzeitig_zu_ende(zustand, jetzt):
            return
        gedrueckt = _zeit(self._daten.get("gedrueckt_um")) or jetzt
        laeuft = self._entascht_gerade(zustand)
        fertig = self._zaehler_zurueck("entaschung_verbrauch", self._daten.get("zaehler_entaschung"))
        if (laeuft or fertig) and not self._daten.get("entascht"):
            self._daten["entascht"] = True
            self._daten.pop("ruhig_seit", None)
            await self._sichern()
        if jetzt - gedrueckt < ANLAUFZEIT:
            return
        if not await self._lange_genug_aus(zustand, jetzt, laeuft):
            return
        if not self._daten.get("entascht") and jetzt - gedrueckt < self.entaschen_hoechstens:
            return
        await self._zum_leeren(jetzt)

    async def _nach_leeren(self, zustand: str | None, jetzt: datetime) -> None:
        """Wie sonst, dazu mit dem Schalter an der Aschebox und mit Blick auf den Stückholzkessel.

        Heizt ihn jemand an, bevor die Aschebox geleert ist, gilt die
        Meldung nicht mehr: Der Plan wartet dann erneut, bis er aus ist.
        """
        if self._box_herausgenommen() and not self._von_hand_eingeschaltet():
            if not self._daten.get("box_raus"):
                self._daten.update(box_raus=True, box_raus_seit=_text(jetzt))
                await self._sichern()
            if jetzt - (_zeit(self._daten.get("box_raus_seit")) or jetzt) >= LEEREN_HOECHSTENS:
                await self._ohne_box_beenden()
            return
        geleert = self._daten.get("box_raus") or self._zaehler_zurueck(
            "aschebox_verbrauch", self._daten.get("zaehler")
        )
        if self._brennt(self._stueckholzteil(zustand)) and not geleert and not self._von_hand_eingeschaltet():
            self._neu_beobachten()
            self._daten.update(phase="glutabbrand", vertroestet=True)
            await self._sichern()
            self._melden(
                "Der Stückholzkessel brennt wieder. Bitte die Aschebox noch nicht leeren. "
                "Sobald beide Brenner aus sind, wird noch einmal entascht."
            )
            return
        await super()._nach_leeren(zustand, jetzt)

    async def _ohne_box_beenden(self) -> None:
        """Die Aschebox gilt seit LEEREN_HOECHSTENS als herausgenommen. Der Plan stellt her, was vorher war.

        Ob sie eingesetzt ist, überwacht die Heizung selbst.
        """
        try:
            eingeschaltet = await self._wieder_einschalten()
        except HomeAssistantError as err:
            _LOGGER.warning("ETA: %s nicht eingeschaltet, neuer Versuch: %s", self.geraet, err)
            return
        stunden = int(LEEREN_HOECHSTENS.total_seconds() // 3600)
        danach = "Der Pelletbrenner ist wieder eingeschaltet." if eingeschaltet else self.bleibt_aus
        await self._beenden(
            f"Die Aschebox ist laut Heizung seit {stunden} Stunden nicht eingesetzt. "
            f"Der Plan ist beendet. {danach} Bitte die Aschebox prüfen."
        )
