"""Update-Probe: die vorige Version einrichten, auf diese heben, nichts darf verloren gehen.

Die übrigen Tests prüfen jede Version für sich. Hier läuft erst der Code
des letzten Releases in einem echten Home Assistant, mit dem Menübaum der
Anlage des Nutzers, mit einer Pelletlieferung, eigenen Werten der Karte,
einer Zuordnung von Hand, einem weiteren Wert und Einstellungen zum
Anlagenbild. Home Assistant hält an und speichert. Dann startet ein
neues Home Assistant im selben Ordner mit dem Code dieses Stands - wie
nach einem Update. Danach muss alles noch da sein: dieselben Entitäten
unter denselben IDs, das Gerät, die Einstellungen und die Lieferung.

Das vorige Release ist der neueste Tag mit einer Versionsnummer ohne
Beta, der nicht auf diesen Stand zeigt. Die CI holt dafür die Tags mit.
Ohne Git oder Tags wird die Probe übersprungen, in der CI nie.
"""

from __future__ import annotations

import importlib
import io
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.const import ATTR_RESTORED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import FIXTURES, FakeSession

DOMAIN = "eta_heating_ws"

WURZEL = Path(__file__).resolve().parents[1]
INTEGRATION = WURZEL / "custom_components" / "eta_heating_ws"
VERSION = re.compile(r"^\d+\.\d+\.\d+$")

ABSICHTLICH_ENTFERNT = re.compile(r"_komponente_[a-z0-9]+$")
"""Entitäten, die ein Update mit Absicht entfernt - nur sie dürfen fehlen.

Die Marker "Komponente …" brauchte nur die alte YAML-Karte; seit 0.32
sind beide weg. Fehlt nach dem Update eine andere Entität, ist das ein
Fehler.
"""

KOMPONENTEN = [
    "kessel",
    "puffer",
    "fwm",
    "hk1",
    "lager",
    "solar",
    "partikelabscheider",
    "brennwert",
]
"""Was die Anlage des Nutzers hat, siehe test_gemeldete_anlagen.py."""

OPTIONEN = {
    "scan_interval": 60,
    "zuordnungen": {"heizkreis_raum": "/120/10101/0/0/12634"},
    "eigene_werte": {
        "kessel": ["sensor.eta_heizung_abgastemperatur"],
        "hk1": ["sensor.eta_heizung_aussentemperatur", "sun.sun"],
    },
    "eigene_antippen": {"hk1": ["sun.sun"]},
    "weitere_werte": [
        {
            "uri": "/120/10101/0/0/12111",
            "fub": "HK",
            "pfad": ["Heizkreis", "Heizkurve"],
            "zahl": False,
        }
    ],
    "verbindungen": {"fwm": "puffer"},
}
"""Einstellungen, wie die vorige Version sie gespeichert hat - in ihren Formaten."""


def _git(*argumente: str) -> bytes | None:
    try:
        return subprocess.run(
            ["git", *argumente], cwd=WURZEL, capture_output=True, check=True, timeout=60
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def vorige_version() -> str | None:
    """Der neueste Release-Tag vor diesem Stand, oder None ohne Git und Tags."""
    jetzt = _git("rev-parse", "HEAD")
    tags = _git("tag", "--merged", "HEAD")
    if jetzt is None or tags is None:
        return None
    kandidaten = sorted(
        (tag for tag in tags.decode().split() if VERSION.match(tag)),
        key=lambda tag: tuple(int(teil) for teil in tag.split(".")),
        reverse=True,
    )
    for tag in kandidaten:
        if _git("rev-list", "-n", "1", tag) != jetzt:
            return tag
    return None


def auspacken(tag: str, ziel: Path) -> Path:
    """Legt den Code der Integration aus diesem Tag in ziel ab."""
    archiv = _git("archive", "--format=tar", tag, "custom_components/eta_heating_ws")
    assert archiv, f"git archive {tag} hat nichts geliefert"
    with tarfile.open(fileobj=io.BytesIO(archiv)) as tar:
        if sys.version_info >= (3, 12):
            tar.extractall(ziel, filter="data")
        else:
            tar.extractall(ziel)
    return ziel / "custom_components" / "eta_heating_ws"


def _module_vergessen() -> None:
    for name in [n for n in sys.modules if n.split(".")[0] == "custom_components"]:
        del sys.modules[name]
    importlib.invalidate_caches()


async def starten(ordner: Path, code: Path) -> HomeAssistant:
    """Ein echtes Home Assistant in ordner, die Integration aus code."""
    custom = ordner / "custom_components"
    custom.mkdir(exist_ok=True)
    verweis = custom / "eta_heating_ws"
    if verweis.is_symlink():
        verweis.unlink()
    verweis.symlink_to(code, target_is_directory=True)
    _module_vergessen()
    hass = HomeAssistant(str(ordner))
    hass.config.skip_pip = True
    hass.config.language = "de"
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await bootstrap.async_load_base_functionality(hass)
    hass.config.components.add("http")
    hass.http = SimpleNamespace(async_register_static_paths=AsyncMock())
    await hass.config_entries.async_initialize()
    hass.set_state(CoreState.running)
    return hass


def stand(hass: HomeAssistant, entry_id: str) -> dict:
    """Was ein Nutzer nach dem Update wiederfinden muss."""
    entitaeten = {
        eintrag.unique_id: (eintrag.entity_id, eintrag.disabled_by, eintrag.device_id)
        for eintrag in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
    }
    geraete = {
        geraet.id: geraet.identifiers
        for geraet in dr.async_entries_for_config_entry(dr.async_get(hass), entry_id)
    }
    eintrag = hass.config_entries.async_get_entry(entry_id)
    preis = hass.states.get("number.eta_heizung_pelletpreis")
    return {
        "entitaeten": entitaeten,
        "geraete": geraete,
        "daten": dict(eintrag.data),
        "optionen": dict(eintrag.options),
        "lieferungen": list(preis.attributes.get("lieferungen", [])) if preis else None,
    }


@pytest.fixture
def heizung(monkeypatch):
    """Die Anlage des Nutzers als Attrappe - für beide Home Assistant dieselbe."""
    sitzung = FakeSession((FIXTURES / "menu_epe.xml").read_text(encoding="utf-8"))
    sitzung.vorrat_schreibbar = True
    sitzung.werte[OPTIONEN["zuordnungen"]["heizkreis_raum"]] = {
        "value": "213",
        "str_value": "21,3",
        "unit": "°C",
        "scale": "10",
    }
    monkeypatch.setattr(
        "homeassistant.helpers.aiohttp_client.async_get_clientsession",
        lambda _hass, *args, **kwargs: sitzung,
    )
    return sitzung


@pytest.mark.parametrize("schalten", [True, False], ids=["schalten", "bisher nur gelesen"])
async def test_nach_dem_update_ist_alles_noch_da(tmp_path, heizung, schalten):
    """Bis 0.32 ließ sich das Schalten abschalten - auch dann bleibt alles, und die Schalter kommen dazu."""
    tag = vorige_version()
    if tag is None:
        if os.environ.get("CI"):
            pytest.fail("Kein voriges Release gefunden - holt die CI die Tags mit?")
        pytest.skip("ohne Git oder Release-Tags")
    alter_code = auspacken(tag, tmp_path / "vorige")
    ordner = tmp_path / "config"
    ordner.mkdir()
    sys.path.insert(0, str(ordner))
    try:
        hass = await starten(ordner, alter_code)
        eintrag = config_entries.ConfigEntry(
            domain="eta_heating_ws",
            title="ETA Heizung",
            data={
                "host": "192.0.2.10",
                "port": 8080,
                "components": KOMPONENTEN,
                "enable_switches": schalten,
                "enable_errors": True,
            },
            options=OPTIONEN,
            version=1,
            minor_version=2,
            source=config_entries.SOURCE_USER,
            unique_id="192.0.2.10:8080",
            discovery_keys=MappingProxyType({}),
            subentries_data=None,
        )
        await hass.config_entries.async_add(eintrag)
        await hass.async_block_till_done()
        assert eintrag.state is config_entries.ConfigEntryState.LOADED, f"{tag} startet nicht"
        await hass.services.async_call(
            "eta_heating_ws",
            "lieferung_eintragen",
            {"config_entry_id": eintrag.entry_id, "datum": "2026-10-02", "menge": 3000, "preis": 389},
            blocking=True,
        )
        await hass.async_block_till_done()
        vorher = stand(hass, eintrag.entry_id)
        await hass.async_stop()

        hass = await starten(ordner, INTEGRATION)
        (neu,) = hass.config_entries.async_entries("eta_heating_ws")
        assert neu.entry_id == eintrag.entry_id
        await hass.config_entries.async_setup(neu.entry_id)
        await hass.async_block_till_done()
        assert neu.state is config_entries.ConfigEntryState.LOADED, "startet nach dem Update nicht"
        nachher = stand(hass, neu.entry_id)

        assert len(vorher["entitaeten"]) > 80, "die vorige Version hat die Anlage gefunden"
        fehlen = {
            uid: vorher["entitaeten"][uid][0]
            for uid in vorher["entitaeten"]
            if uid not in nachher["entitaeten"] and not ABSICHTLICH_ENTFERNT.search(uid)
        }
        assert not [uid for uid in nachher["entitaeten"] if ABSICHTLICH_ENTFERNT.search(uid)]
        assert not fehlen, f"nach dem Update verschwunden: {fehlen}"
        anders = {
            alt[0]: nachher["entitaeten"][uid][0]
            for uid, alt in vorher["entitaeten"].items()
            if uid in nachher["entitaeten"] and nachher["entitaeten"][uid][:2] != alt[:2]
        }
        assert not anders, f"ID oder Aktivierung geändert: {anders}"
        verwaist = [
            entity_id
            for entity_id, *_ in nachher["entitaeten"].values()
            if (zustand := hass.states.get(entity_id)) is None
            or zustand.attributes.get(ATTR_RESTORED)
        ]
        verwaist = [
            entity_id
            for entity_id in verwaist
            if er.async_get(hass).async_get(entity_id).disabled_by is None
        ]
        assert not verwaist, f"stehen nur noch im Register: {verwaist}"
        assert "switch.eta_heizung_kessel" in {e[0] for e in nachher["entitaeten"].values()}
        alte_ids = {entity_id for entity_id, *_ in vorher["entitaeten"].values()}
        doppelt = [
            entity_id
            for uid, (entity_id, *_) in nachher["entitaeten"].items()
            if uid not in vorher["entitaeten"] and re.sub(r"_\d+$", "", entity_id) in alte_ids
        ]
        assert not doppelt, f"kamen doppelt: {doppelt}"
        assert nachher["geraete"] == vorher["geraete"], "das Gerät ist dasselbe"

        geraete = dr.async_get(hass)
        (haupt,) = [
            g for g in dr.async_entries_for_config_entry(geraete, neu.entry_id)
            if (DOMAIN, neu.entry_id) in g.identifiers
        ]
        teile = {g.name: g for g in dr.async_entries_for_parent_device(geraete, haupt.id)}
        assert {
            "Kessel",
            "Pufferspeicher",
            "Frischwassermodul",
            "Heizkreis 1",
            "Pelletlager",
            "Solar",
            "Partikelabscheider",
        } <= set(teile), f"Untergeräte: {sorted(teile)}"
        register = er.async_get(hass)
        vorlauf = register.async_get("sensor.eta_heizung_heizkreis_vorlauftemperatur")
        assert vorlauf.device_id == teile["Heizkreis 1"].id
        assert hass.states.get(vorlauf.entity_id).name == "Heizkreis 1 Vorlauftemperatur"
        assert register.async_get("binary_sensor.eta_heizung_verbindung").device_id == haupt.id
        assert register.async_get("sensor.eta_heizung_aussentemperatur").device_id == haupt.id

        assert nachher["daten"] == vorher["daten"]
        for schluessel, wert in vorher["optionen"].items():
            assert nachher["optionen"].get(schluessel) == wert, f"Einstellung {schluessel} verändert"
        assert vorher["lieferungen"], "die vorige Version hat die Lieferung eingetragen"
        assert nachher["lieferungen"] == vorher["lieferungen"]

        await hass.services.async_call(
            "eta_heating_ws",
            "lieferung_zuruecknehmen",
            {"config_entry_id": neu.entry_id},
            blocking=True,
            return_response=True,
        )
        await hass.async_block_till_done()
        assert hass.config_entries.async_get_entry(neu.entry_id).options["lieferungen"] == []
        await hass.async_stop()
    finally:
        sys.path.remove(str(ordner))
        _module_vergessen()
