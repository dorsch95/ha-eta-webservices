"""Zugriff auf die RESTful Webservices einer ETA-Heizung."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, NamedTuple

import aiohttp
import xmltodict
from homeassistant.core import HomeAssistant

from .const import MAX_PARALLEL_REQUESTS, REQUEST_TIMEOUT, MENU_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class ETAApiError(Exception):
    """Fehler beim Zugriff auf die ETA-Webservices."""


class ETAAntwortError(ETAApiError):
    """Die Anlage hat geantwortet, aber nicht mit dem Gefragten - sie ist also erreichbar.

    status ist der HTTP-Status, wenn es an ihm lag. Ab 500 hat sich die
    Anlage nicht gegen die Anfrage entschieden, sondern konnte gerade nicht.
    """

    def __init__(self, text: str, status: int | None = None) -> None:
        super().__init__(text)
        self.status = status


class ETANotFoundError(ETAAntwortError):
    """Die Anlage kennt die angefragte Ressource nicht.

    Tritt zum Beispiel auf, wenn ein Variablensatz nach einem Neustart der
    Anlage verschwunden ist oder die Firmware /user/varinfo noch nicht
    unterstützt.
    """


KEINE_STOERUNG = frozenset({"blockierschutz der antriebe ist aktiv"})
"""Meldungen über eine gewöhnliche Funktion der Heizung, klein geschrieben.

Für den Blockierschutz bewegt sie Pumpen und Mischer kurz, damit sie
nicht festsitzen. Das meldet sie auf demselben Weg wie eine Störung.
"""


def _grund_der_ablehnung(antwort: str | None) -> str:
    """Womit die Anlage eine Ablehnung begründet, zum Anhängen an die Fehlermeldung, etwa ": Value out of range"."""
    grund = re.search(r"<error[^>]*>([^<]*)<", antwort or "")
    return f": {grund[1].strip()}" if grund and grund[1].strip() else ""


class ETAError:
    """Eine Meldung, die an der Anlage gerade ansteht."""

    __slots__ = ("fub", "msg", "priority", "time", "text")

    def __init__(self, fub: str, msg: str, priority: str, time: str, text: str) -> None:
        self.fub = fub
        self.msg = msg
        self.priority = priority
        self.time = time
        self.text = text

    @property
    def ist_stoerung(self) -> bool:
        """Alles außer dem, was sicher keine ist, siehe KEINE_STOERUNG."""
        return (self.msg or "").strip().casefold() not in KEINE_STOERUNG

    def as_dict(self) -> dict[str, str]:
        return {
            "funktionsblock": self.fub,
            "meldung": self.msg,
            "prioritaet": self.priority,
            "zeit": self.time,
            "hinweis": self.text,
        }


class ETAValue:
    """Ein einzelner von der Anlage gelesener Messwert.

    Die Anlage liefert zu jedem Wert sowohl eine Zahl als auch einen
    formatierten Text. Beide werden behalten, weil erst die
    Sensordefinition entscheidet, welcher von beiden angezeigt wird.

    Rechnet die Integration einen Wert um, steht unter quelle, was die
    Anlage gemeldet hat, siehe pumpen.py. Die Diagnose nennt beides.
    """

    __slots__ = ("value", "text", "unit", "is_text", "dec_places", "quelle")

    def __init__(
        self,
        value: float | None,
        text: str,
        unit: str,
        is_text: bool,
        dec_places: int | None = None,
        quelle: ETAValue | None = None,
    ) -> None:
        self.value = value
        self.text = text
        self.unit = unit
        self.is_text = is_text
        self.dec_places = dec_places
        self.quelle = quelle

    @property
    def display(self) -> float | str | None:
        """Der Wert in der Form, in der die Anlage ihn darstellt."""
        if self.is_text:
            return self.text
        return self.value


class Zeitfenster(NamedTuple):
    """Ein Zeitfenster aus dem Zeitprogramm eines Heizkreises.

    Beginn und Ende in Viertelstunden ab Mitternacht, 0 bis 96. Ein Fenster
    mit Ende nicht nach dem Beginn ist leer. wert ist die Raumtemperatur als
    Rohwert (21,0 °C bei Skalierung 10 also 210) - oder None, wenn das
    Fenster keine Temperatur trägt.
    """

    beginn: int
    ende: int
    wert: int | None

    @property
    def leer(self) -> bool:
        return self.ende <= self.beginn

    def gleich(self, anderes: Zeitfenster) -> bool:
        """Gleich für die Anlage: zwei leere Fenster unterscheiden sich nicht in ihren Zeiten."""
        if self.leer and anderes.leer:
            return self.wert == anderes.wert
        return self == anderes


_ZEITFENSTER_RE = re.compile(
    r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})(?:\s+(-?\d+(?:[.,]\d+)?))?"
)


def zeitfenster_aus_text(text: str, skala: float) -> Zeitfenster | None:
    """Liest ein Zeitfenster aus dem Text, den die Anlage dazu meldet.

    An einer echten Anlage gesehen: "00:00 - 24:00 21,0" mit Temperatur,
    laut Dokumentation auch "00:00 - 24:00" ohne. None, wenn der Text
    nicht so aussieht.
    """
    treffer = _ZEITFENSTER_RE.match(text or "")
    if treffer is None:
        return None
    von_h, von_m, bis_h, bis_m, temperatur = treffer.groups()
    wert = None
    if temperatur is not None:
        wert = round(float(temperatur.replace(",", ".")) * skala)
    return Zeitfenster(
        round((int(von_h) * 60 + int(von_m)) / 15),
        round((int(bis_h) * 60 + int(bis_m)) / 15),
        wert,
    )


class ETAApiClient:
    """Kapselt alle HTTP-Aufrufe gegen eine ETA-Anlage."""

    def __init__(
        self,
        hass: HomeAssistant,
        session: aiohttp.ClientSession,
        host: str,
        port: int,
    ) -> None:
        self._hass = hass
        self._session = session
        self._host = host
        self._port = port
        self._semaphore = asyncio.Semaphore(MAX_PARALLEL_REQUESTS)
        self.beschreibungen: dict[str, dict[str, Any]] = {}
        """Was /user/varinfo seit dem Start je Adresse geliefert hat, siehe async_get_beschreibung."""

    @property
    def base_url(self) -> str:
        return f"http://{self._host}:{self._port}"

    async def _get_text(self, path: str, timeout: float) -> str:
        """Holt eine Ressource und gibt den Rohtext zurück."""
        return await self._request("GET", path, timeout)

    async def _request(
        self,
        methode: str,
        path: str,
        timeout: float,
        daten: dict[str, str] | None = None,
    ) -> str:
        """Führt eine HTTP-Anfrage aus und gibt den Rohtext zurück.

        Höchstens MAX_PARALLEL_REQUESTS Anfragen laufen gleichzeitig, egal
        woher sie kommen - die Steuerung beantwortet sonst nicht mehr jede.
        Die Wartezeit davor zählt nicht zum Zeitlimit.
        """
        url = f"{self.base_url}{path}"
        try:
            async with self._semaphore, self._session.request(
                methode,
                url,
                data=daten,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                if response.status == 404:
                    raise ETANotFoundError(f"{url} ist der Anlage nicht bekannt")
                if response.status not in (200, 201):
                    grund = _grund_der_ablehnung(await response.text())
                    raise ETAAntwortError(f"HTTP {response.status} für {url}{grund}", response.status)
                return await response.text()
        except asyncio.TimeoutError as err:
            raise ETAApiError(f"Zeitüberschreitung bei {url}") from err
        except (aiohttp.ClientError, OSError) as err:
            raise ETAApiError(f"Verbindungsfehler bei {url}: {err}") from err

    async def _parse_xml(self, xml_text: str) -> dict[str, Any]:
        """Parst XML im Executor, damit der Event Loop frei bleibt.

        Der Menübaum einer Anlage kann mehrere hundert Kilobyte groß sein -
        das Parsen davon blockiert den Event Loop sonst spürbar.
        """
        try:
            return await self._hass.async_add_executor_job(
                lambda: xmltodict.parse(xml_text, process_namespaces=False)
            )
        except Exception as err:
            raise ETAApiError(f"XML konnte nicht geparst werden: {err}") from err

    async def async_get_api_version(self) -> str | None:
        """Liest die Version der Webservice-Schnittstelle.

        Daran hängt, was die Anlage kann: Zeitfenster lassen sich ab 1.1
        setzen, /user/varinfo gibt es ab 1.2.
        """
        try:
            xml_text = await self._get_text("/user/api", REQUEST_TIMEOUT)
            parsed = await self._parse_xml(xml_text)
        except ETAApiError as err:
            _LOGGER.debug("ETA: API-Version nicht lesbar: %s", err)
            return None

        root = next(iter(parsed.values()), None)
        if isinstance(root, dict):
            api = root.get("api")
            if isinstance(api, dict):
                return api.get("@version")
        return None

    async def async_get_errors(self) -> list[ETAError]:
        """Liest die Meldungen, die an der Anlage gerade anstehen."""
        xml_text = await self._get_text("/user/errors", REQUEST_TIMEOUT)
        parsed = await self._parse_xml(xml_text)

        root = next(iter(parsed.values()), None)
        if not isinstance(root, dict):
            return []
        errors_node = root.get("errors")
        if not isinstance(errors_node, dict):
            return []

        gefunden: list[ETAError] = []
        for fub in _as_list(errors_node.get("fub")):
            if not isinstance(fub, dict):
                continue
            name = fub.get("@name", "")
            for eintrag in _as_list(fub.get("error")):
                if not isinstance(eintrag, dict):
                    continue
                gefunden.append(
                    ETAError(
                        fub=name,
                        msg=eintrag.get("@msg", ""),
                        priority=eintrag.get("@priority", ""),
                        time=eintrag.get("@time", ""),
                        text=(eintrag.get("#text") or "").strip(),
                    )
                )
        return gefunden

    async def async_get_varinfo(self, uri: str) -> dict[str, Any] | None:
        """Liest die Beschreibung einer Variable.

        Liefert unter anderem die gültigen Werte einer Textvariable und ob
        sie überhaupt geschrieben werden darf. Ältere Anlagen kennen die
        Ressource nicht - dann ist das Ergebnis None.
        """
        try:
            xml_text = await self._get_text(f"/user/varinfo{uri}", REQUEST_TIMEOUT)
            parsed = await self._parse_xml(xml_text)
        except ETAApiError as err:
            _LOGGER.debug("ETA: varinfo für %s nicht verfügbar: %s", uri, err)
            return None

        root = next(iter(parsed.values()), None)
        if not isinstance(root, dict):
            return None
        var_info = root.get("varInfo")
        if not isinstance(var_info, dict):
            return None
        variable = var_info.get("variable")
        if not isinstance(variable, dict):
            return None

        gueltige: dict[str, str] = {}
        grenzen: dict[str, float | None] = {"min": None, "max": None}
        werte = variable.get("validValues")
        if isinstance(werte, dict):
            for eintrag in _as_list(werte.get("value")):
                if isinstance(eintrag, dict) and eintrag.get("@strValue"):
                    gueltige[eintrag["@strValue"]] = (eintrag.get("#text") or "").strip()
            for grenze in grenzen:
                grenzen[grenze] = _zahl(werte.get(grenze))

        self.beschreibungen[uri] = {
            "name": variable.get("@name"),
            "full_name": variable.get("@fullName"),
            "unit": variable.get("@unit", ""),
            "type": variable.get("type"),
            "writable": variable.get("@isWritable") == "1",
            "valid_values": list(gueltige),
            "raw_values": gueltige,
            "scale": _zahl(variable.get("@scaleFactor")) or 1.0,
            "stellen": _zahl(variable.get("@decPlaces")),
            "min_roh": grenzen["min"],
            "max_roh": grenzen["max"],
            "zeitfenster": (
                _zeitfenster_grenzen(werte)
                if str(variable.get("type") or "").upper().startswith("TIMESLOT")
                else None
            ),
        }
        return self.beschreibungen[uri]

    async def async_get_beschreibung(self, uri: str) -> dict[str, Any] | None:
        """Wie async_get_varinfo, aber eine schon gelesene Beschreibung kommt aus dem Gedächtnis.

        Für Diagnose und Meldung: Eine Beschreibung kostet die Anlage fast
        eine Sekunde und ändert sich im Betrieb nicht. Wo es darauf ankommt,
        ob etwas gerade beschreibbar ist, wird sie neu gelesen.
        """
        return self.beschreibungen.get(uri) or await self.async_get_varinfo(uri)

    async def async_get_varinfo_text(self, uri: str) -> str:
        """Die Beschreibung einer Variable, so wie die Anlage sie schickt - für die Diagnose."""
        return await self._get_text(f"/user/varinfo{uri}", REQUEST_TIMEOUT)

    async def async_get_zeitfenster(self, uri: str) -> Zeitfenster:
        """Liest ein Zeitfenster.

        Beginn, Ende und Temperatur stehen nur im Text (strValue); der
        Rohwert daneben ist an der Testanlage 0.
        """
        xml_text = await self._get_text(f"/user/var{uri}", REQUEST_TIMEOUT)
        parsed = await self._parse_xml(xml_text)
        root = next(iter(parsed.values()), None)
        knoten = root.get("value") if isinstance(root, dict) else None
        if not isinstance(knoten, dict):
            raise ETAApiError(f"Antwort zu {uri} enthält kein <value>-Element")
        fenster = zeitfenster_aus_text(
            knoten.get("@strValue", ""), _zahl(knoten.get("@scaleFactor")) or 1.0
        )
        if fenster is None:
            raise ETAApiError(f"{uri} meldet kein Zeitfenster: {knoten.get('@strValue')!r}")
        return fenster

    async def async_set_zeitfenster(self, uri: str, fenster: Zeitfenster) -> None:
        """Setzt ein Zeitfenster: Beginn und Ende als Formularfelder, die Temperatur als Rohwert."""
        daten = {"begin": str(fenster.beginn), "end": str(fenster.ende)}
        if fenster.wert is not None:
            daten["value"] = str(fenster.wert)
        antwort = await self._request("POST", f"/user/var{uri}", REQUEST_TIMEOUT, daten)
        if "<success" not in antwort:
            raise ETAApiError(f"Zeitfenster {uri} wurde abgelehnt")

    async def async_set_value(self, uri: str, raw_value: str) -> None:
        """Setzt eine Variable auf einen Rohwert.

        Die Anlage erwartet laut Dokumentation (Abschnitt 4.2) den
        unskalierten Rohwert als Formularfeld - also genau die Zahl, die
        /user/varinfo unter validValues zu einem Zustand nennt.
        """
        antwort = await self._request(
            "POST", f"/user/var{uri}", REQUEST_TIMEOUT, {"value": raw_value}
        )
        if "<success" not in antwort:
            raise ETAAntwortError(
                f"Setzen von {uri} auf {raw_value} wurde abgelehnt{_grund_der_ablehnung(antwort)}"
            )

    async def async_create_varset(self, name: str, uris: list[str]) -> None:
        """Legt einen Variablensatz an und füllt ihn.

        Darüber lassen sich anschließend alle Werte mit einer einzigen
        Anfrage lesen.
        """
        await self._request("PUT", f"/user/vars/{name}", REQUEST_TIMEOUT)
        for uri in uris:
            await self._request("PUT", f"/user/vars/{name}{uri}", REQUEST_TIMEOUT)

    async def async_delete_varset(self, name: str) -> None:
        """Räumt einen Variablensatz wieder ab."""
        try:
            await self._request("DELETE", f"/user/vars/{name}", REQUEST_TIMEOUT)
        except ETAApiError as err:
            _LOGGER.debug("ETA: Variablensatz %s nicht entfernt: %s", name, err)

    async def async_get_varset(self, name: str) -> dict[str, ETAValue]:
        """Liest alle Werte eines Variablensatzes auf einmal.

        Der Schlüssel ist die URI der Variable, so wie die Anlage sie im
        Attribut uri zurückmeldet.
        """
        xml_text = await self._get_text(f"/user/vars/{name}", MENU_TIMEOUT)
        parsed = await self._parse_xml(xml_text)

        root = next(iter(parsed.values()), None)
        if not isinstance(root, dict):
            raise ETAApiError("Antwort enthält kein <vars>-Element")
        vars_node = root.get("vars")
        if not isinstance(vars_node, dict):
            raise ETAApiError("Antwort enthält kein <vars>-Element")

        werte: dict[str, ETAValue] = {}
        for variable in _as_list(vars_node.get("variable")):
            if not isinstance(variable, dict):
                continue
            uri = variable.get("@uri", "")
            if uri:
                werte[_normalisierte_uri(uri)] = _parse_value_node(variable, uri)
        return werte

    async def async_test_connection(self) -> bool:
        """Prüft, ob die Anlage erreichbar ist und Webservices aktiv sind."""
        try:
            await self._get_text("/user/menu", MENU_TIMEOUT)
            return True
        except ETAApiError:
            return False

    async def async_get_menu(self) -> dict[str, Any]:
        """Lädt den kompletten Menübaum der Anlage."""
        xml_text = await self._get_text("/user/menu", MENU_TIMEOUT)
        return await self._parse_xml(xml_text)

    async def async_get_value(self, uri: str) -> ETAValue:
        """Liest einen einzelnen Messwert."""
        xml_text = await self._get_text(f"/user/var{uri}", REQUEST_TIMEOUT)
        parsed = await self._parse_xml(xml_text)

        root = next(iter(parsed.values()), None)
        if not isinstance(root, dict) or "value" not in root:
            raise ETAApiError("Antwort enthält kein <value>-Element")

        return _parse_value_node(root["value"], uri)

    async def async_get_rohwert(self, uri: str) -> dict[str, str]:
        """Ein Messwert mit allen Angaben, so wie die Anlage ihn schickt.

        text ist die Anzeige, roh die Zahl dahinter. einheit, faktor,
        stellen und offset fehlen, wenn sie nichts aussagen. So lässt sich
        die Antwort der Anlage später genau nachstellen, siehe auslesen.py.
        """
        parsed = await self._parse_xml(await self._get_text(f"/user/var{uri}", REQUEST_TIMEOUT))
        root = next(iter(parsed.values()), None)
        knoten = root.get("value") if isinstance(root, dict) else None
        if not isinstance(knoten, dict):
            raise ETAAntwortError(f"Antwort zu {uri} enthält kein <value>-Element")
        angaben = {
            "text": knoten.get("@strValue") or "",
            "roh": (knoten.get("#text") or "").strip(),
            "einheit": knoten.get("@unit") or "",
            "faktor": knoten.get("@scaleFactor") or "",
            "stellen": knoten.get("@decPlaces") or "",
            "offset": knoten.get("@advTextOffset") or "",
        }
        ohne_aussage = {"faktor": "1", "stellen": "0", "offset": "0"}
        return {
            name: wert
            for name, wert in angaben.items()
            if name in ("text", "roh") or wert not in ("", ohne_aussage.get(name))
        }

    async def async_get_values(self, uris: dict[str, str]) -> dict[str, ETAValue]:
        """Liest mehrere Messwerte parallel.

        Höchstens MAX_PARALLEL_REQUESTS auf einmal, siehe _request.
        """

        async def fetch(key: str, uri: str) -> tuple[str, ETAValue | None]:
            """Liest einen Wert; ein Fehlschlag ergibt None.

            Die Ausnahmebehandlung ist bewusst breit, damit ein einzelner
            Messwert den Abfragezyklus nicht scheitern lässt.
            """
            try:
                return key, await self.async_get_value(uri)
            except Exception as err:
                _LOGGER.debug("ETA: '%s' (%s) fehlgeschlagen: %s", key, uri, err)
                return key, None

        results = await asyncio.gather(
            *(fetch(key, uri) for key, uri in uris.items())
        )
        return {key: value for key, value in results if value is not None}


def _as_list(node: Any) -> list:
    """Macht aus einem einzelnen Knoten oder einer Liste immer eine Liste."""
    if node is None:
        return []
    if isinstance(node, list):
        return node
    return [node]


def _normalisierte_uri(uri: str) -> str:
    """Bringt eine URI auf die Form, die auch im Menübaum steht.

    Der Menübaum liefert "/120/10101/0/11109/0", ein Variablensatz
    dieselbe Adresse ohne führenden Schrägstrich.
    """
    return uri if uri.startswith("/") else f"/{uri}"


def _ganzzahl(node: dict, schluessel: str) -> int | None:
    try:
        return int(node[schluessel])
    except (KeyError, TypeError, ValueError):
        return None


def _zahl(knoten) -> float | None:
    """Eine Zahl aus einem Attribut oder einem Element wie <min>-200.0</min>."""
    if isinstance(knoten, dict):
        knoten = knoten.get("#text")
    try:
        return float(str(knoten).strip())
    except (TypeError, ValueError):
        return None


def _zeitfenster_grenzen(werte) -> dict[str, Any] | None:
    """Was /user/varinfo über ein Zeitfenster sagt.

    Ob es eine Temperatur trägt (ein <value> neben <begin> und <end>) und in
    welchen Grenzen, alles als Rohwert. An der Testanlage: 0 bis 800 bei
    Skalierung 10, ab Werk 210.
    """
    if not isinstance(werte, dict):
        return None
    untere, vorgabe, obere = (werte.get(name) for name in ("min", "def", "max"))
    if not all(isinstance(knoten, dict) and "begin" in knoten for knoten in (untere, obere)):
        return None
    mit_wert = "value" in untere
    return {
        "mit_wert": mit_wert,
        "min_roh": _zahl(untere.get("value")) if mit_wert else None,
        "max_roh": _zahl(obere.get("value")) if mit_wert else None,
        "vorgabe_roh": (
            _zahl(vorgabe.get("value")) if mit_wert and isinstance(vorgabe, dict) else None
        ),
    }


WAERMEZAEHLER = ("/14877/0/2287", "/14877/0/12350", "/14877/0/12769")
"""Leistung und Ertrag der Wärmemessung eines Kessels, siehe _ohne_messwert."""


def _ohne_messwert(text: str, uri: str) -> bool:
    """Zeigt die Anlage statt eines Werts nur Striche oder "xxx"?

    Mit Strichen meldet sie einen Fühler mit Unterbrechung oder Kurzschluss
    und einen Wert, den gerade niemand liefert (etwa einen Raumfühler über
    eine Schnittstelle), mit "xxx" etwas, das es an ihr nicht gibt. Der
    Rohwert daneben ist dann ein alter oder erfundener Wert - bei einem
    abgerissenen Pufferfühler etwa 60,0 °C, sonst oft 0.

    Nur Leistung und Ertrag der Wärmemessung gelten trotz "xxx": An einer
    gemeldeten Anlage war die Leistung dahinter genau Durchfluss mal
    Spreizung. Hat der Kessel gar keine Wärmemessung, zeigt auch ihre
    Energie "xxx", siehe ETADataUpdateCoordinator._ohne_waermemessung.
    """
    if text.strip().casefold() == "xxx":
        return not uri.endswith(WAERMEZAEHLER)
    return set(text) - set(" ,.") == {"-"}


def _parse_value_node(node: Any, uri: str = "") -> ETAValue:
    """Wandelt einen <value>-Knoten in einen ETAValue um.

    Aufbau laut ETAtouch-Dokumentation (Abschnitt 4.1):

        <value uri="..." strValue="Off" unit="" decPlaces="0"
               scaleFactor="1" advTextOffset="1802">1802</value>

    Der Rohwert steht im Element selbst, nicht in einem Attribut. Bei
    Textvariablen ist er nur eine interne Kennzahl; erkennbar sind sie an
    einem advTextOffset ungleich null, der lesbare Zustand steht in
    strValue.
    """
    if not isinstance(node, dict):
        return ETAValue(None, str(node), "", True)

    roh = node.get("#text")
    if roh is None:
        roh = node.get("@value")
    text = node.get("@strValue") or ""
    einheit = node.get("@unit", "") or ""
    dec_places = _ganzzahl(node, "@decPlaces")
    text_offset = _ganzzahl(node, "@advTextOffset")

    if not text_offset and _ohne_messwert(text, uri):
        return ETAValue(None, text, einheit, False, dec_places)

    zahl = None
    if roh is not None and str(roh).strip():
        try:
            skalierung = float(node.get("@scaleFactor", 1) or 1) or 1.0
            zahl = float(roh) / skalierung
        except (TypeError, ValueError):
            zahl = None

    ist_text = bool(text_offset) or zahl is None
    if ist_text:
        return ETAValue(zahl, text, "", True, dec_places)
    return ETAValue(zahl, text, einheit, False, dec_places)
