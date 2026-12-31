"""Schalter für Kessel und externe Anforderungen, dazu Kesselsperre und Animationen.

Ein Schalter der Anlage entsteht nur, wenn die Anlage die Variable als
beschreibbar meldet und genau zwei Zustände kennt. Die Rohwerte für Ein
und Aus stammen aus /user/varinfo.

"Kessel sperren" bedient die Ein/Aus-Taste des Kessels und merkt sich,
was er selbst getan hat, siehe Kesselsperre.

Der Schalter "Animationen" gehört allein zu Home Assistant: Er schreibt
nichts in die Anlage.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import logbuch
from .api import ETAApiError
from .const import (
    DOMAIN,
    FREMDERZEUGER_SCHALTER,
    KESSEL_GESPERRT_AUSGESCHALTET,
    KESSEL_GESPERRT_WAR_AUS,
    KESSEL_GESPERRT_WARTET,
    KESSEL_SPERRE,
    KESSEL_TASTE,
    SPERRE_GEMERKT,
    TWIN_TASTE,
)
from .coordinator import ETAConfigEntry, ETADataUpdateCoordinator
from .entitaets_ids import ids_vorschlagen
from .geraete import geraete_zuordnen

_LOGGER = logging.getLogger(__name__)

VERWERFEN_NACH = 3
"""So oft darf die Anlage dem erwarteten Zustand widersprechen.

Ein Schaltbefehl steht nicht sofort in den Antworten der Anlage - je nach
Gerät dauert es mehrere Sekunden. Solange gilt der erwartete Zustand,
sonst springt der Schalter im Dashboard auf den alten zurück, obwohl der
Befehl angekommen ist. Widerspricht die Anlage dauerhaft, hat sie recht:
dann wurde der Befehl nicht ausgeführt.
"""


VERWERFEN_FRUEHESTENS = 20
"""So viele Sekunden gilt der erwartete Zustand mindestens.

Bei einem Abfrageintervall von wenigen Sekunden wären VERWERFEN_NACH
Abfragen vorbei, bevor die Anlage den Schaltbefehl in ihre Antworten
übernommen hat. 20 Sekunden sind die Frist, die drei Abfragen beim
früheren kürzesten Intervall von 10 Sekunden ließen.
"""


SPERRE_VERWERFEN_FRUEHESTENS = 120
"""So viele Sekunden gilt für die Kesselsperre ein Schaltbefehl mindestens.

Länger als bei einem Schalter im Dashboard: Gäbe die Sperre zu früh auf,
hielte sie einen Kessel, den die Anlage erst danach ausschaltet, nicht
mehr für gesperrt - und nichts schaltete ihn wieder ein.
"""


HOLZ_BRENNT = ("heiz", "zünd", "startvorgang", "glut", "ausbrand", "abstellen", "umschaltung auf stückholz")
"""Woran man dem Zustand eines Stückholzkessels ansieht, dass Holz brennt oder glüht.

"Pellet Betrieb" gehört nicht dazu: So meldet sich ein SH TWIN, solange
nur sein Pelletbrenner läuft.
"""


BRENNER_NAMEN = {KESSEL_TASTE: "kessel", TWIN_TASTE: "twin"}
"""So nennt der Schalter "Kessel sperren" in seinem Attribut, was gerade gesperrt ist."""


KESSEL_ZUSTAENDE = ("kessel_zustand", "twin_zustand")
"""Woran man sieht, wie der Kessel reagiert. Den zweiten führt nicht jeder SH TWIN."""


NACHLESEN = (3, 8, 20, 45)
"""So viele Sekunden nach einem Schaltbefehl liest die Integration die Taste nach, siehe Gegenkontrolle."""


HINWEIS_DAUER = 60
"""So viele Sekunden sagt ein Schalter, dass die Anlage den Befehl nicht übernommen hat."""


def vorwegnahme_pruefen(
    coordinator: ETADataUpdateCoordinator,
    widerspruch: int,
    seit: float,
    fruehestens: float | None = None,
) -> tuple[int, bool]:
    """Zählt einen Widerspruch der Anlage und sagt, ob die Vorwegnahme damit endet.

    Gezählt wird nur bei einer vollen Abfrage: Die schnelle Gruppe meldet
    sich öfter, als die Anlage für einen Schaltbefehl braucht. seit ist der
    Zeitpunkt des Schreibens nach time.monotonic(), fruehestens die
    Mindestfrist in Sekunden - ohne Angabe VERWERFEN_FRUEHESTENS.
    """
    if coordinator.volle_abfrage:
        widerspruch += 1
    if fruehestens is None:
        fruehestens = VERWERFEN_FRUEHESTENS
    abgelaufen = time.monotonic() - seit >= fruehestens
    return widerspruch, widerspruch >= VERWERFEN_NACH and abgelaufen


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ETAConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Legt für jede schaltbare Funktion einen Schalter an.

    Ausgenommen sind die Ein/Aus-Tasten der Heizkreise: Dort gibt es
    stattdessen die Betriebsart-Auswahl, in der "Aus" einer von vier
    Einträgen ist.

    "Kessel sperren" entsteht, wenn es eine Kesselsperre gibt, siehe
    kesselsperre_anlegen.
    """
    coordinator = entry.runtime_data
    entities: list[SwitchEntity] = [
        ETASwitch(coordinator, key, definition)
        for key, definition in coordinator.switch_defs.items()
        if not definition.get("nur_fuer_auswahl")
    ]
    if coordinator.kesselsperre is not None:
        entities.append(ETAKesselSperre(coordinator, coordinator.kesselsperre))
    if coordinator.fremderzeuger is not None and coordinator.fremderzeuger.eigener_schalter:
        entities.append(ETAFremderzeugerSchalter(coordinator))
    entities.append(ETAAnimationenSwitch(coordinator))
    ids_vorschlagen(coordinator.feste_ids, "switch", entities)
    geraete_zuordnen(coordinator, entities)
    async_add_entities(entities)


class Gegenkontrolle(CoordinatorEntity[ETADataUpdateCoordinator]):
    """Liest nach einem Schaltbefehl mehrmals nach, was die Anlage wirklich meldet.

    Angezeigt wird sofort der gewünschte Zustand. Nimmt die Anlage ihn
    nicht an oder stellt sie die Taste gleich wieder zurück, stünde ohne
    Nachlesen bis zur übernächsten Abfrage etwas Falsches da. So springt
    die Taste eines Stückholzkessels von selbst wieder auf "Ein", solange
    das Holz brennt.

    Als abgelehnt gilt ein Befehl, wenn die Anlage ihn erst bestätigt und
    dann zurücknimmt, oder wenn sie ihn VERWERFEN_FRUEHESTENS Sekunden
    lang nicht bestätigt. So lange kann sie dafür brauchen. Antwortet sie
    nicht, zählt das nicht. Geschrieben wird beim Nachlesen nie.

    Am Kessel kommt sein Zustand mit: Er sagt, wie der Kessel auf den
    Befehl reagiert, etwa "Glutabbrand da ausgeschaltet". So steht er
    gleich in der Karte, und der Hinweis dort passt dazu.
    """

    _erwartet: Any = None
    _kontrolle: asyncio.Task | None = None
    _bestaetigt = False
    """Ob die Anlage den letzten Befehl wenigstens kurz bestätigt hat."""

    def _gemeldet(self) -> Any:
        raise NotImplementedError

    def _nachzulesen(self) -> dict[str, str]:
        """Die Werte, aus denen sich _gemeldet ergibt: Schlüssel und Adresse."""
        raise NotImplementedError

    def _dazu_lesen(self) -> tuple[str, ...]:
        """Was außer der Taste mitgelesen wird."""
        return ()

    async def _abgelehnt(self, gemeldet: Any) -> None:
        """Die Anlage meldet etwas anderes als befohlen."""

    @callback
    def _kontrolle_beenden(self) -> None:
        if self._kontrolle is not None:
            self._kontrolle.cancel()
            self._kontrolle = None

    @callback
    def _kontrolle_starten(self) -> None:
        self._kontrolle_beenden()
        self._kontrolle = self.coordinator.config_entry.async_create_background_task(
            self.coordinator.hass, self._nachlesen(self._erwartet), f"eta_nachlesen_{self.unique_id}"
        )

    async def _nachlesen(self, ziel: Any) -> None:
        self._bestaetigt = False
        vergangen = 0
        for sekunde in NACHLESEN:
            await asyncio.sleep(sekunde - vergangen)
            vergangen = sekunde
            if not await self.coordinator.async_nachlesen(self._nachzulesen(), self._dazu_lesen()):
                continue
            gemeldet = self._gemeldet()
            if gemeldet is None:
                continue
            if gemeldet == ziel:
                self._bestaetigt = True
                self._erwartet = None
            elif self._bestaetigt or sekunde >= VERWERFEN_FRUEHESTENS:
                self._erwartet = None
                self.async_write_ha_state()
                await self._abgelehnt(gemeldet)
                return

    async def async_will_remove_from_hass(self) -> None:
        self._kontrolle_beenden()
        await super().async_will_remove_from_hass()


class ETASwitch(Gegenkontrolle, SwitchEntity):
    """Schaltet eine Funktion der Anlage ein oder aus.

    Das Attribut nicht_uebernommen steht HINWEIS_DAUER Sekunden auf wahr,
    wenn die Anlage einen Schaltbefehl nicht angenommen hat, siehe
    Gegenkontrolle. Die Karte sagt es dann dazu.
    """

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ETADataUpdateCoordinator,
        key: str,
        definition: dict,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self._uri = definition["uri"]
        self._ein_roh = definition["ein_roh"]
        self._aus_roh = definition["aus_roh"]
        self._ein_text = definition["ein_text"]
        self._attr_translation_key = definition["translation_key"]
        self._attr_icon = definition["icon"]
        self._attr_unique_id = (
            f"eta_switch_{coordinator.config_entry.entry_id}_{key}"
        )
        self._attr_device_info = coordinator.device_info
        self._erwartet: bool | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0
        self._nicht_uebernommen = False

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"nicht_uebernommen": self._nicht_uebernommen}

    def _nachzulesen(self) -> dict[str, str]:
        return {self._key: self._uri}

    def _dazu_lesen(self) -> tuple[str, ...]:
        return KESSEL_ZUSTAENDE if self._key in SPERRE_GEMERKT else ()

    async def _abgelehnt(self, gemeldet: bool) -> None:
        self._nicht_uebernommen = True
        self.async_write_ha_state()
        logbuch.nicht_uebernommen(self, logbuch.ein_aus(self.hass, gemeldet))
        await asyncio.sleep(HINWEIS_DAUER)
        self._nicht_uebernommen = False
        self.async_write_ha_state()

    def _gemeldet(self) -> bool | None:
        """Der Zustand, den die Anlage zuletzt gemeldet hat."""
        reading = self.coordinator.data.get(self._key)
        if reading is None:
            return None
        return reading.text == self._ein_text

    @property
    def is_on(self) -> bool | None:
        """Der Zustand, den die Anlage meldet.

        Nach dem Schalten steht hier der erwartete Zustand, bis die Anlage
        ihn bestätigt - sonst springt der Schalter zurück, solange sie noch
        den alten meldet.
        """
        if self._erwartet is not None:
            return self._erwartet
        return self._gemeldet()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Gibt die Vorwegnahme auf, sobald die Anlage bestätigt hat.

        Bestätigt sie nicht, bekommt sie VERWERFEN_NACH Abfragen Zeit,
        siehe vorwegnahme_pruefen. Danach zählt wieder, was sie meldet.
        """
        if self._erwartet is not None:
            if self._gemeldet() == self._erwartet:
                self._erwartet = None
            else:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self.coordinator, self._widerspruch, self._erwartet_seit
                )
                if vorbei:
                    self._erwartet = None
        super()._handle_coordinator_update()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._setzen(self._ein_roh, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._setzen(self._aus_roh, False)

    async def _setzen(self, roh_wert: str, erwartet: bool) -> None:
        """Schreibt den Rohwert, trägt es ins Logbuch ein und liest danach neu ein."""
        davor = self.is_on
        kontext = self._context
        self._kontrolle_beenden()
        self._nicht_uebernommen = False
        try:
            await self.coordinator.client.async_set_value(self._uri, roh_wert)
        except ETAApiError as err:
            raise HomeAssistantError(
                f"Die Anlage hat den Schaltbefehl nicht angenommen: {err}"
            ) from err
        self._erwartet = erwartet
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        sperre = self.coordinator.kesselsperre
        if sperre is not None and (teil := sperre.teil(self._key)) is not None:
            teil.befohlen(erwartet)
        self._kontrolle_starten()
        self.async_write_ha_state()
        await logbuch.aenderung(
            self,
            logbuch.ein_aus(self.hass, davor),
            logbuch.ein_aus(self.hass, erwartet),
            kontext=kontext,
        )
        await self.coordinator.async_request_refresh()


def kesselsperre_anlegen(coordinator: ETADataUpdateCoordinator) -> Kesselsperre | BeideSperren | None:
    """Die Kesselsperre dieser Einrichtung - None, wenn es keine geben soll oder kann.

    Es gibt sie, wenn der Schalter "Kessel sperren" angekreuzt ist oder ein
    Fremderzeuger den Kessel sperren soll (coordinator.kessel_sperre), und
    nur, wenn sich die Ein/Aus-Taste schalten lässt. Am SH TWIN hat jeder
    Brenner seine eigene. Welche gesperrt werden, wählt der Nutzer, siehe
    const.CONF_KESSEL_SPERRE_BRENNER.
    """
    if not coordinator.kessel_sperre:
        return None
    teile = [
        Kesselsperre(coordinator, coordinator.switch_defs[taste], taste)
        for taste in coordinator.gesperrte_tasten
        if taste in coordinator.switch_defs
    ]
    if len(teile) > 1:
        return BeideSperren(teile)
    return teile[0] if teile else None


class Kesselsperre:
    """Sperrt den Kessel über seine Ein/Aus-Taste, siehe const.CONF_KESSEL_SPERRE.

    Sperren schaltet den Kessel aus. Freigeben schaltet ihn wieder ein -
    aber nur, wenn die Sperre ihn ausgeschaltet hat: War der Kessel beim
    Sperren schon aus, bleibt er es beim Freigeben, und ohne Sperre
    schreibt Freigeben gar nichts. So schaltet eine Automatisierung nie
    einen Kessel ein, den jemand von Hand ausgeschaltet hat.

    Was gilt, steht in den Optionen der Einrichtung
    (const.CONF_KESSEL_GESPERRT) und übersteht einen Neustart. Schaltet
    jemand den gesperrten Kessel an der Heizung oder über den Schalter
    "Kessel" wieder ein, ist die Sperre damit aufgehoben; geschrieben wird
    dann nichts.

    Die Sperre gehört zum Koordinator
    (ETADataUpdateCoordinator.kesselsperre) und gleicht sich bei jeder
    Abfrage mit der Anlage ab. Der Schalter "Kessel sperren" zeigt und
    bedient sie; der Fremderzeuger bedient sie von selbst, siehe
    fremderzeuger.py.

    Dieselbe Taste bedienen auch der Schalter "Kessel" und der
    Aschebox-Plan. Beide sagen der Sperre, was sie geschaltet haben
    (befohlen). Solange der Plan den Kessel aus hält, schaltet das
    Freigeben nicht ein - das tut der Plan an seinem Ende. Endet der Plan,
    während der Kessel gesperrt ist, bleibt der Kessel aus, und das
    Freigeben schaltet ihn ein (einschalten_uebernehmen).

    Hat die Sperre den Kessel ausgeschaltet, gilt dieser Befehl nach einem
    Neuladen noch einmal die volle Frist (SPERRE_VERWERFEN_FRUEHESTENS).
    Sonst gälte bei einer trägen Anlage die Sperre gleich als von Hand
    aufgehoben - und der Kessel, der danach ausgeht, bliebe aus.

    Ein Stückholzkessel lässt sich nicht ausschalten, solange Holz brennt:
    Die Anlage stellt seine Taste von selbst wieder auf "Ein". Das hebt die
    Sperre nicht auf. Sie wartet, bis das Holz verbraucht ist, und schaltet
    ihn dann aus, damit er nicht von selbst wieder zündet.
    """

    def __init__(self, coordinator: ETADataUpdateCoordinator, taste: dict, key: str = KESSEL_TASTE) -> None:
        self._coordinator = coordinator
        self._key = key
        self._geraet = "Pelletbrenner" if key == TWIN_TASTE else "Kessel"
        self._uri = taste["uri"]
        self._ein_roh = taste["ein_roh"]
        self._aus_roh = taste["aus_roh"]
        self._ein_text = taste["ein_text"]
        self._erwartet: bool | None = None
        self._erwartet_seit = 0.0
        self._widerspruch = 0
        if self.gemerkt == KESSEL_GESPERRT_AUSGESCHALTET:
            self.befohlen(False)
        self._beobachter: list = []
        self._schloss = asyncio.Lock()
        """Sperren und Freigeben laufen nacheinander - so gilt der letzte Befehl."""

    @property
    def gemerkt(self) -> str | None:
        """Was sich die Sperre für ihre Taste gemerkt hat, siehe const.CONF_KESSEL_GESPERRT."""
        return self._coordinator.sperre_gemerkt(self._key)

    @callback
    def _merken(self, gemerkt: str | None) -> None:
        self._coordinator.sperre_merken(self._key, gemerkt)

    def teil(self, taste: str) -> Kesselsperre | None:
        """Die Sperre für diese Ein/Aus-Taste, wenn es um sie geht."""
        return self if taste == self._key else None

    @property
    def gesperrte(self) -> list[str]:
        """Die Tasten, die gerade gesperrt sind."""
        return [self._key] if self.gesperrt else []

    @property
    def unvollstaendig(self) -> bool:
        """Nur bei zwei Brennern möglich, siehe BeideSperren."""
        return False

    def _holz_brennt(self) -> bool:
        """Brennt in einem Stückholzkessel gerade Holz? Am SH TWIN zählt das Feuer des Pelletbrenners nicht."""
        if self._key != KESSEL_TASTE or self._coordinator.kesselart != "stueckholz":
            return False
        wert = (self._coordinator.data or {}).get("kessel_zustand")
        zustand = ((wert.text if wert is not None else "") or "").strip().casefold()
        return any(wort in zustand for wort in HOLZ_BRENNT)

    @callback
    def befohlen(self, ein: bool) -> float:
        """Ein anderer hat die Ein/Aus-Taste geschaltet: der Schalter "Kessel" oder der Aschebox-Plan.

        Bis die Anlage es meldet, gilt für die Sperre dieser Befehl. Sonst
        hielte sie einen eben ausgeschalteten Kessel noch für
        eingeschaltet und schaltete ihn beim Freigeben ein. Gibt die Marke
        zurück, mit der sich genau dieser Befehl wieder verwerfen lässt,
        siehe befehl_verworfen.
        """
        self._erwartet = ein
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0
        return self._erwartet_seit

    @callback
    def befehl_verworfen(self, marke: float) -> None:
        """Die Anlage hat einen angekündigten Schaltbefehl nicht angenommen - es zählt wieder, was sie meldet.

        Nur wenn seither niemand anderes geschaltet hat: Hat die Sperre
        inzwischen selbst gesperrt oder freigegeben, gilt ihr Befehl weiter.
        """
        if self._erwartet_seit == marke:
            self._erwartet = None

    @callback
    def einschalten_uebernehmen(self) -> None:
        """Der Aschebox-Plan ist zu Ende und lässt den gesperrten Kessel aus.

        Ohne Sperre hätte er ihn eingeschaltet. Das tut jetzt das
        Freigeben, auch wenn der Kessel beim Sperren schon aus war.
        """
        if self.gemerkt == KESSEL_GESPERRT_WAR_AUS:
            self._merken(KESSEL_GESPERRT_AUSGESCHALTET)
            self._melden()

    @callback
    def beobachten(self, rueckruf):
        """Ruft rueckruf, sobald sich die Sperre ändert. Gibt die Abmeldung zurück."""
        self._beobachter.append(rueckruf)

        def abmelden() -> None:
            if rueckruf in self._beobachter:
                self._beobachter.remove(rueckruf)

        return abmelden

    def _melden(self) -> None:
        for rueckruf in list(self._beobachter):
            rueckruf()

    def _gemeldet(self) -> bool | None:
        """Ob die Anlage den Kessel zuletzt als eingeschaltet gemeldet hat."""
        reading = (self._coordinator.data or {}).get(self._key)
        if reading is None:
            return None
        return reading.text == self._ein_text

    def kessel_ein(self) -> bool | None:
        """Ob der Kessel eingeschaltet ist.

        Kurz nach dem eigenen Schalten gilt der Befehl, bis die Anlage ihn
        in ihre Antworten übernommen hat - wie bei ETASwitch.
        """
        if self._erwartet is not None:
            return self._erwartet
        return self._gemeldet()

    @property
    def gesperrt(self) -> bool:
        """Ob Home Assistant den Kessel gesperrt hält."""
        return self.gemerkt is not None

    @property
    def schaltet_wieder_ein(self) -> bool:
        """Ob das Freigeben den Kessel wieder einschaltet."""
        return self.gemerkt == KESSEL_GESPERRT_AUSGESCHALTET

    @property
    def wartet_auf_abbrand(self) -> bool:
        """Ob noch Holz brennt und der Kessel erst danach ausgeschaltet wird."""
        return self.gemerkt == KESSEL_GESPERRT_WARTET

    @callback
    def abgleichen(self) -> None:
        """Hebt die Sperre auf, wenn der Kessel trotz Sperre eingeschaltet ist.

        Dann hat ihn jemand eingeschaltet - oder die Anlage hat das
        Ausschalten nicht ausgeführt. Wie lange ihr dafür Zeit bleibt,
        bestimmt vorwegnahme_pruefen. Läuft nach jeder Abfrage der Anlage.

        Brennt in einem Stückholzkessel Holz, wartet die Sperre stattdessen.
        """
        if (
            self.gemerkt
            and self._gemeldet()
            and self._holz_brennt()
            and (self._erwartet is None or time.monotonic() - self._erwartet_seit >= VERWERFEN_FRUEHESTENS)
        ):
            self._erwartet = None
            if not self.wartet_auf_abbrand:
                self._merken(KESSEL_GESPERRT_WARTET)
                self._melden()
            return
        if self.wartet_auf_abbrand:
            if self._gemeldet():
                self._coordinator.hass.async_create_task(self._nachholen())
            elif self._gemeldet() is False:
                self._merken(KESSEL_GESPERRT_AUSGESCHALTET)
                self._melden()
            return
        if self._erwartet is not None:
            if self._gemeldet() == self._erwartet:
                self._erwartet = None
            else:
                self._widerspruch, vorbei = vorwegnahme_pruefen(
                    self._coordinator,
                    self._widerspruch,
                    self._erwartet_seit,
                    SPERRE_VERWERFEN_FRUEHESTENS,
                )
                if vorbei:
                    self._erwartet = None
        if self.gemerkt and self.kessel_ein():
            self._merken(None)
            self._melden()

    async def _nachholen(self) -> None:
        """Das Holz ist verbraucht: Jetzt lässt sich der Stückholzkessel ausschalten.

        Nimmt die Anlage es nicht an, folgt nach der nächsten Abfrage ein
        neuer Versuch.
        """
        async with self._schloss:
            if not self.wartet_auf_abbrand or not self._gemeldet() or self._holz_brennt():
                return
            try:
                await self._schalten(self._aus_roh, False)
            except HomeAssistantError as err:
                _LOGGER.debug("ETA: Stückholzkessel nach dem Abbrand nicht ausgeschaltet: %s", err)
                return
            self._merken(KESSEL_GESPERRT_AUSGESCHALTET)
            self._melden()

    async def async_sperren(self) -> None:
        """Sperrt den Kessel und merkt sich, ob er dafür ausgeschaltet wurde."""
        async with self._schloss:
            if self.gemerkt:
                return
            ein = self.kessel_ein()
            if ein is None:
                raise HomeAssistantError(
                    f"Die Anlage meldet gerade nicht, ob der {self._geraet} ein- oder ausgeschaltet ist. "
                    "Er wurde nicht gesperrt."
                )
            if ein:
                await self._schalten(self._aus_roh, False)
                self._merken(KESSEL_GESPERRT_AUSGESCHALTET)
            else:
                self._merken(KESSEL_GESPERRT_WAR_AUS)
            self._melden()

    async def async_bekraeftigen(self) -> bool:
        """Schaltet einen gesperrten Kessel, den die Anlage als eingeschaltet meldet, noch einmal aus.

        Für den Start von Home Assistant: Gemerkt ist "gesperrt", der Kessel
        läuft aber - weil ihn jemand eingeschaltet hat, während Home
        Assistant aus war, oder weil die Anlage das Ausschalten von vor dem
        Neuladen noch nicht ausgeführt hat. In beiden Fällen ist noch
        einmal Ausschalten richtig, solange gesperrt bleiben soll; das
        Freigeben schaltet danach wieder ein. Gibt zurück, ob geschrieben
        wurde.
        """
        async with self._schloss:
            if not self.gemerkt or self.wartet_auf_abbrand or self._gemeldet() is not True:
                return False
            await self._schalten(self._aus_roh, False)
            self._merken(KESSEL_GESPERRT_AUSGESCHALTET)
            self._melden()
            return True

    async def async_freigeben(self) -> None:
        """Gibt den Kessel frei und schaltet ihn ein, wenn die Sperre ihn ausgeschaltet hat.

        Hält der Aschebox-Plan den Kessel gerade aus, wird nur die Sperre
        aufgehoben: Der Plan schaltet ihn an seinem Ende selbst ein. Meldet
        die Anlage den Kessel schon als eingeschaltet und steht kein
        eigener Schaltbefehl mehr aus, wird nichts geschrieben.
        """
        async with self._schloss:
            gemerkt = self.gemerkt
            if gemerkt is None:
                return
            plan = self._coordinator.aschebox
            if gemerkt == KESSEL_GESPERRT_AUSGESCHALTET:
                if plan is not None and plan.haelt_aus(self._key):
                    await plan.einschalten_uebernehmen()
                elif self.kessel_ein() is not True:
                    await self._schalten(self._ein_roh, True)
            self._merken(None)
            self._melden()

    async def _schalten(self, roh_wert: str, erwartet: bool) -> None:
        """Schreibt die Ein/Aus-Taste des Kessels und trägt es ins Logbuch ein."""
        try:
            await self._coordinator.client.async_set_value(self._uri, roh_wert)
        except ETAApiError as err:
            raise HomeAssistantError(
                f"Die Anlage hat den Schaltbefehl nicht angenommen: {err}"
            ) from err
        _ins_logbuch(self._coordinator, self._key, erwartet)
        self._erwartet = erwartet
        self._erwartet_seit = time.monotonic()
        self._widerspruch = 0


class BeideSperren:
    """Die Kesselsperre eines SH TWIN, an dem beide Brenner gesperrt werden.

    Jeder Brenner hat seine eigene Kesselsperre mit eigenem Gedächtnis.
    Schaltet jemand einen davon von Hand ein, bleibt der andere gesperrt.
    Nach außen ist es eine Sperre: Sie gilt, solange einer gesperrt ist.
    """

    def __init__(self, teile: list[Kesselsperre]) -> None:
        self._teile = teile
        self._gescheitert = False

    def teil(self, taste: str) -> Kesselsperre | None:
        return next((teil for teil in self._teile if teil.teil(taste)), None)

    @property
    def gesperrte(self) -> list[str]:
        return [taste for teil in self._teile for taste in teil.gesperrte]

    @property
    def gesperrt(self) -> bool:
        return any(teil.gesperrt for teil in self._teile)

    @property
    def unvollstaendig(self) -> bool:
        """Ließ sich beim letzten Sperren nur ein Brenner sperren? Dann lohnt ein neuer Versuch."""
        return self._gescheitert

    @property
    def schaltet_wieder_ein(self) -> bool:
        return any(teil.schaltet_wieder_ein for teil in self._teile)

    @property
    def wartet_auf_abbrand(self) -> bool:
        return any(teil.wartet_auf_abbrand for teil in self._teile)

    def kessel_ein(self) -> bool | None:
        staende = [teil.kessel_ein() for teil in self._teile]
        return True if True in staende else None if None in staende else False

    @callback
    def beobachten(self, rueckruf):
        abmelden = [teil.beobachten(rueckruf) for teil in self._teile]

        def alle_abmelden() -> None:
            for eine in abmelden:
                eine()

        return alle_abmelden

    @callback
    def abgleichen(self) -> None:
        for teil in self._teile:
            teil.abgleichen()

    async def _alle(self, aufruf: str) -> list:
        """Versucht es an jedem Brenner, auch wenn es am ersten scheitert. Den Fehler gibt es danach."""
        ergebnisse, fehler = [], None
        for teil in self._teile:
            try:
                ergebnisse.append(await getattr(teil, aufruf)())
            except HomeAssistantError as err:
                fehler = fehler or err
        self._gescheitert = fehler is not None and aufruf == "async_sperren"
        if fehler is not None:
            raise fehler
        return ergebnisse

    async def async_sperren(self) -> None:
        await self._alle("async_sperren")

    async def async_freigeben(self) -> None:
        await self._alle("async_freigeben")

    async def async_bekraeftigen(self) -> bool:
        return any(await self._alle("async_bekraeftigen"))


def _ins_logbuch(coordinator: ETADataUpdateCoordinator, taste: str, ein: bool) -> None:
    eintrag = logbuch.pelletbrenner_geschaltet if taste == TWIN_TASTE else logbuch.kessel_geschaltet
    eintrag(coordinator.hass, coordinator.config_entry.entry_id, ein, "sperre")


async def verwaiste_sperre_aufloesen(
    hass: HomeAssistant, coordinator: ETADataUpdateCoordinator
) -> None:
    """Räumt auf, was von einer Sperre übrig ist, die es nicht mehr gibt - je Ein/Aus-Taste."""
    for taste in SPERRE_GEMERKT:
        await _verwaiste_sperre(hass, coordinator, taste)


async def _verwaiste_sperre(
    hass: HomeAssistant, coordinator: ETADataUpdateCoordinator, key: str
) -> None:
    """Räumt auf, wenn der Kessel als gesperrt gemerkt ist, es die Kesselsperre aber nicht gibt.

    Das kommt vor, wenn "Kessel sperren" oder der Fremderzeuger abgewählt
    wurden, während der Kessel gesperrt war - oder wenn die Anlage die
    Ein/Aus-Taste beim Start nicht bestätigt hat.
    Hat die Sperre den Kessel ausgeschaltet, bliebe er sonst aus, ohne
    dass es jemand merkt.

    Soll es die Sperre weiter geben, bleibt das Gemerkte stehen: Beim
    nächsten Start, bei dem die Anlage die Taste bestätigt, gilt die
    Sperre wieder. Sonst wird das Gemerkte gelöscht und der Kessel wieder
    eingeschaltet, soweit das geht. In jedem Fall, in dem der Kessel
    betroffen ist, erscheint eine Meldung in Home Assistant.
    """
    gemerkt = coordinator.sperre_gemerkt(key)
    sperre = coordinator.kesselsperre
    if gemerkt is None or (sperre is not None and sperre.teil(key) is not None):
        return
    geraet = "Pelletbrenner" if key == TWIN_TASTE else "Kessel"

    def melden(nachricht: str) -> None:
        _LOGGER.warning("ETA: %s", nachricht)
        persistent_notification.async_create(
            hass,
            nachricht,
            title="ETA Heizung: Kessel sperren",
            notification_id=(
                f"{DOMAIN}_kesselsperre_{coordinator.config_entry.entry_id}"
                + ("_twin" if key == TWIN_TASTE else "")
            ),
        )

    ausgeschaltet = gemerkt == KESSEL_GESPERRT_AUSGESCHALTET
    gewollt = (
        coordinator.kessel_sperre
        and key in coordinator.gesperrte_tasten
        and KESSEL_SPERRE["component"] in coordinator.components
    )
    if gewollt:
        if ausgeschaltet:
            melden(
                f"Home Assistant hält den {geraet} gesperrt, kann ihn aber gerade nicht "
                f"freigeben: Die Anlage hat die Ein/Aus-Taste des {geraet}s beim Start nicht "
                "bestätigt. Nach dem nächsten Neuladen der Integration geht es weiter. Soll "
                f"der {geraet} vorher laufen, bitte an der Heizung einschalten."
            )
        return

    coordinator.sperre_merken(key, None)
    plan = coordinator.aschebox
    if not ausgeschaltet:
        return
    if plan is not None and plan.haelt_aus(key):
        await plan.einschalten_uebernehmen()
        return
    taste = coordinator.switch_defs.get(key)
    if taste is None:
        melden(
            f"Home Assistant hatte den {geraet} gesperrt und dafür ausgeschaltet. Die Sperre "
            "gibt es nicht mehr, und einschalten kann Home Assistant ihn nicht. Ist er noch "
            "aus, bitte an der Heizung wieder einschalten."
        )
        return
    reading = (coordinator.data or {}).get(key)
    if reading is not None and reading.text == taste["ein_text"]:
        return
    try:
        await coordinator.client.async_set_value(taste["uri"], taste["ein_roh"])
    except ETAApiError as err:
        melden(
            f"Home Assistant hatte den {geraet} gesperrt und dafür ausgeschaltet. Die Sperre "
            f"gibt es nicht mehr, aber der {geraet} ließ sich nicht wieder einschalten ({err}). "
            f"Bitte den {geraet} selbst wieder einschalten."
        )
        return
    _ins_logbuch(coordinator, key, True)
    melden(
        f"Home Assistant hatte den {geraet} gesperrt und dafür ausgeschaltet. Die Sperre gibt "
        f"es nicht mehr - der {geraet} ist wieder eingeschaltet."
    )


class ETAKesselSperre(CoordinatorEntity[ETADataUpdateCoordinator], SwitchEntity):
    """Der Schalter "Kessel sperren": zeigt und bedient die Kesselsperre des Koordinators."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ETADataUpdateCoordinator, sperre: Kesselsperre | BeideSperren) -> None:
        super().__init__(coordinator)
        self._sperre = sperre
        self._attr_translation_key = KESSEL_SPERRE["translation_key"]
        self._attr_icon = KESSEL_SPERRE["icon"]
        self._attr_unique_id = (
            f"eta_switch_{coordinator.config_entry.entry_id}_{KESSEL_SPERRE['translation_key']}"
        )
        self._attr_device_info = coordinator.device_info

    async def async_added_to_hass(self) -> None:
        """Folgt der Sperre auch dann, wenn ein anderer sie bedient - etwa der Fremderzeuger."""
        await super().async_added_to_hass()
        self.async_on_remove(self._sperre.beobachten(self.async_write_ha_state))

    @property
    def is_on(self) -> bool:
        """Ein, solange Home Assistant den Kessel gesperrt hält."""
        return self._sperre.gesperrt

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Sagt, ob das Freigeben den Kessel wieder einschaltet.

        Am Stückholzkessel dazu, ob erst noch Holz abbrennt, und am SH TWIN,
        welche Brenner gerade gesperrt sind.
        """
        angaben: dict[str, Any] = {"schaltet_kessel_wieder_ein": self._sperre.schaltet_wieder_ein}
        if self.coordinator.kesselart == "stueckholz":
            angaben["wartet_auf_abbrand"] = self._sperre.wartet_auf_abbrand
        if "twin" in self.coordinator.components:
            angaben["gesperrt"] = [BRENNER_NAMEN[taste] for taste in self._sperre.gesperrte]
        return angaben

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._sperre.async_sperren()
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._sperre.async_freigeben()
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()


class ETAAnimationenSwitch(SwitchEntity, RestoreEntity):
    """Bewegte oder stehende Bilder in der Karte "ETA Übersicht".

    Die Karte fragt diesen Schalter ab: An zeigt sie Flamme, Funken,
    Schnecke und Fluss in Bewegung, aus je ein Standbild mit derselben
    Aussage - etwa für ein Wandtablet, das sparsam laufen soll. Nach einem
    Neustart gilt die letzte Einstellung, anfangs an.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "animationen"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        self._attr_unique_id = (
            f"eta_switch_{coordinator.config_entry.entry_id}_animationen"
        )
        self._attr_device_info = coordinator.device_info
        self._attr_is_on = True

    @property
    def icon(self) -> str:
        return "mdi:animation-play" if self.is_on else "mdi:image-outline"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        letzter = await self.async_get_last_state()
        if letzter is not None:
            self._attr_is_on = letzter.state != STATE_OFF

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()


class ETAFremderzeugerSchalter(SwitchEntity, RestoreEntity):
    """Der eigene Ein/Aus-Schalter des Fremderzeugers, siehe const.FREMDERZEUGER_SCHALTER.

    Nur, wenn für den Fremderzeuger allein ein Temperaturfühler gewählt
    ist. Aus heißt: Er wird nicht beachtet, der Kessel bleibt frei. An die
    Anlage schreibt der Schalter nichts. Nach einem Neustart gilt die
    letzte Einstellung, anfangs ein.
    """

    _attr_has_entity_name = True
    _attr_translation_key = FREMDERZEUGER_SCHALTER
    _attr_should_poll = False
    _attr_icon = "mdi:fireplace"

    def __init__(self, coordinator: ETADataUpdateCoordinator) -> None:
        self._fremderzeuger = coordinator.fremderzeuger
        self._attr_unique_id = (
            f"eta_switch_{coordinator.config_entry.entry_id}_{FREMDERZEUGER_SCHALTER}"
        )
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool:
        return self._fremderzeuger.eingeschaltet

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        letzter = await self.async_get_last_state()
        if letzter is not None and letzter.state == STATE_OFF:
            self._fremderzeuger.einschalten(False)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._fremderzeuger.einschalten(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._fremderzeuger.einschalten(False)
        self.async_write_ha_state()
