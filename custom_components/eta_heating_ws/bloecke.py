"""Welcher Funktionsblock der Heizung welches Teil der Anlage ist.

Die Einrichtung fragt nicht, was an der Anlage vorhanden ist und wie es
dort heißt. Sie liest den Menübaum, ordnet jedem Funktionsblock sein Teil
zu und lässt das nur noch bestätigen.

Am Namen allein geht das nicht: Funktionsblöcke lassen sich am Display
umbenennen, aus "HK" wird "HK Bernd". Die Adresse eines Blocks endet aber
auf eine Nummer, die beim Umbenennen bleibt und seine Art verrät: An allen
gemeldeten Anlagen ist /…/10101 der erste Heizkreis und /…/10201 das
Pelletlager, auch wenn sie "HK Senior" und "Silo" heißen. Siehe NUMMERN.

Nicht jeder Block im Menübaum gehört zu einem Teil, das es an der Anlage
gibt - manche Heizung führt etwa ein Warmwasser oder einen Puffer, den
niemand angeschlossen hat. Solche Blöcke erkennt async_ohne_messwerte
daran, dass keiner ihrer Fühler etwas misst.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass

from .api import ETAApiClient, ETAValue
from .const import (
    COMPONENTS,
    EXTERNE_ANFORDERUNGEN,
    FERNLEITUNGEN,
    FUB_ROLE_DEFAULT_NAMES,
    HEIZKREISE,
    PARTIKEL_NETZTEILE,
    PARTIKEL_WERTE,
    PUFFER_SPEICHER,
    SENSORS,
    WARMWASSER_SPEICHER,
    fub_roles_for_components,
    normalize_components,
)
from .uri_discovery import (
    _as_list,
    _finde_nach_kennung,
    _resolve_fubs_by_role,
    _vergleichsname,
    async_discover_uris,
    raum_nach_nummer,
)
from .weitere_werte import verborgen

SYS = "sys"
"""Der Block mit der Außentemperatur. Er ist keine Komponente, wird aber wie ein Teil zugeordnet."""

KEINS = "keins"
"""Die Wahl für einen Block, den die Integration nicht verwenden soll."""

TEILE_JE_ART: dict[str, tuple[str, ...]] = {
    "kessel": ("kessel",),
    "puffer": tuple(PUFFER_SPEICHER),
    "warmwasser": tuple(WARMWASSER_SPEICHER),
    "heizkreis": tuple(HEIZKREISE),
    "externe_anforderung": tuple(EXTERNE_ANFORDERUNGEN),
}
TEILE_JE_ART |= {
    komponente: tuple(FERNLEITUNGEN) if komponente in FERNLEITUNGEN else (komponente,)
    for komponente, angaben in COMPONENTS.items()
    if angaben["roles"]
    and komponente not in list(FERNLEITUNGEN)[1:]
    and not any(komponente in teile for teile in TEILE_JE_ART.values())
}
TEILE_JE_ART[SYS] = (SYS,)
"""Je Art eines Funktionsblocks die Teile, die er sein kann, in der Reihenfolge der Einrichtung."""

ALLE_TEILE = tuple(teil for teile in TEILE_JE_ART.values() for teil in teile)

NUMMERN: dict[int, tuple[str, int]] = {
    1002: ("kessel", 0),
    1026: ("kessel", 0),
    1030: ("kessel", 0),
    1034: ("kessel", 0),
    1039: ("kessel", 0),
    1051: ("kessel", 0),
    1056: ("kessel", 0),
    1089: ("kessel", 0),
    1010: ("heizkreis", 0),
    1048: ("heizkreis", 1),
    1023: ("warmwasser", 0),
    1053: ("warmwasser", 0),
    1011: ("warmwasser", 1),
    1060: ("puffer", 0),
    1025: ("puffer", 1),
    1020: ("lager", 0),
    1021: ("lager", 1),
    1022: ("solar", 0),
    1024: (SYS, 0),
    1028: ("brenner", 0),
    1029: ("fremdwaerme", 0),
    1031: ("externe_anforderung", 0),
    1033: ("fernleitung", 0),
    1040: ("twin", 0),
    1057: ("partikelabscheider", 0),
    1085: ("brennwert", 0),
    1096: ("pvm", 0),
}
"""Die Nummer eines Blocks ohne ihre letzte Ziffer: seine Art und der Rang darin.

Die letzte Ziffer zählt die Blöcke gleicher Art: 10101 ist HK, 10102 ist
HK2. So steht es in jedem gemeldeten Menübaum. Der Rang ordnet zwei
Bauarten derselben Art: PufferFlex (1060) vor dem älteren Puffer (1025),
Frischwassermodul (1053) vor dem Warmwasserspeicher (1011). Auch das
Pelletlager hat zwei Nummern: 1020, und an einem SH TWIN und einem
Pelletkessel 1021. 1040 ist der Pelletteil des SH TWIN. 1048 ist der
gemeinsame Heizkreis einer Einzelraumregelung. Ihre Räume stehen nicht
hier, sie sind keine Teile zum Zuordnen, siehe const.RAEUME.

Von vier Kesseln liegt noch kein Menübaum vor, ihre Nummern sind unbelegt:
1026 PE-K, 1030 ein Hackgutkessel vor dem eHACK, 1034 ein Hackgutkessel mit
Vorschubrost und 1051 ein großer PC. Ebenso 1023, das Frischwassermodul
der ersten Generation mit nur einer Pumpe.

Eine Nummer, die hier fehlt, kennt die Integration noch nicht. Dann
entscheidet der Name, siehe _art_nach_namen, und sonst der Nutzer.
"""

VORLAUF_ANGEZEIGT = "/0/0/12241"
"""Womit die Adresse des angezeigten Vorlaufs eines Heizkreises endet.

Das ist kein Fühler: Ein Heizkreis nur mit Pumpe hat weder Mischer noch
Vorlauffühler. Die Heizung zeigt dann die Temperatur, mit der er versorgt
wird - und "---", solange er ausgeschaltet ist.
"""

MIT_FUEHLER = ("puffer", "warmwasser", "heizkreis", "solar", "fremdwaerme")
"""Arten, die ohne messenden Fühler als nicht vorhanden gelten, siehe async_ohne_messwerte.

Ein Brenner zum Beispiel gehört nicht dazu: Eine Gastherme ohne
Temperaturfühler an der Regelung gibt es wirklich.
"""

_EINGANG = re.compile(r"/0/\d{5}/0$")
"""Womit die Adresse eines angeschlossenen Fühlers, einer Pumpe oder eines Ventils endet."""


@dataclass(frozen=True)
class Block:
    """Ein Funktionsblock im Menübaum der Heizung."""

    uri: str
    name: str
    art: str | None
    """Eine Art aus TEILE_JE_ART oder None, wenn weder Nummer noch Name sie verraten."""
    rang: int = 0
    nummer: int = 1
    """Der wievielte seiner Art: HK ist 1, HK2 ist 2."""


def _art_nach_nummer(uri: str) -> tuple[str, int, int] | None:
    letzte = uri.rstrip("/").rsplit("/", 1)[-1]
    if not letzte.isdigit():
        return None
    gruppe, stelle = divmod(int(letzte), 10)
    if gruppe not in NUMMERN:
        return None
    art, rang = NUMMERN[gruppe]
    return art, rang, stelle


def _art_nach_namen(name: str) -> tuple[str, int, int] | None:
    """Art, Rang und Nummer eines Blocks, der einen der ETA-Standardnamen trägt."""
    gesucht = _vergleichsname(name)
    for art, teile in TEILE_JE_ART.items():
        for stelle, teil in enumerate(teile, start=1):
            namen = [_vergleichsname(n) for n in FUB_ROLE_DEFAULT_NAMES[rolle(teil)]]
            if gesucht in namen:
                aelter = art in ("puffer", "warmwasser") and not gesucht.startswith(
                    ("pufferflex", "fwm")
                )
                return art, int(aelter), stelle
    return None


def eigener_name(name: str | None) -> bool:
    """Hat jemand diesen Block am Display umbenannt? "HK" und "HK2" heißen ab Werk so, "HK Bernd" nicht."""
    return bool(name) and _art_nach_namen(name) is None


def rolle(teil: str) -> str:
    """Unter welcher Rolle der Block dieses Teils gespeichert wird, siehe FUB_ROLE_DEFAULT_NAMES."""
    return SYS if teil == SYS else COMPONENTS[teil]["roles"][0]


def _fubs(menue: Any) -> list[dict[str, Any]]:
    knoten = menue
    for name in ("eta", "menu", "fub"):
        knoten = knoten.get(name) if isinstance(knoten, dict) else None
    return [fub for fub in _as_list(knoten) if isinstance(fub, dict)]


def bloecke_im_menue(menue: Any) -> list[Block]:
    """Die Funktionsblöcke eines gelesenen Menübaums, ohne den Block Diagnose.

    Den zeigt die Integration nirgends, siehe weitere_werte.VERBORGEN. Auch
    ohne die Räume einer Einzelraumregelung: Die verwendet sie immer.
    """
    bloecke = []
    for fub in _fubs(menue):
        uri, name = fub.get("@uri"), (fub.get("@name") or "").strip()
        if not uri or not name or verborgen(fub) or raum_nach_nummer(uri):
            continue
        art, rang, nummer = _art_nach_nummer(uri) or _art_nach_namen(name) or (None, 0, 1)
        if art == "partikelabscheider" and not _zeigt_netzteil(fub):
            continue
        bloecke.append(Block(uri, name, art, rang, nummer))
    return bloecke


def _zeigt_netzteil(fub: dict[str, Any]) -> bool:
    """Nennt ein Partikelabscheider Hochspannung, Strom oder Leistung?

    Nur das zeigt die Integration aus diesem Block. Eine alte Regelung führt
    nichts davon, sondern bloß einen Zustand und Betriebsstunden. Dann
    bliebe das Teil in der Karte leer, deshalb steht es nicht zur Wahl.
    """
    return any(
        _finde_nach_kennung(fub, f"{nummer}/0/{kennung}")
        for _zusatz, nummer in PARTIKEL_NETZTEILE.values()
        for _art, _bezeichnung, _name, kennung, _symbol in PARTIKEL_WERTE
    )


def vorschlagen(bloecke: list[Block]) -> dict[str, str]:
    """Je Adresse eines Blocks das Teil, das er vermutlich ist.

    Heizkreise behalten ihre Nummer: Führt die Anlage HK und HK3, sind
    das Heizkreis 1 und 3. Alle anderen Blöcke einer Art bekommen der
    Reihe nach die Plätze - PufferFlex, PufferFlex 2, Puffer, Puffer 2
    also die Pufferspeicher 1 bis 4. Blöcke unbekannter Art und solche,
    für die kein Platz mehr frei ist, fehlen.
    """
    zuordnung: dict[str, str] = {}
    for art, teile in TEILE_JE_ART.items():
        offen = sorted(
            (block for block in bloecke if block.art == art),
            key=lambda block: (block.rang, block.nummer),
        )
        frei = list(teile)
        if art == "heizkreis":
            for block in list(offen):
                wunsch = teile[block.nummer - 1] if 0 < block.nummer <= len(teile) else None
                if wunsch in frei:
                    zuordnung[block.uri] = wunsch
                    frei.remove(wunsch)
                    offen.remove(block)
        zuordnung |= {block.uri: teil for block, teil in zip(offen, frei)}
    return zuordnung


def zugeordnete(
    menue: Any,
    komponenten: list[str],
    namen: dict[str, str] | None,
    adressen: dict[str, str] | None,
) -> dict[str, str]:
    """Je Adresse eines Blocks das Teil, als das die Integration ihn schon verwendet."""
    je_rolle = _resolve_fubs_by_role(_fubs(menue), namen, adressen)
    teile = [teil for teil in ALLE_TEILE if teil == SYS or teil in komponenten]
    return {
        je_rolle[rolle(teil)]["@uri"]: teil
        for teil in teile
        if (je_rolle.get(rolle(teil)) or {}).get("@uri")
    }


def wiederfinden(
    bloecke: list[Block], zuordnung: dict[str, str], fehlende: list[str]
) -> dict[str, str]:
    """Freie Blöcke für eingerichtete Teile, deren Block unter seinem Namen nicht mehr da ist.

    So ist es, nachdem jemand einen Block am Display umbenannt hat. Ein
    Heizkreis muss dafür seine Nummer haben. Bei allen anderen Arten
    müssen genau so viele Blöcke frei sein, wie Teile fehlen - sonst ist
    offen, welcher wohin gehört, und der Nutzer wählt selbst.
    """
    gefunden: dict[str, str] = {}
    for art, teile in TEILE_JE_ART.items():
        gesucht = [teil for teil in teile if teil in fehlende]
        frei = sorted(
            (block for block in bloecke if block.art == art and block.uri not in zuordnung),
            key=lambda block: (block.rang, block.nummer),
        )
        if art == "heizkreis":
            passend = {teile[b.nummer - 1]: b for b in frei if 0 < b.nummer <= len(teile)}
            gefunden |= {passend[teil].uri: teil for teil in gesucht if teil in passend}
        elif len(frei) == len(gesucht):
            gefunden |= {block.uri: teil for block, teil in zip(frei, gesucht)}
    return gefunden


def moegliche_teile(
    block: Block, bloecke: list[Block], vergeben: set[str]
) -> list[str]:
    """Was für einen Block zur Wahl steht - so wenig wie möglich.

    Verrät die Heizung seine Art, stehen nur deren Plätze da, und davon
    so viele, wie es Blöcke dieser Art gibt. Gibt es daneben Blöcke
    unbekannter Art, einer mehr: Ein solcher könnte dazugehören. Plätze in
    vergeben stehen immer zur Wahl, samt allen davor. Den einzigen Kessel
    und die Außentemperatur kann man nicht abwählen, sie gehören zu jeder
    Anlage.
    """
    je_art = Counter(b.art for b in bloecke)
    mehr = int(je_art[None] > 0)

    def plaetze(art: str) -> list[str]:
        teile = TEILE_JE_ART[art]
        hoechster = max((i for i, teil in enumerate(teile, 1) if teil in vergeben), default=0)
        return list(teile[: max(je_art[art] + mehr, hoechster)])

    if block.art is None:
        return [KEINS, *(teil for art in TEILE_JE_ART for teil in plaetze(art))]
    if block.art in ("kessel", SYS) and je_art[block.art] == 1:
        return plaetze(block.art)
    return [*plaetze(block.art), KEINS]


def mehrfach_vergeben(zuordnung: dict[str, str]) -> list[str]:
    """Die Adressen der Blöcke, die sich ein Teil mit einem anderen Block teilen."""
    anzahl = Counter(teil for teil in zuordnung.values() if teil != KEINS)
    return [uri for uri, teil in zuordnung.items() if anzahl[teil] > 1]


def einrichtung(
    bloecke: list[Block],
    zuordnung: dict[str, str],
    ohne_block: list[str] | tuple[str, ...] = (),
    namen: dict[str, str] | None = None,
    adressen: dict[str, str] | None = None,
) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """Was aus einer Zuordnung gespeichert wird: Komponenten, Blocknamen und Blockadressen je Rolle.

    ohne_block sind eingerichtete Teile, die bleiben sollen, obwohl die
    Heizung ihren Block gerade nicht meldet. Sie behalten Namen und
    Adresse aus namen und adressen. Meldet die Heizung keinen Kessel oder
    keine Außentemperatur, steht dort der Standardname.
    """
    namen, adressen = namen or {}, adressen or {}
    je_teil = {
        zuordnung[block.uri]: block
        for block in bloecke
        if zuordnung.get(block.uri, KEINS) != KEINS
    }
    komponenten = normalize_components(
        [*(teil for teil in je_teil if teil != SYS), *ohne_block]
    )
    je_rolle = {rolle(teil): block for teil, block in je_teil.items()}
    rollen = fub_roles_for_components(komponenten)
    neue_namen = {
        r: je_rolle[r].name if r in je_rolle else namen.get(r) or FUB_ROLE_DEFAULT_NAMES[r][0]
        for r in rollen
    }
    neue_adressen = {
        r: je_rolle[r].uri if r in je_rolle else adressen[r]
        for r in rollen
        if r in je_rolle or adressen.get(r)
    }
    return komponenten, neue_namen, neue_adressen


def _misst(wert: ETAValue | None) -> bool:
    """Zeigt dieser Fühler etwas an? Ohne Fühler meldet die Heizung Striche oder "xxx" ohne Einheit."""
    return (
        wert is not None and wert.value is not None and not wert.is_text and bool(wert.unit)
    )


def _ist_fuehler(teil: str, schluessel: str) -> bool:
    if schluessel.startswith(f"{teil}_fuehler_"):
        return True
    angaben = SENSORS.get(schluessel, {})
    return (
        angaben.get("component") == teil
        and angaben.get("device_class") == SensorDeviceClass.TEMPERATURE
    )


async def _fuehler_lesen(
    client: ETAApiClient, menue: Any, bloecke: list[Block], zuordnung: dict[str, str]
) -> dict[str, dict[str, tuple[str, ETAValue | None]]]:
    """Je Teil aus zuordnung seine Temperaturfühler: Schlüssel des Messwerts, Adresse und Wert.

    Der Wert ist None, wenn er sich nicht lesen ließ.
    """
    _, namen, adressen = einrichtung(bloecke, zuordnung)
    gefunden, _ = await async_discover_uris(None, namen, menue=menue, fub_adressen=adressen)
    fuehler = {
        teil: {key: uri for key, uri in gefunden.items() if _ist_fuehler(teil, key)}
        for teil in zuordnung.values()
    }
    werte = await client.async_get_values(
        {uri: uri for uris in fuehler.values() for uri in uris.values()}
    )
    return {
        teil: {key: (uri, werte.get(uri)) for key, uri in uris.items()}
        for teil, uris in fuehler.items()
    }


async def async_nicht_verwendete(
    client: ETAApiClient,
    menue: Any,
    komponenten: list[str],
    namen: dict[str, str] | None,
    adressen: dict[str, str] | None,
) -> list[dict[str, Any]]:
    """Was die Temperaturfühler der Blöcke melden, die im Menü stehen, aber nicht eingerichtet sind.

    Für die Diagnose: Nach genau diesen Werten entscheidet
    async_ohne_messwerte, ob es ein Teil gibt. Misst ein Fühler nichts,
    steht als Wert der Text der Heizung da, etwa "---" oder "xxx". Ließ er
    sich nicht lesen, ist der Wert None. Blöcke unbekannter Art fehlen, von
    ihnen ist kein Fühler bekannt.
    """
    verwendet = zugeordnete(menue, komponenten, namen, adressen)
    frei = [block for block in bloecke_im_menue(menue) if block.uri not in verwendet]
    zuordnung = vorschlagen(frei)
    if not zuordnung:
        return []
    fuehler = await _fuehler_lesen(client, menue, frei, zuordnung)
    return [
        {
            "block": block.name,
            "messwert": key,
            "adresse": uri,
            "wert": wert and (wert.display if _misst(wert) else wert.text),
            "einheit": wert.unit if wert else "",
        }
        for block in frei
        if block.uri in zuordnung
        for key, (uri, wert) in sorted(fuehler[zuordnung[block.uri]].items())
    ]


async def async_ohne_messwerte(
    client: ETAApiClient, menue: Any, bloecke: list[Block]
) -> set[str]:
    """Die Adressen der Blöcke, die im Menü stehen, von denen aber kein Fühler etwas misst.

    Gelesen werden nur die Temperaturen der Arten aus MIT_FUEHLER.
    Sollwerte, Zeiten und Zustände helfen nicht weiter: Die meldet die
    Heizung auch für ein Teil, das es nicht gibt. Führt ein Block gar
    keinen Fühler, ist nichts zu entscheiden, und er zählt als vorhanden.

    Der angezeigte Vorlauf eines Heizkreises zählt deshalb nur, wenn er
    etwas misst, siehe VORLAUF_ANGEZEIGT. Sonst fehlte jeder Heizkreis
    ohne eigenen Fühler, der beim Einrichten gerade aus ist, etwa im Sommer.
    Bei Solar genügt auch ein anderer Fühler des Blocks, siehe _misst_anderswo.

    Ebenso ein Block, von dem sich nicht jeder Fühler lesen ließ. Misst
    an der ganzen Anlage kein Fühler etwas, sagt das nichts über einzelne
    Blöcke aus - dann ist das Ergebnis leer.
    """
    zuordnung = {
        uri: teil
        for uri, teil in vorschlagen(bloecke).items()
        if any(teil in TEILE_JE_ART[art] for art in MIT_FUEHLER)
    }
    fuehler = {
        teil: [
            wert
            for uri, wert in gelesen.values()
            if _misst(wert) or not uri.endswith(VORLAUF_ANGEZEIGT)
        ]
        for teil, gelesen in (await _fuehler_lesen(client, menue, bloecke, zuordnung)).items()
    }
    messen = {teil for teil, werte in fuehler.items() if any(map(_misst, werte))}
    if not messen:
        return set()
    leer = {
        uri
        for uri, teil in zuordnung.items()
        if fuehler[teil] and teil not in messen and None not in fuehler[teil]
    }
    solar = {uri for uri in leer if zuordnung[uri] in TEILE_JE_ART["solar"]}
    return leer - await _misst_anderswo(client, menue, solar)


async def _misst_anderswo(client: ETAApiClient, menue: Any, bloecke: set[str]) -> set[str]:
    """Welche dieser Blöcke an irgendeinem ihrer übrigen Eingänge eine Temperatur messen.

    Von einem Solar-Block kennt die Integration nur die Kollektorfühler.
    Ist der einzige defekt, meldet er "---", als gäbe es ihn nicht. Vorlauf
    und Rücklauf messen dann aber weiter, und daran ist die Anlage zu
    erkennen.
    """
    eingaenge = {
        uri: fub["@uri"]
        for fub in _fubs(menue)
        if fub.get("@uri") in bloecke
        for uri in _adressen(fub)
        if _EINGANG.search(uri)
    }
    if not eingaenge:
        return set()
    werte = await client.async_get_values({uri: uri for uri in eingaenge})
    return {
        block
        for uri, block in eingaenge.items()
        if _misst(wert := werte.get(uri)) and "°" in wert.unit
    }


def _adressen(knoten: dict[str, Any]) -> list[str]:
    """Die Adressen aller Menüpunkte unter diesem."""
    adressen = []
    for punkt in _as_list(knoten.get("object")):
        if isinstance(punkt, dict):
            adressen += [punkt.get("@uri", ""), *_adressen(punkt)]
    return adressen
