"""Diagnosedaten zum Herunterladen aus der Geräteansicht.

Zeigt je Messwert die abgefragte URI und den zuletzt angekommenen Wert,
dazu unter "nicht_gefunden" alle Messwerte ohne Treffer im Menübaum und
unter "menuebaum" den vollständigen Menübaum der Anlage. Unter
"zustandstexte" stehen alle Texte, die die Zustands-Sensoren annehmen
können - so lässt sich etwa die Kessel-Kachel auf einen anderen
Kesseltyp abstimmen. Unter "prognose" steht, was die Verbrauchsprognose
gelernt hat, samt den letzten Tagen und ihrer Schätzung dafür. Unter
"nicht_verwendet" steht, was die Temperaturfühler der Funktionsblöcke
melden, die im Menü stehen, aber nicht eingerichtet sind. Mit dieser
einen Datei lässt sich die Integration an eine abweichende Anlage
anpassen - ohne dass jemand eta_bericht.py starten muss. Die IP-Adresse
wird geschwärzt; im Menübaum steht sie nicht.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .api import ETAApiError
from .bloecke import async_nicht_verwendete
from .const import CONF_COMPONENTS, CONF_FUB_ADRESSEN, CONF_FUB_NAMES, PUFFER_SPEICHER, TWIN_TASTE
from . import weitere_werte
from .coordinator import ETAConfigEntry, puffer_fuehler_schluessel
from .zeitplan import als_text
from .zeitprogramm import absenkung_lesen
from .uri_discovery import DISCOVERY_PATHS, _as_list

TO_REDACT = {CONF_HOST}


def menue_als_text(parsed: dict[str, Any]) -> list[str]:
    """Der Menübaum als eingerückte Zeilen: Name, dahinter die URI.

    Eine Zeile je Objekt liest sich im Diagnose-Export deutlich besser als
    das verschachtelte XML, und die Einrückung zeigt den Pfad.
    """
    zeilen: list[str] = []

    def ablaufen(knoten: dict, tiefe: int) -> None:
        for kind in _as_list(knoten.get("object")):
            if isinstance(kind, dict):
                zeilen.append(
                    f"{'  ' * tiefe}{kind.get('@name', '?')}  {kind.get('@uri', '')}"
                )
                ablaufen(kind, tiefe + 1)

    wurzel = parsed.get("eta", {}).get("menu", {}) if isinstance(parsed, dict) else {}
    for fub in _as_list(wurzel.get("fub") if isinstance(wurzel, dict) else None):
        if isinstance(fub, dict):
            zeilen.append(f"{fub.get('@name', '?')}  {fub.get('@uri', '')}")
            ablaufen(fub, 1)
    return zeilen


def prognose_diagnose(coordinator) -> dict[str, Any]:
    """Was die Verbrauchsprognose gelernt hat und womit sie rechnet."""
    prognose = coordinator.prognose
    if prognose is None:
        return {"aktiv": False}
    ergebnis = prognose.data
    ausgabe: dict[str, Any] = {
        "aktiv": True,
        "wetter_gewaehlt": (
            "automatisch" if prognose.wetter_wahl is None else prognose.wetter_wahl or "keine"
        ),
        "wetter_genutzt": prognose.wetter_id,
        "vorhersage_tage": prognose.vorhersage_tage,
        "puffer_ausgeglichene_tage": prognose.puffer_tage,
    }
    if ergebnis is None:
        return {**ausgabe, "status": "noch nicht gerechnet"}
    modell = ergebnis.modell
    return {
        **ausgabe,
        "status": ergebnis.status,
        "lerntage": ergebnis.lerntage,
        "heiztage": ergebnis.heiztage,
        "modell": None if modell is None else {
            "grundlast": round(modell.grundlast, 3),
            "faktor": round(modell.faktor, 3),
            "heizgrenze": modell.heizgrenze,
            "streuung": round(modell.streuung, 3),
            "ausreisser": modell.ausreisser,
            "korrektur": round(modell.korrektur, 3),
        },
        "standort_abweichung": round(ergebnis.klima_abweichung, 2),
        "treffsicherheit": ergebnis.treffsicherheit,
        "verglichene_tage": ergebnis.verglichene_tage,
        "reicht_bis": [
            str(d) if d else None
            for d in (ergebnis.reicht_fruehestens, ergebnis.reicht_bis, ergebnis.reicht_spaetestens)
        ],
        "bestellen_bis": [
            str(d) if d else None
            for d in (
                ergebnis.bestellen_fruehestens,
                ergebnis.bestellen_bis,
                ergebnis.bestellen_spaetestens,
            )
        ],
        "letzte_tage": [
            {
                "datum": str(tag.datum),
                "kg": round(tag.verbrauch, 1),
                "temperatur": round(tag.temperatur, 1),
                "modell_kg": None if modell is None else round(modell.verbrauch(tag.temperatur), 1),
            }
            for tag in ergebnis.letzte_tage
        ],
    }


def _kesselsperre(coordinator) -> dict[str, Any]:
    """Ob es die Kesselsperre gibt und was sie sich gemerkt hat, siehe switch.Kesselsperre."""
    sperre = coordinator.kesselsperre
    return {
        "vorhanden": sperre is not None,
        "gemerkt": coordinator.kessel_gesperrt,
        "kessel_ein": None if sperre is None else sperre.kessel_ein(),
        **(
            {
                "tasten": list(coordinator.gesperrte_tasten),
                "gemerkt_pelletbrenner": coordinator.sperre_gemerkt(TWIN_TASTE),
            }
            if "twin" in coordinator.components
            else {}
        ),
    }


def _fremderzeuger(coordinator) -> dict[str, Any] | None:
    """Wie der Fremderzeuger eingerichtet ist und wie er gerade bewertet wird - ohne die Namen der Entitäten."""
    ofen = coordinator.fremderzeuger
    if ofen is None:
        return None
    return {
        "mit_entitaet": bool(ofen.entitaet),
        "mit_fuehler": bool(ofen.fuehler),
        "entitaet_an": ofen.an,
        "temperatur": ofen.temperatur,
        "sperrtemperatur": ofen.schwelle if ofen.fuehler else None,
        "eigener_schalter": ofen.eingeschaltet if ofen.eigener_schalter else None,
        "heizt": ofen.heizt,
        "sperrt": ofen.sperrt,
    }


SCHWARZ = "**REDACTED**"
"""So steht die Adresse der Heizung in der Datei - wie bei Home Assistant selbst."""


def ohne_adresse(daten: Any, host: str | None) -> Any:
    """Schwärzt die Adresse der Heizung überall, auch mitten in Fehlertexten.

    Kann die Diagnose etwas nicht lesen, steht der Grund darin - und der
    nennt die volle Adresse, etwa "Verbindungsfehler bei
    http://<adresse>:8080/user/menu". Über "Anlage melden" landet die
    Datei in einem öffentlichen Issue; deshalb hier jede Stelle, nicht
    nur das Feld host. Nur ganze Vorkommen: Ein Name wie "eta" schwärzt
    nicht das "eta" in "Beta".
    """
    if not host:
        return daten
    muster = re.compile(rf"(?<![\w.-]){re.escape(str(host))}(?![\w-])")
    if isinstance(daten, str):
        return muster.sub(SCHWARZ, daten)
    if isinstance(daten, dict):
        return {schluessel: ohne_adresse(wert, host) for schluessel, wert in daten.items()}
    if isinstance(daten, (list, tuple)):
        return [ohne_adresse(wert, host) for wert in daten]
    return daten


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ETAConfigEntry, menue: Any = None
) -> dict[str, Any]:
    """Die Diagnose einer Anlage, mit überall geschwärzter Adresse, siehe ohne_adresse.

    Hat der Aufrufer das Menü der Heizung schon gelesen, kommt es als menue
    mit und wird nicht noch einmal geholt, siehe meldung.async_vorschau.
    """
    return ohne_adresse(
        await _diagnose(hass, entry, menue), {**entry.data, **entry.options}.get(CONF_HOST)
    )


async def _diagnose(hass: HomeAssistant, entry: ETAConfigEntry, menue: Any) -> dict[str, Any]:
    """Stellt den Zustand einer eingerichteten Anlage zusammen.

    Unter letzter_wert steht, was die Heizung gemeldet hat. Macht die
    Integration daraus etwas anderes, etwa "Ein" aus einer Drehzahl, steht
    das daneben unter umgerechnet.

    Läuft kurz nach dem Start noch die Prüfung der Zeitprogramme, wartet
    die Diagnose auf sie - sonst fehlten die Zeitprogramme darin.
    """
    coordinator = entry.runtime_data
    await coordinator.zeitprogramme_bereit()
    daten = coordinator.data or {}

    messwerte = {}
    for key, info in sorted(coordinator.sensor_defs.items()):
        reading = daten.get(key)
        gemeldet = reading if reading is None or reading.quelle is None else reading.quelle
        messwerte[key] = {
            "name": info.get("name"),
            "uri": info.get("uri"),
            "rolle": DISCOVERY_PATHS.get(key, (None, None))[0],
            "letzter_wert": None if gemeldet is None else gemeldet.display,
            "einheit": info.get("default_unit"),
        }
        if gemeldet is not reading:
            messwerte[key]["umgerechnet"] = reading.display

    angaben = {**entry.data, **entry.options}
    nicht_verwendet: list[dict[str, Any]] = []
    try:
        menue = menue if menue is not None else await coordinator.client.async_get_menu()
    except ETAApiError as err:
        menuebaum = [f"Menübaum nicht lesbar: {err}"]
    else:
        menuebaum = menue_als_text(menue)
        nicht_verwendet = await async_nicht_verwendete(
            coordinator.client,
            menue,
            coordinator.components,
            angaben.get(CONF_FUB_NAMES),
            angaben.get(CONF_FUB_ADRESSEN),
        )

    texte = {
        key: info["uri"]
        for key, info in sorted(coordinator.sensor_defs.items())
        if info.get("is_string") and info.get("uri")
    }
    beschreibungen = await asyncio.gather(
        *(coordinator.client.async_get_beschreibung(uri) for uri in texte.values())
    )
    zustandstexte = {
        key: beschreibung["valid_values"]
        for key, beschreibung in zip(texte, beschreibungen)
        if beschreibung and beschreibung.get("valid_values")
    }
    zeitprogramme = {
        heizkreis: await _zeitprogramm(coordinator, heizkreis)
        for heizkreis in list(coordinator.zeitprogramm_defs)
    }
    zeitprogramm_pruefung = {
        heizkreis: await _zeitprogramm_pruefung(coordinator, befund)
        for heizkreis, befund in list(coordinator.zeitprogramm_pruefung.items())
    }

    return {
        "konfiguration": async_redact_data(
            {
                CONF_HOST: angaben.get(CONF_HOST),
                CONF_COMPONENTS: coordinator.components,
                CONF_FUB_NAMES: angaben.get(CONF_FUB_NAMES, {}),
                CONF_FUB_ADRESSEN: angaben.get(CONF_FUB_ADRESSEN, {}),
                "puffer_volumen": {
                    k: coordinator.volumen(k) for k in sorted(coordinator.puffer_mit_volumen)
                },
                "puffer_volumen_quelle": {
                    k: coordinator.volumen_quelle(k)
                    for k in sorted(coordinator.puffer_mit_volumen)
                },
                "lager_fassungsvermoegen": coordinator.lager_fassungsvermoegen(),
                "lager_fassungsvermoegen_quelle": coordinator.lager_fassungsvermoegen_quelle(),
                "abfrageintervall": (
                    coordinator.update_interval.total_seconds()
                    if coordinator.update_interval
                    else None
                ),
            },
            TO_REDACT,
        ),
        "erkennung": {
            "webservice_version": coordinator.api_version,
            "ueber_menuebaum_gefunden": len(coordinator.discovered_uris),
            "erwartet": len(DISCOVERY_PATHS),
            "nicht_gefunden": sorted(
                set(DISCOVERY_PATHS) - set(coordinator.discovered_uris)
            ),
            "ueber_kennung_gefunden": sorted(coordinator.ueber_kennung),
            "von_hand_zugeordnet": {
                key: coordinator.discovered_uris.get(key) for key in sorted(coordinator.von_hand)
            },
            "zuordnung_passt_nicht_mehr": coordinator.zuordnungen_verworfen,
            "fehlende_ausgeblendet": coordinator.fehlende_ausblenden,
            "pufferfuehler": {
                komponente: [
                    int(key.rsplit("_", 1)[1])
                    for key in puffer_fuehler_schluessel(coordinator.discovered_uris, komponente)
                ]
                for komponente in PUFFER_SPEICHER
                if komponente in coordinator.components
            },
        },
        "schreibzugriff": {
            "schalter": sorted(coordinator.switch_defs),
            "betriebsarten": sorted(coordinator.select_defs),
            "thermostate": sorted(coordinator.thermostat_defs),
            "zahlen": sorted(coordinator.zahl_defs),
            "zeitprogramme": zeitprogramme,
            "zeitprogramm_nicht_beschreibbar": zeitprogramm_pruefung,
            "ausserhalb_der_zeitfenster_nicht_beschreibbar": {
                heizkreis: befund["tage"]
                for heizkreis, befund in list(coordinator.absenkung_pruefung.items())
            },
            "kesselsperre": _kesselsperre(coordinator),
            "fremderzeuger": _fremderzeuger(coordinator),
            "entaschentaste": coordinator.entaschen_def is not None,
            "entaschentaste_stueckholz": coordinator.stueckholz_entaschen_def is not None,
            "aschebox_plan": (
                None
                if coordinator.aschebox is None
                else {
                    "phase": coordinator.aschebox.phase,
                    "vorlauf_minuten": round(coordinator.aschebox.dauer.total_seconds() / 60),
                }
            ),
        },
        "letzte_abfrage": {
            "erfolgreich": coordinator.last_update_success,
            "gelesen": len(daten),
            "abgefragt": sum(
                1 for info in coordinator.sensor_defs.values() if info.get("uri")
            ),
        },
        "messwerte": messwerte,
        "weitere_werte": {
            "je_abfrage": coordinator.weitere_je_abfrage,
            "abstand": coordinator.weitere_intervall,
            "abfrage_alle": coordinator.weitere_abfrage_alle,
            "werte": [
                {
                    "name": weitere_werte.bezeichnung(eintrag),
                    "adresse": eintrag["uri"],
                    "art": "Zahl" if eintrag.get("zahl") else "Text",
                    "einheit": eintrag.get("einheit") or "",
                    "schnell": bool(eintrag.get("schnell")),
                    "wert": weitere_werte.zustand(
                        (coordinator.data or {}).get(key), bool(eintrag.get("zahl"))
                    ),
                    "status": coordinator.sensor_status(key),
                }
                for key, eintrag in coordinator.weitere_werte.items()
            ],
        },
        "zustandstexte": zustandstexte,
        "nicht_verwendet": nicht_verwendet,
        "prognose": prognose_diagnose(coordinator),
        "menuebaum": menuebaum,
    }


async def _zeitprogramm_pruefung(coordinator, befund: dict) -> dict[str, Any]:
    """Warum ein gefundenes Zeitprogramm nicht beschreibbar erkannt wurde.

    Dazu die Beschreibung des ersten Fensters, das nicht passte, frisch und
    so, wie die Anlage sie schickt - daran lässt sich sehen, was sie anders
    meldet.
    """
    ergebnis = dict(befund)
    uri = ergebnis.pop("beispiel_uri", None)
    if uri:
        try:
            ergebnis["varinfo_beispiel"] = (await coordinator.client.async_get_varinfo_text(uri))[
                :4000
            ]
        except ETAApiError as err:
            ergebnis["varinfo_beispiel"] = f"nicht lesbar: {err}"
    return ergebnis


async def _zeitprogramm(coordinator, heizkreis: str) -> dict[str, Any]:
    """Gewählter Zeitplan und die Zeitfenster, frisch von der Anlage gelesen.

    Auch ohne gewählten Zeitplan - so lässt sich vor dem ersten Schreiben
    nachsehen, was an der Anlage steht.
    """
    abgleich = coordinator.zeitplan_abgleiche.get(heizkreis)
    defs = coordinator.zeitprogramm_defs[heizkreis]
    fenster = list(defs)
    gelesen = await asyncio.gather(
        *(coordinator.client.async_get_zeitfenster(defs[f]["uri"]) for f in fenster),
        return_exceptions=True,
    )
    absenkung = await absenkung_lesen(coordinator, heizkreis)
    return {
        "zeitplan": abgleich.entity_id if abgleich is not None else None,
        "ausserhalb_der_zeitfenster": absenkung,
        "zeitfenster": {
            f"{tag} {nummer}": (
                f"nicht lesbar: {wert}"
                if isinstance(wert, Exception)
                else als_text(wert, defs[(tag, nummer)]["skala"])
            )
            for (tag, nummer), wert in zip(fenster, gelesen)
        },
    }
