"""Gemeinsame Test-Hilfsmittel.

Die Tests laufen gegen ein echtes Home Assistant, aber ohne laufende
Instanz: `hass`, `ConfigEntry` und die aiohttp-Session werden durch schlanke
Attrappen ersetzt, die genau die Teile der API nachbilden, die die
Integration benutzt. Die ETA-Anlage wird durch eine Attrappe ersetzt, die
denselben Menübaum und dieselben Messwert-Antworten liefert wie echte
Hardware.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import callback

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components"))

FIXTURES = Path(__file__).parent / "fixtures"
UEBERSETZUNGEN = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "eta_heating_ws"
    / "translations"
)


def entity_name(entity) -> str:
    """Ein eindeutiger Name je Sensor, unter dem die Tests ihn nachschlagen.

    Es ist der volle deutsche Name, wie er bis 0.32 hieß, etwa "Heizkreis 2
    Vorlauftemperatur". Seither steht jedes Teil als eigenes Gerät da, und
    der Name trägt das Teil nicht mehr - "Vorlauftemperatur" gäbe es dann
    an jedem Heizkreis. Siehe fixtures/namen_bis_0_32.json. Ein frei
    gewählter Wert trägt seinen Namen selbst, siehe weitere_werte.py. Was
    nach 0.32 dazukam, heißt wie in de.json.
    """
    import json

    if entity.translation_key is None:
        return entity._attr_name
    namen = json.loads((FIXTURES / "namen_bis_0_32.json").read_text(encoding="utf-8"))
    if entity.translation_key in namen["sensor"]:
        return namen["sensor"][entity.translation_key]
    neu = json.loads((UEBERSETZUNGEN / "de.json").read_text(encoding="utf-8"))
    return neu["entity"]["sensor"][entity.translation_key]["name"]


BLOECKE_AB_WERK = {
    "kessel": ("10391", "Kessel"),
    "sys": ("10241", "Sys"),
    "lager": ("10201", "Lager"),
    "solar": ("10221", "Solar"),
    "pvm": ("10961", "PVM"),
    "partikelabscheider": ("10571", "Part.-Absch."),
    "brennwert": ("10851", "Brennwert-WT"),
    "brenner": ("10281", "Brenner"),
    "fremdwaerme": ("10291", "F.Wärme"),
    **{f"fernleitung{n if n > 1 else ''}": (f"1033{n}", f"Fernl {n}" if n > 1 else "Fernl") for n in range(1, 9)},
    "twin": ("10401", "Twin"),
    **{f"hk{n}": (f"1010{n}", "HK" if n == 1 else f"HK{n}") for n in range(1, 9)},
    **{
        f"{teil}{n if n > 1 else ''}": (f"{gruppe}{n}", name if n == 1 else f"{name} {n}")
        for teil, gruppe, name in (("puffer", "1060", "PufferFlex"), ("fwm", "1053", "FWM"))
        for n in range(1, 9)
    },
}
"""Je Teil die Nummer und der Name, den sein Funktionsblock ab Werk hat."""


def menue_mit_teilen(teile, namen=None) -> dict:
    """Ein gelesener Menübaum, der nur die Funktionsblöcke dieser Teile führt.

    namen sind abweichende Blocknamen je Rolle, wie sie eine Einrichtung
    speichert.
    """
    from eta_heating_ws.bloecke import rolle

    return {
        "eta": {
            "menu": {
                "fub": [
                    {"@uri": f"/120/{nummer}", "@name": (namen or {}).get(rolle(teil)) or name}
                    for teil, (nummer, name) in BLOECKE_AB_WERK.items()
                    if teil in teile
                ]
            }
        }
    }


def namen_wie_im_dialog(menu: str, komponenten) -> dict[str, str]:
    """Die Blocknamen je Rolle, die der Dialog zu diesem Menübaum für die Komponenten speichert."""
    import xmltodict

    from eta_heating_ws.bloecke import bloecke_im_menue, einrichtung, vorschlagen

    bloecke = bloecke_im_menue(xmltodict.parse(menu))
    zuordnung = {
        uri: teil
        for uri, teil in vorschlagen(bloecke).items()
        if teil == "sys" or teil in komponenten
    }
    return einrichtung(bloecke, zuordnung)[1]


def unveraendert_abgeschickt(formular) -> dict:
    """Was Home Assistant schickt, wenn jemand ein Formular nur bestätigt - auch mit eingeklappten Bereichen."""
    from homeassistant.data_entry_flow import section

    def vorbelegt(schema) -> dict:
        eingabe = {}
        for feld, wahl in schema.schema.items():
            vorschlag = (feld.description or {}).get("suggested_value")
            if isinstance(wahl, section):
                eingabe[str(feld)] = vorbelegt(wahl.schema)
            elif vorschlag is not None:
                eingabe[str(feld)] = vorschlag
        return eingabe

    return formular["data_schema"](vorbelegt(formular["data_schema"]))


def ohne_version(adresse: str) -> str:
    """Adresse einer Karte ohne den Versionsanhang ?v=..."""
    return adresse.split("?", 1)[0]


RESPONSE_LATENCY = 0.01


def load_menu() -> str:
    """Menübaum einer echten Anlage (Kessel + Puffer + HK1 + FWM)."""
    return (FIXTURES / "menu.xml").read_text(encoding="utf-8")


def ohne_objekt(menu: str, *uris: str) -> str:
    """Entfernt Objekte samt Unterbaum - so, als hätte die Anlage sie nicht.

    Nur umbenennen genügt nicht: Messwerte findet die Integration notfalls
    auch über die Kennung am Ende ihrer URI.
    """
    import xml.etree.ElementTree as ET

    namensraum = "http://www.eta.co.at/rest/v1"
    ET.register_namespace("", namensraum)
    wurzel = ET.fromstring(menu)
    for eltern in wurzel.iter():
        for kind in list(eltern):
            if kind.get("uri") in uris:
                eltern.remove(kind)
    return ET.tostring(wurzel, encoding="unicode")


def var_xml(
    value=None,
    str_value=None,
    unit="",
    scale="1",
    dec_places="1",
    text_offset="0",
) -> str:
    """Baut eine Antwort, wie sie /user/var{uri} liefert.

    Aufbau exakt wie in der ETAtouch-Dokumentation, Abschnitt 4.1: Der
    Rohwert steht im Element selbst, nicht in einem Attribut, und
    Textvariablen sind an einem advTextOffset ungleich null zu erkennen.
    """
    attrs = (
        f'uri="/user/var/1/2/3/4/5" strValue="{str_value or ""}" '
        f'unit="{unit}" decPlaces="{dec_places}" scaleFactor="{scale}" '
        f'advTextOffset="{text_offset}"'
    )
    roh = "" if value is None else value
    return f'<eta version="1.0"><value {attrs}>{roh}</value></eta>'


class FakeResponse:
    def __init__(self, text: str, status: int = 200) -> None:
        self._text = text
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self) -> str:
        await asyncio.sleep(RESPONSE_LATENCY)
        return self._text


class FakeSession:
    """Antwortet wie die Webservices einer ETA-Anlage.

    Zählt außerdem mit, wie viele Abfragen gestellt wurden und wie viele
    davon gleichzeitig liefen - damit lässt sich die Parallelisierung prüfen.
    """

    LEERE_FEHLER = (
        '<eta version="1.0"><errors uri="/user/errors">'
        '<fub uri="/264/10891" name="Kessel"/></errors></eta>'
    )

    def __init__(self, menu: str) -> None:
        self.menu = menu
        self.count = 0
        self.peak_parallel = 0
        self._inflight = 0
        self.fail_uris: set[str] = set()
        self.varsets: dict[str, list[str]] = {}
        self.varset_unterstuetzt = True
        self.errors_xml = self.LEERE_FEHLER
        self.varinfo_unterstuetzt = True
        self.ohne_einheit: set[str] = set()
        """Diese URIs melden in /user/varinfo keine Einheit - wie Werte eines nicht eingerichteten Teils."""
        self.texte: dict[str, str] = {}
        """Diese URIs melden in /user/var genau diesen Text, etwa "xxx" für etwas nicht Eingerichtetes."""
        self.varinfos: dict[str, str] = {}
        """Diese URIs melden in /user/varinfo genau diese Antwort, etwa als beschreibbar."""
        self.werte: dict[str, dict] = {}
        """Diese URIs melden in /user/var genau diesen Wert, angegeben wie für var_xml - etwa mit einer anderen Einheit."""
        self.schreiben_erlaubt = True
        self.gesetzte_werte: list[tuple[str, str]] = []
        self.geschrieben: dict[str, str] = {}
        self.nur_lesen = False
        """Meldet die Anlage gar nichts als beschreibbar?"""
        self.schreibbar = True
        self.lager_schreibbar = True
        """Meldet die Anlage "Maximaler Vorrat" als beschreibbar? So antwortet eine echte Anlage."""
        self.volumen_schreibbar = True
        """Meldet die Anlage das Gesamtvolumen des PufferFlex als beschreibbar? So antwortet eine echte Anlage."""
        self.vorrat_schreibbar = False
        """Meldet die Anlage "Vorrat" als beschreibbar, in kg? So antwortet eine echte Anlage.

        Hier ab Werk aus, damit die übrigen Tests ihren Vorrat behalten.
        """
        self.kessel_zustand = "Heizen"
        self.asche_roh = "2370"
        self.zeitfenster: dict[str, tuple[int, int, int | None]] = {}
        """Zeitfenster der Attrappe: URI -> (Beginn, Ende, Rohwert der Temperatur oder None)."""
        self.zeitfenster_schreibbar = True
        self.zeitfenster_typ = "TIMESLOT"
        self.absenkwerte: dict[str, int] = {}
        """Wert außerhalb der Zeitfenster je Tag: URI -> Rohwert (160 = 16,0 °C)."""
        self.absenkwerte_schreibbar = True
        self.gesetzte_zeitfenster: list[tuple[str, dict]] = []
        self.traege = False
        """Wenn True, meldet die Anlage geschriebene Werte noch nicht zurück.

        Echte Anlagen übernehmen einen Schaltbefehl nicht sofort in ihre
        Antworten. Genau in dieser Lücke sprang der Schalter im Dashboard
        auf den alten Zustand zurück.
        """

    def _ausfall_pruefen(self, url: str) -> None:
        """Simuliert Netzwerkfehler - für jeden Endpunkt gleichermaßen."""
        for fragment in self.fail_uris:
            if fragment in url:
                raise ConnectionError(f"simulierter Netzwerkfehler für {url}")

    def request(self, methode: str, url: str, data=None, timeout=None):
        """Bildet aiohttp.ClientSession.request nach.

        Alle Anfragen der Integration laufen hier durch, deshalb wird nur
        an dieser Stelle gezählt - sonst käme je nach Endpunkt eine
        andere Zahl heraus.
        """
        self.count += 1
        self._ausfall_pruefen(url)
        if methode == "POST":
            return self._wert_setzen(url, data or {})
        if methode in ("PUT", "DELETE"):
            return self._varset_aendern(methode, url)
        return self.get(url, timeout)

    def _wert_setzen(self, url: str, daten: dict):
        """Nimmt einen gesetzten Rohwert entgegen und merkt ihn sich."""
        uri = url.split("/user/var", 1)[1]
        if not self.schreiben_erlaubt:
            return FakeResponse("", status=403)
        if uri in self.zeitfenster:
            return self._zeitfenster_setzen(uri, daten)
        if uri in self.absenkwerte:
            self.gesetzte_werte.append((uri, daten.get("value")))
            self.absenkwerte[uri] = int(daten["value"])
            return self._tracked(f'<eta version="1.0"><success uri="{uri}"/></eta>')
        wert = daten.get("value")
        self.gesetzte_werte.append((uri, wert))
        self._merken(uri, wert)
        return self._tracked(f'<eta version="1.0"><success uri="{uri}"/></eta>')

    def _zeitfenster_setzen(self, uri: str, daten: dict):
        """Nimmt Beginn, Ende und - falls das Fenster eine hat - die Temperatur entgegen."""
        self.gesetzte_zeitfenster.append((uri, dict(daten)))
        _, _, wert = self.zeitfenster[uri]
        neu_wert = int(daten["value"]) if wert is not None and "value" in daten else wert
        self.zeitfenster[uri] = (int(daten["begin"]), int(daten["end"]), neu_wert)
        return self._tracked(f'<eta version="1.0"><success uri="{uri}"/></eta>')

    def zeitfenster_text(self, uri: str) -> str:
        """So meldet die Testanlage ein Zeitfenster: "05:30 - 22:30 20,0"."""
        beginn, ende, wert = self.zeitfenster[uri]
        text = f"{beginn // 4:02d}:{beginn % 4 * 15:02d} - {ende // 4:02d}:{ende % 4 * 15:02d}"
        if wert is not None:
            text += f" {wert / 10:.1f}".replace(".", ",")
        return text

    def _gemeldet(self, uri: str, vorgabe: str) -> str:
        """Der Rohwert, den die Anlage gerade herausgibt.

        Eine träge Anlage meldet noch den Zustand von vor dem Schaltbefehl.
        """
        if self.traege:
            return vorgabe
        return self.geschrieben.get(uri.split("/user/var", 1)[-1], vorgabe)

    def _merken(self, uri: str, wert: str) -> None:
        """Behält geschriebene Werte - und schaltet Modustasten gegenseitig ab.

        Auto, Heizen und Absenken verhalten sich an der Anlage wie
        Radioknöpfe: Wird eine auf "Ein" gesetzt, fallen die anderen
        beiden auf "Aus".
        """
        self.geschrieben[uri] = wert
        bis_tasten = ("/12218", "/12231")
        if wert == "950" and uri.endswith(bis_tasten):
            stamm, eigene = uri.rsplit("/", 1)
            for andere in bis_tasten:
                if andere != f"/{eigene}":
                    self.geschrieben[stamm + andere] = "949"
        modus_tasten = ("/12125", "/12126", "/12230")
        if wert == "950" and uri.endswith(modus_tasten):
            stamm = uri.rsplit("/", 1)[0]
            for andere in modus_tasten:
                if not uri.endswith(andere):
                    self.geschrieben[stamm + andere] = "949"

    def _varset_aendern(self, methode: str, url: str):
        pfad = url.split("/user/vars/", 1)[1]
        name, _, uri = pfad.partition("/")
        if methode == "PUT":
            if uri:
                self.varsets.setdefault(name, []).append(f"/{uri}")
            else:
                self.varsets[name] = []
        else:
            self.varsets.pop(name, None)
        return self._tracked('<eta version="1.0"><success uri="/u"/></eta>')

    def get(self, url: str, timeout=None):
        self._ausfall_pruefen(url)
        if "/user/vars/" in url:
            return self._varset_lesen(url)
        if "/user/varinfo" in url:
            return self._varinfo(url)
        if url.endswith("/user/errors"):
            return self._tracked(self.errors_xml)
        if url.endswith("/user/api"):
            return self._tracked(
                '<eta version="1.0"><api version="1.2"/></eta>'
            )
        if "/user/menu" in url:
            return self._tracked(self.menu)
        return self._tracked(var_xml(**self._wert_fuer(url)))

    def _wert_fuer(self, uri: str) -> dict:
        """Der Messwert, den die Anlage zu dieser URI liefert.

        Wird für Einzelabfrage und Variablensatz benutzt, damit beide
        Wege dieselben Werte liefern. Geschriebene Werte gehen vor.
        """
        pfad = uri.split("/user/var", 1)[-1]
        if pfad in self.werte:
            return self.werte[pfad]
        if pfad in self.texte:
            return {"value": "1044", "str_value": self.texte[pfad], "text_offset": "1040"}
        if pfad in self.zeitfenster:
            einheit = "°C" if self.zeitfenster[pfad][2] is not None else ""
            return {"value": "0", "str_value": self.zeitfenster_text(pfad), "unit": einheit, "scale": "10"}
        if pfad in self.absenkwerte:
            roh = self.absenkwerte[pfad]
            text = f"{roh / 10:.1f}".replace(".", ",")
            return {"value": str(roh), "str_value": text, "unit": "°C", "scale": "10"}
        if "12013" in uri:
            return {"value": self.asche_roh, "str_value": "x", "unit": "kg", "scale": "100"}
        if uri.endswith("/12112"):
            roh = self.geschrieben.get(uri.split("/user/var", 1)[-1], "1802")
            return {
                "value": roh,
                "str_value": "Ein" if roh == "1803" else "Aus",
                "text_offset": "1802",
            }
        if "12120" in uri:
            return {"value": "1000", "str_value": "1000", "unit": "kg"}
        if uri.endswith("/12015") and self.vorrat_schreibbar:
            roh = self._gemeldet(uri, "32000")
            return {"value": roh, "str_value": str(int(roh) // 10), "unit": "kg", "scale": "10"}
        if uri.endswith("/12790"):
            roh = self._gemeldet(uri, "64000")
            return {"value": roh, "str_value": str(int(roh) // 10), "unit": "kg", "scale": "10"}
        if uri.endswith(("/12125", "/12126", "/12230", "/12218", "/12231")):
            vorgabe = "950" if uri.endswith("/12126") else "949"
            roh = self._gemeldet(uri, vorgabe)
            return {
                "value": roh,
                "str_value": "Ein" if roh == "950" else "Aus",
                "text_offset": "950",
            }
        if "12080" in uri:
            roh = self._gemeldet(uri, "950")
            return {
                "value": roh,
                "str_value": "Heizbetrieb" if roh == "950" else "Aus",
                "text_offset": "950",
            }
        if "2001" in uri:
            return {"value": "951", "str_value": "Ein", "text_offset": "950"}
        if "12000" in uri:
            return {"value": "1803", "str_value": self.kessel_zustand, "text_offset": "1802"}
        if "12423" in uri:
            return {"value": "2059", "str_value": "Bereit", "text_offset": "2057"}
        if uri.endswith("/12499"):
            return {"value": "825", "str_value": "825", "unit": "l"}
        if uri.endswith("/13520"):
            roh = self._gemeldet(uri, "1200")
            return {"value": roh, "str_value": roh, "unit": "l"}
        if uri.endswith("/12113/0/1109"):
            roh = self.geschrieben.get(uri.split("/user/var", 1)[-1], "1803")
            return {
                "value": roh,
                "str_value": "Ein" if roh == "1803" else "Aus",
                "text_offset": "1802",
            }
        pfad = uri.split("/user/var", 1)[-1]
        if pfad.endswith(("/13046", "/12127", "/13168", "/12634")):
            return self._raumwert(pfad)
        return {"value": "555", "str_value": "55,5", "unit": "°C", "scale": "10"}

    def _raumwert(self, pfad: str) -> dict:
        """Externe Schnittstelle eines Heizkreises, wie an der Testanlage beobachtet.

        "Raum" zeigt "---", bis ein Raumwert geschrieben wurde, und dann
        genau diesen. "Raum Soll" steht ab Werk auf 21,0 °C, die
        Zeitüberwachung auf 60 Sekunden.
        """
        stamm = pfad.rsplit("/", 1)[0]
        if pfad.endswith("/12634"):
            geschrieben = self.geschrieben.get(f"{stamm}/13046")
            if geschrieben is None:
                return {"value": "210", "str_value": "---", "unit": "", "scale": "10"}
            return {"value": geschrieben, "str_value": geschrieben, "unit": "°C", "scale": "10"}
        if pfad.endswith("/13168"):
            roh = self.geschrieben.get(pfad, "60")
            return {"value": roh, "str_value": roh, "unit": "s"}
        vorgabe = "210" if pfad.endswith("/12127") else "0"
        roh = self.geschrieben.get(pfad, vorgabe)
        return {"value": roh, "str_value": roh, "unit": "°C", "scale": "10"}

    def _varset_lesen(self, url: str):
        name = url.split("/user/vars/", 1)[1]
        if not self.varset_unterstuetzt or name not in self.varsets:
            return FakeResponse("", status=404)
        eintraege = ""
        for uri in self.varsets[name]:
            w = self._wert_fuer(uri)
            eintraege += (
                f'<variable uri="{uri.lstrip("/")}" '
                f'strValue="{w.get("str_value", "")}" unit="{w.get("unit", "")}" '
                f'decPlaces="1" scaleFactor="{w.get("scale", "1")}" '
                f'advTextOffset="{w.get("text_offset", "0")}">'
                f'{w.get("value", "")}</variable>'
            )
        return self._tracked(
            f'<eta version="1.0"><vars uri="/user/vars/{name}">'
            f"{eintraege}</vars></eta>"
        )

    def _varinfo(self, url: str):
        """Nur echte Schalt-URIs melden sich als beschreibbar.

        Sonst würde jeder Messwert wie ein Schalter aussehen, und die
        Tests könnten nicht zeigen, dass die Prüfung tatsächlich greift.
        """
        if not self.varinfo_unterstuetzt:
            return FakeResponse("", status=404)
        pfad = url.split("/user/varinfo", 1)[-1]
        if pfad in self.varinfos:
            return self._tracked(self.varinfos[pfad])
        if pfad in self.zeitfenster:
            return self._tracked(self._zeitfenster_varinfo(pfad))
        if pfad in self.absenkwerte:
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" '
                'name="Wert außerhalb der Zeitfenster" unit="°C" decPlaces="1" '
                'fullName="Heizkreis > Heizzeiten > Montag > Wert außerhalb der Zeitfenster" '
                f'scaleFactor="10" advTextOffset="0" isWritable="{1 if self.absenkwerte_schreibbar else 0}">'
                '<type>DEFAULT</type><validValues><min strValue="0,0" unit="°C">0.0</min>'
                '<def strValue="16,0" unit="°C">160.0</def><max strValue="80,0" unit="°C">800.0</max>'
                "</validValues></variable></varInfo></eta>"
            )
        if url.endswith("/12790"):
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable advTextOffset="0" unit="kg" '
                'fullName="Vorrat > Maximaler Vorrat" '
                f'isWritable="{1 if self.lager_schreibbar else 0}" decPlaces="0" uri="/u" '
                'scaleFactor="10" name="Maximaler Vorrat"><type>DEFAULT</type><validValues>'
                '<min unit="kg" strValue="0">0</min><def unit="kg" strValue="0">0</def>'
                '<max unit="kg" strValue="100000">1000000</max>'
                "</validValues></variable></varInfo></eta>"
            )
        if url.endswith("/13520"):
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable name="Gesamtvolumen" decPlaces="0" '
                'uri="/u" unit="l" scaleFactor="1" '
                f'isWritable="{1 if self.volumen_schreibbar else 0}" advTextOffset="0" '
                'fullName="Einstellungen &gt; Gesamtvolumen"><type>DEFAULT</type><validValues>'
                '<min strValue="50" unit="l">50</min><def strValue="1000" unit="l">1000</def>'
                '<max strValue="500000" unit="l">500000</max>'
                "</validValues></variable></varInfo></eta>"
            )
        if url.endswith("/12015") and self.vorrat_schreibbar:
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable advTextOffset="0" unit="kg" '
                'fullName="Vorrat" isWritable="1" decPlaces="0" uri="/u" '
                'scaleFactor="10" name="Vorrat"><type>DEFAULT</type><validValues>'
                '<min unit="kg" strValue="-100000">-1000000</min><def unit="kg" strValue="0">0</def>'
                '<max unit="kg" strValue="100000">1000000</max>'
                "</validValues></variable></varInfo></eta>"
            )
        if url.endswith("/12000"):
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" '
                'name="Kessel-Zustand detailliert" fullName="Kessel > Kessel-Zustand detailliert" '
                'unit="" decPlaces="0" scaleFactor="1" advTextOffset="2000" isWritable="0">'
                "<type>TEXT</type><validValues>"
                '<value strValue="Ausgeschaltet">2000</value>'
                '<value strValue="Heizen">2006</value>'
                '<value strValue="Glutabbrand">2007</value>'
                "</validValues></variable></varInfo></eta>"
            )
        if url.endswith("/12112"):
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" '
                'name="Entaschentaste" fullName="Sonstiges > Entaschentaste" '
                'unit="" decPlaces="0" scaleFactor="1" advTextOffset="1802" '
                f'isWritable="{1 if self.schreibbar else 0}">'
                "<type>TEXT</type><validValues>"
                '<value strValue="Aus">1802</value>'
                '<value strValue="Ein">1803</value>'
                "</validValues></variable></varInfo></eta>"
            )
        if url.endswith("/12113/0/1109"):
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" '
                'name="Schaltzustand" fullName="Heizkreis > Heizzeiten > Schaltzustand" '
                'unit="" decPlaces="0" scaleFactor="1" advTextOffset="1802" isWritable="0">'
                "<type>TEXT</type><validValues>"
                '<value strValue="Aus">1802</value>'
                '<value strValue="Ein">1803</value>'
                "</validValues></variable></varInfo></eta>"
            )
        for ende, (skala, untere, obere) in {
            "/13046": ("10", "-200.0", "500.0"),
            "/12127": ("10", "0.0", "800.0"),
            "/13168": ("1", "0", "3600"),
        }.items():
            if url.endswith(ende):
                return self._tracked(
                    '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" '
                    f'name="Wert" fullName="x" unit="" decPlaces="1" scaleFactor="{skala}" '
                    f'advTextOffset="0" isWritable="{1 if self.schreibbar else 0}">'
                    "<type>DEFAULT</type><validValues>"
                    f'<min strValue="x" unit="">{untere}</min>'
                    f'<max strValue="x" unit="">{obere}</max>'
                    "</validValues></variable></varInfo></eta>"
                )
        if not any(t in url for t in ("12080", "12125", "12126", "12230", "12218", "12231")):
            einheit = "" if pfad in self.ohne_einheit else "°C"
            return self._tracked(
                '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" '
                f'name="Messwert" fullName="x" unit="{einheit}" decPlaces="1" '
                'scaleFactor="10" advTextOffset="0" isWritable="0">'
                "<type>DEFAULT</type></variable></varInfo></eta>"
            )
        return self._tracked(
            '<eta version="1.0"><varInfo uri="/u">'
            '<variable uri="/u" name="Anforderung" fullName="HK > Anforderung" '
            'unit="" decPlaces="0" scaleFactor="1" advTextOffset="950" '
            f'isWritable="{1 if self.schreibbar else 0}">'
            "<type>TEXT</type><validValues>"
            '<value strValue="Aus">949</value>'
            f'<value strValue="{"Ein" if "12080" not in url else "Heizbetrieb"}">950</value>'
            "</validValues></variable></varInfo></eta>"
        )

    def _zeitfenster_varinfo(self, pfad: str) -> str:
        """Wie an der Testanlage: TIMESLOT, mit Temperatur 0 bis 80 °C, ab Werk 00:00 - 24:00 21,0."""
        mit_wert = self.zeitfenster[pfad][2] is not None
        einheit = "°C" if mit_wert else ""

        def grenze(name, beginn, ende, wert):
            inhalt = f"<begin>{beginn}</begin><end>{ende}</end>"
            if mit_wert:
                inhalt += f"<value>{wert}</value>"
            return f'<{name} strValue="x" unit="{einheit}">{inhalt}</{name}>'

        return (
            '<eta version="1.0"><varInfo uri="/u"><variable uri="/u" name="Zeitfenster 1" '
            f'fullName="Heizkreis > Heizzeiten > Montag > Zeitfenster 1" unit="{einheit}" '
            'decPlaces="1" scaleFactor="10" advTextOffset="0" '
            f'isWritable="{1 if self.zeitfenster_schreibbar else 0}"><type>{self.zeitfenster_typ}</type>'
            f"<validValues>{grenze('min', 0, 0, 0)}{grenze('def', 0, 96, 210)}"
            f"{grenze('max', 96, 96, 800)}</validValues></variable></varInfo></eta>"
        )

    def _tracked(self, text: str):
        session = self
        if self.nur_lesen:
            text = text.replace('isWritable="1"', 'isWritable="0"')

        class Tracked(FakeResponse):
            async def __aenter__(self):
                session._inflight += 1
                session.peak_parallel = max(
                    session.peak_parallel, session._inflight
                )
                return await super().__aenter__()

            async def __aexit__(self, *exc):
                session._inflight -= 1
                return False

        return Tracked(text)


class FakeConfigEntry:
    """Nachbildung der ConfigEntry-Teile, die die Integration benutzt."""

    def __init__(self, data: dict, options: dict | None = None) -> None:
        from homeassistant.config_entries import ConfigEntryState
        from homeassistant.util import dt as dt_util

        self.state = ConfigEntryState.SETUP_IN_PROGRESS
        self.pref_disable_polling = False
        self.data = data
        self.options = options or {}
        self.entry_id = "testeintrag"
        self.title = "ETA Heizung"
        self.unique_id = "192.0.2.1:8080"
        self.created_at = dt_util.utcnow()
        self.runtime_data = None
        self._unload_callbacks: list = []
        self._bei_zustand: list = []

    def add_update_listener(self, listener):
        return lambda: None

    def async_on_state_change(self, funktion):
        self._bei_zustand.append(funktion)
        return lambda: self._bei_zustand.remove(funktion)

    def zustand_setzen(self, zustand) -> None:
        """Wechselt den Zustand der Einrichtung und meldet es, wie Home Assistant."""
        self.state = zustand
        for funktion in self._bei_zustand:
            funktion()

    def async_create_task(self, hass, ziel, name=None, eager_start=True):
        return hass.loop.create_task(ziel)

    def async_on_unload(self, callback):
        self._unload_callbacks.append(callback)

    def async_create_background_task(self, hass, ziel, name, eager_start=True):
        aufgabe = hass.async_create_background_task(ziel, name)
        self._unload_callbacks.append(aufgabe.cancel)
        return aufgabe


class FakeEntityRegistry:
    """Das Entity-Register, soweit das Aufräumen verwaister Entitäten es nutzt."""

    class Eintrag:
        def __init__(
            self,
            entity_id: str,
            unique_id: str,
            config_entry_id: str,
            translation_key: str | None = None,
        ):
            self.entity_id = entity_id
            self.domain = entity_id.split(".", 1)[0]
            self.unique_id = unique_id
            self.config_entry_id = config_entry_id
            self.translation_key = translation_key
            self.disabled_by = None

    def __init__(self) -> None:
        self.eintraege: dict[str, FakeEntityRegistry.Eintrag] = {}

    def anlegen(
        self,
        entity_id: str,
        unique_id: str,
        config_entry_id: str,
        translation_key: str | None = None,
    ) -> None:
        self.eintraege[entity_id] = self.Eintrag(
            entity_id, unique_id, config_entry_id, translation_key
        )

    def async_remove(self, entity_id: str) -> None:
        self.eintraege.pop(entity_id)

    def async_get_entity_id(self, domain: str, platform: str, unique_id: str) -> str | None:
        return next(
            (
                e.entity_id
                for e in self.eintraege.values()
                if e.domain == domain and e.unique_id == unique_id
            ),
            None,
        )

    def fuer_eintrag(self, config_entry_id: str) -> list:
        return [
            e for e in self.eintraege.values() if e.config_entry_id == config_entry_id
        ]


class FakeStates:
    """Die Zustände, soweit die Karte "ETA Übersicht" nach ihnen fragt.

    Jede Entität hat einen Zustand. Steht sie in verwaist, bringt keine
    Einrichtung sie mehr hervor - Home Assistant führt sie dann aus dem
    Register weiter und kennzeichnet ihren Zustand mit restored.
    """

    def __init__(self) -> None:
        self.verwaist: set[str] = set()
        self.zustaende: dict[str, str] = {}
        """Zustände, die ein Test vorgibt - etwa "on" für die Entität eines Fremderzeugers."""
        self.einheiten: dict[str, str] = {}
        """Einheiten, die ein Test vorgibt - etwa "°F" für einen Temperaturfühler."""

    def get(self, entity_id: str) -> SimpleNamespace:
        verwaist = entity_id in self.verwaist
        attribute: dict = {"restored": True} if verwaist else {}
        if entity_id in self.einheiten:
            attribute["unit_of_measurement"] = self.einheiten[entity_id]
        return SimpleNamespace(
            entity_id=entity_id,
            state="unavailable" if verwaist else self.zustaende.get(entity_id, "unknown"),
            attributes=attribute,
        )


class FakeHass:
    """Nachbildung der HomeAssistant-Teile, die die Integration benutzt."""

    class Config:
        language = "de"

        def __init__(self, root: str) -> None:
            self._root = root

        def path(self, *parts) -> str:
            return os.path.join(self._root, *parts)

    class ConfigEntries:
        def __init__(self) -> None:
            self.forwarded: list = []
            self.geladen: list = []

        def async_loaded_entries(self, domain):
            return list(self.geladen)

        def async_entries(self, domain=None):
            """Alle Einrichtungen, auch die noch nicht geladenen in wartend."""
            return [*self.geladen, *getattr(self, "wartend", [])]

        async def async_forward_entry_setups(self, entry, platforms):
            self.forwarded.append((entry, platforms))
            return True

        async def async_unload_platforms(self, entry, platforms):
            return True

        async def async_reload(self, entry_id):
            return True

        def async_schedule_reload(self, entry_id):
            """Merkt sich, dass ein Neuladen bestellt wurde."""
            self.neu_laden_bestellt = getattr(self, "neu_laden_bestellt", 0) + 1

        def async_update_entry(self, entry, **geaendert):
            """Übernimmt geänderte Daten oder Optionen in die Einrichtung, wie Home Assistant."""
            for feld, wert in geaendert.items():
                setattr(entry, feld, wert)
            return True

    def __init__(self, menu: str, root: str) -> None:
        self.config = self.Config(root)
        self.config_entries = self.ConfigEntries()
        self.data: dict = {}
        self.session = FakeSession(menu)
        self.entity_registry = FakeEntityRegistry()
        self.states = FakeStates()
        self.schnelltakte: list = []
        """Die Abstände, mit denen die schnelle Abfrage gestartet wurde - ohne laufendes Home Assistant tickt nichts."""
        self.schnelltakt = None
        """Der Takt der schnellen Abfrage - ein Test ruft ihn selbst auf."""
        self.schnelltakt_beendet: list = []
        self.weitere_abstaende: list = []
        """Die Abstände, mit denen die Abfrage der weiteren Werte bestellt wurde."""
        self.weitere_takt = None
        """Die bestellte Abfrage der weiteren Werte - ein Test ruft sie selbst auf."""
        self.weitere_abbestellt: list = []
        self.is_stopping = False
        self.ereignisse: list[tuple[str, dict]] = []
        self.kontexte: list = []
        """Der Kontext je Ereignis, in derselben Reihenfolge wie ereignisse."""

        def feuern(art, daten=None, context=None, **_):
            self.ereignisse.append((art, daten or {}))
            self.kontexte.append(context)

        self.zuhoerer: list = []
        """Wer auf Ereignisse hört, als (Ereignis, Funktion) - ein Test ruft sie über melden auf."""
        self.untergeraete: dict[tuple[str, str], Any] = {}
        """Die Untergeräte in Home Assistant, je Kennung."""

        def zuhoeren(art, funktion, **_):
            self.zuhoerer.append((art, funktion))
            return lambda: self.zuhoerer.remove((art, funktion))

        self.bus = SimpleNamespace(async_fire=feuern, async_listen=zuhoeren)

    def melden(self, art: str, daten: dict) -> None:
        """Ruft auf, wer auf dieses Ereignis hört, wie Home Assistant."""
        for gesucht, funktion in list(self.zuhoerer):
            if gesucht == art:
                funktion(SimpleNamespace(data=daten))

    async def async_add_executor_job(self, func, *args):
        return func(*args)

    def verify_event_loop_thread(self, was: str) -> None:
        """Die Tests laufen immer im richtigen Thread."""

    @property
    def loop(self):
        return asyncio.get_running_loop()

    @callback
    def async_run_hass_job(self, hassjob, *args, background: bool = False):
        """Bildet den Aufruf eines HassJob nach.

        Wird vom Debouncer hinter async_request_refresh gebraucht.
        "background" steuert nur die Einplanung und gehört nicht an die
        aufgerufene Funktion weitergereicht.
        """
        ergebnis = hassjob.target(*args)
        if asyncio.iscoroutine(ergebnis):
            return asyncio.get_running_loop().create_task(ergebnis)
        return ergebnis

    def async_create_task(self, ziel, name=None, eager_start=True):
        return asyncio.get_running_loop().create_task(ziel)

    def async_create_background_task(self, ziel, name=None, eager_start=True):
        return asyncio.get_running_loop().create_task(ziel)


@pytest.fixture
def menu_xml() -> str:
    return load_menu()


@pytest.fixture
def hass(menu_xml, tmp_path, monkeypatch) -> FakeHass:
    instance = FakeHass(menu_xml, str(tmp_path))
    monkeypatch.setattr(
        "homeassistant.helpers.aiohttp_client.async_get_clientsession",
        lambda _hass, *args, **kwargs: instance.session,
    )
    monkeypatch.setattr(
        "eta_heating_ws.async_get_clientsession",
        lambda _hass, *args, **kwargs: instance.session,
    )
    monkeypatch.setattr(
        "eta_heating_ws.er.async_get", lambda _hass: _hass.entity_registry
    )
    monkeypatch.setattr(
        "eta_heating_ws.logbuch.er.async_get", lambda _hass: _hass.entity_registry
    )
    monkeypatch.setattr(
        "eta_heating_ws.dr.async_get",
        lambda _hass: SimpleNamespace(
            async_get_or_create=lambda **daten: SimpleNamespace(id="hauptgeraet", **daten),
            async_get_child_device_by_identifier=lambda kennung, _eintrag: (
                instance.untergeraete.get(kennung)
            ),
        ),
    )
    monkeypatch.setattr(
        "eta_heating_ws.er.async_entries_for_config_entry",
        lambda registry, config_entry_id: registry.fuer_eintrag(config_entry_id),
    )
    def zeitgeber(_hass, takt, abstand):
        instance.schnelltakte.append(abstand)
        instance.schnelltakt = takt
        return lambda: instance.schnelltakt_beendet.append(abstand)

    monkeypatch.setattr("eta_heating_ws.async_track_time_interval", zeitgeber)

    def spaeter(_hass, abstand, takt):
        instance.weitere_abstaende.append(abstand)
        instance.weitere_takt = takt
        return lambda: instance.weitere_abbestellt.append(abstand)

    monkeypatch.setattr("eta_heating_ws.async_call_later", spaeter)
    return instance


@pytest.fixture(autouse=True)
def aschebox_ohne_hass(monkeypatch) -> SimpleNamespace:
    """Speicher, Meldungen und Zeitgeber des Aschebox-Plans ohne laufendes Home Assistant.

    Derselbe Speicher dient dem Zeitplan-Abgleich für seine Freigaben und
    der Meldung einer Anlage und den quittierten Störungen.

    Der Speicher lebt nur im Arbeitsspeicher, bleibt aber über ein neues
    Einrichten hinweg erhalten - so lässt sich ein Neustart nachstellen.
    """
    from eta_heating_ws import aschebox, meldung, quittierung, zeitplan

    stand = SimpleNamespace(speicher={}, meldungen=[], zeitgeber=[])

    class Speicher:
        def __init__(self, hass, version, schluessel):
            self.schluessel = schluessel

        async def async_load(self):
            return copy.deepcopy(stand.speicher.get(self.schluessel))

        async def async_save(self, daten):
            stand.speicher[self.schluessel] = copy.deepcopy(daten)

    def zeitgeber(hass, aktion, zeitpunkt):
        eintrag = (zeitpunkt, aktion)
        stand.zeitgeber.append(eintrag)
        return lambda: stand.zeitgeber.remove(eintrag) if eintrag in stand.zeitgeber else None

    monkeypatch.setattr(aschebox, "Store", Speicher)
    monkeypatch.setattr(zeitplan, "Store", Speicher)
    monkeypatch.setattr(meldung, "Store", Speicher)
    monkeypatch.setattr(quittierung, "Store", Speicher)
    monkeypatch.setattr(aschebox, "async_track_point_in_utc_time", zeitgeber)
    monkeypatch.setattr(
        aschebox,
        "persistent_notification",
        SimpleNamespace(async_create=lambda hass, text, **kwargs: stand.meldungen.append(text)),
    )
    return stand


class Uhr:
    """Die Zeit des Aschebox-Plans - im Test von Hand vorgestellt."""

    def __init__(self) -> None:
        self.jetzt = datetime(2026, 9, 25, 10, 0, tzinfo=UTC)

    def weiter(self, **dauer) -> None:
        self.jetzt += timedelta(**dauer)


@pytest.fixture
def uhr(monkeypatch) -> Uhr:
    """Stellt dem Aschebox-Plan eine Uhr, die nur der Test weiterdreht."""
    from homeassistant.util import dt as dt_util

    from eta_heating_ws import aschebox

    uhr = Uhr()
    monkeypatch.setattr(
        aschebox,
        "dt_util",
        SimpleNamespace(
            utcnow=lambda: uhr.jetzt,
            parse_datetime=dt_util.parse_datetime,
            as_utc=dt_util.as_utc,
            as_local=dt_util.as_local,
        ),
    )
    return uhr


@pytest.fixture(autouse=True)
def fremderzeuger_ohne_hass(monkeypatch) -> SimpleNamespace:
    """Fängt ab, was der Fremderzeuger bei Home Assistant bestellt.

    Zustandswechsel, Zeitgeber und der Start von Home Assistant brauchen
    eine laufende Instanz. Hier hält die Attrappe nur fest, was bestellt
    wurde - ein Test löst es dann selbst aus. zeitgeber: je Bestellung
    Wartezeit, Rückruf und ob sie wieder abbestellt wurde. meldungen und
    erledigt: die Texte der Meldungen in Home Assistant und welche wieder
    entfernt wurden.
    """
    from eta_heating_ws import fremderzeuger

    protokoll = SimpleNamespace(
        beobachtet=[], zeitgeber=[], gestartet=[], abgemeldet=[], meldungen=[], erledigt=[]
    )

    def beobachten(hass, entitaeten, rueckruf):
        protokoll.beobachtet.append((list(entitaeten), rueckruf))
        return lambda: protokoll.abgemeldet.append("zustand")

    def spaeter(hass, wartezeit, rueckruf):
        bestellung = SimpleNamespace(wartezeit=wartezeit, rueckruf=rueckruf, abbestellt=False)
        protokoll.zeitgeber.append(bestellung)
        return lambda: setattr(bestellung, "abbestellt", True)

    def beim_start(hass, rueckruf):
        protokoll.gestartet.append(rueckruf)
        return lambda: protokoll.abgemeldet.append("start")

    monkeypatch.setattr(fremderzeuger, "async_track_state_change_event", beobachten)
    monkeypatch.setattr(fremderzeuger, "async_call_later", spaeter)
    monkeypatch.setattr(fremderzeuger, "async_at_started", beim_start)
    monkeypatch.setattr(
        fremderzeuger,
        "persistent_notification",
        SimpleNamespace(
            async_create=lambda hass, text, **kwargs: protokoll.meldungen.append(text),
            async_dismiss=lambda hass, meldung_id: protokoll.erledigt.append(meldung_id),
        ),
    )
    return protokoll


@pytest.fixture(autouse=True)
def ohne_nachlesen(monkeypatch) -> None:
    """Nach einem Schaltbefehl liest die Integration sonst noch 45 Sekunden lang nach, siehe test_gegenkontrolle.py."""
    from eta_heating_ws import switch

    monkeypatch.setattr(switch, "NACHLESEN", ())


@pytest.fixture(autouse=True)
def sperre_meldungen(monkeypatch) -> list[str]:
    """Fängt die Meldungen ab, mit denen eine verwaiste Kesselsperre aufgelöst wird.

    Meldungen in Home Assistant brauchen eine laufende Instanz. Hier
    steht nur ihr Text, siehe switch.verwaiste_sperre_aufloesen.
    """
    from eta_heating_ws import switch

    meldungen: list[str] = []
    monkeypatch.setattr(
        switch,
        "persistent_notification",
        SimpleNamespace(async_create=lambda hass, text, **kwargs: meldungen.append(text)),
    )
    return meldungen


@pytest.fixture(autouse=True)
def nachrichten_ohne_hass(monkeypatch) -> SimpleNamespace:
    """Zeitgeber und Benachrichtigungen aus nachrichten.py ohne laufendes Home Assistant.

    takt: der bestellte Takt - ein Test ruft ihn selbst auf. abstand: wie
    oft er liefe. meldungen: je Benachrichtigung der Text und die übrigen
    Angaben, solange sie nicht weggenommen ist.
    """
    from eta_heating_ws import meldung, nachrichten

    protokoll = SimpleNamespace(takt=None, abstand=None, beendet=0, meldungen={})

    def zeitgeber(_hass, takt, abstand):
        protokoll.takt, protokoll.abstand = takt, abstand

        def beenden() -> None:
            protokoll.beendet += 1

        return beenden

    benachrichtigungen = SimpleNamespace(
        async_create=lambda _hass, text, title, notification_id: protokoll.meldungen.update(
            {notification_id: (title, text)}
        ),
        async_dismiss=lambda _hass, notification_id: protokoll.meldungen.pop(notification_id, None),
    )
    monkeypatch.setattr(nachrichten, "async_track_time_interval", zeitgeber)
    monkeypatch.setattr(nachrichten, "persistent_notification", benachrichtigungen)
    monkeypatch.setattr(meldung, "persistent_notification", benachrichtigungen)
    return protokoll


@pytest.fixture(autouse=True)
def puffer_meldungen(monkeypatch) -> list[tuple[str, dict]]:
    """Fängt die Meldungen ab, die ein an der Anlage geändertes Puffervolumen ankündigen.

    Je Meldung der Text und die übrigen Angaben, siehe
    ETADataUpdateCoordinator.puffer_volumen_geschrieben.
    """
    from eta_heating_ws import coordinator

    meldungen: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        coordinator,
        "persistent_notification",
        SimpleNamespace(async_create=lambda hass, text, **kwargs: meldungen.append((text, kwargs))),
    )
    return meldungen


@pytest.fixture(autouse=True)
def reparaturen(monkeypatch) -> dict[str, list]:
    """Fängt die Reparatur-Hinweise ab.

    Die Issue-Registry von Home Assistant braucht eine laufende Instanz mit
    Speicher. Für die Tests genügt es festzuhalten, welche Hinweise angelegt
    und welche wieder entfernt werden - genau das ist die Logik dieser
    Integration.
    """
    protokoll: dict = {"angelegt": [], "entfernt": [], "daten": {}}

    def anlegen(hass, domain, issue_id, **kwargs):
        protokoll["angelegt"].append((issue_id, kwargs.get("translation_placeholders")))
        protokoll["daten"][issue_id] = kwargs.get("data")

    def entfernen(hass, domain, issue_id):
        protokoll["entfernt"].append(issue_id)

    monkeypatch.setattr(
        "eta_heating_ws.repairs.issue_registry.async_create_issue", anlegen
    )
    monkeypatch.setattr(
        "eta_heating_ws.repairs.issue_registry.async_delete_issue", entfernen
    )
    return protokoll


@pytest.fixture
def entry() -> FakeConfigEntry:
    return FakeConfigEntry(
        {
            "host": "192.0.2.10",
            "port": 8080,
            "components": ["kessel", "puffer", "hk1", "hk2", "fwm"],
            "enable_errors": True,
            "scan_interval": 30,
        }
    )


class Gegenstelle:
    """Die Annahmestelle: antwortet mit status oder wirft fehler. anfragen: was hinausging."""

    def __init__(self) -> None:
        self.anfragen: list[SimpleNamespace] = []
        self.status = {"POST": 201, "DELETE": 200, "GET": 200}
        self.nachrichten: object = {"nachrichten": []}
        self.fehler: Exception | None = None

    def request(self, methode, adresse, *, data=None, headers=None, timeout=None, allow_redirects=True):
        self.anfragen.append(
            SimpleNamespace(
                methode=methode, adresse=adresse, kopf=headers,
                inhalt=None if data is None else json.loads(data), umleiten=allow_redirects,
            )
        )
        gegenstelle = self

        class Antwort:
            async def __aenter__(self):
                if gegenstelle.fehler is not None:
                    raise gegenstelle.fehler
                return SimpleNamespace(status=gegenstelle.status[methode], json=self.json)

            async def json(self):
                if isinstance(gegenstelle.nachrichten, Exception):
                    raise gegenstelle.nachrichten
                return copy.deepcopy(gegenstelle.nachrichten)

            async def __aexit__(self, *_):
                return False

        return Antwort()


@pytest.fixture
def gegenstelle(monkeypatch) -> Gegenstelle:
    """Fängt ab, was sonst ins Internet ginge."""
    from eta_heating_ws import meldung

    stelle = Gegenstelle()
    monkeypatch.setattr(meldung, "async_get_clientsession", lambda _hass: stelle)
    return stelle


@pytest.fixture
def ablage(monkeypatch) -> dict:
    """Was zu Meldungen gespeichert ist, wie es auf der Platte läge."""
    from eta_heating_ws import meldung

    dateien: dict = {}

    class Speicher:
        def __init__(self, hass, version, schluessel):
            self.schluessel = schluessel

        async def async_load(self):
            return copy.deepcopy(dateien.get(self.schluessel))

        async def async_save(self, daten):
            dateien[self.schluessel] = copy.deepcopy(daten)

        async def async_remove(self):
            dateien.pop(self.schluessel, None)

    monkeypatch.setattr(meldung, "Store", Speicher)
    return dateien


@pytest.fixture
async def anlage(hass, entry, gegenstelle, ablage):
    """Eine eingerichtete Anlage, deren Meldung an gegenstelle ginge."""
    import eta_heating_ws

    entry.unique_id = "192.0.2.10:8080"
    assert await eta_heating_ws.async_setup_entry(hass, entry)
    await entry.runtime_data.zeitprogramme_bereit()
    hass.config_entries.geladen.append(entry)
    return entry
