"""Kessel und Puffer nennen ihren Zustand an manchen Anlagen nur im Menüpunkt darüber, siehe WEITERE_ANZEIGEWERTE."""

from __future__ import annotations

import pytest

from .conftest import load_menu
from .test_hackgut import einrichten


@pytest.mark.parametrize(
    ("key", "ausfuehrlich", "darueber"), [("kessel_zustand", "12000", "19402"), ("puffer_zustand", "12208", "19403")]
)
@pytest.mark.parametrize("beide", [True, False])
async def test_der_ausfuehrliche_geht_vor(hass, entry, key, ausfuehrlich, darueber, beide):
    import re

    menue = load_menu()
    alt = re.search(rf'<object uri="([^"]*)/{ausfuehrlich}" name="[^"]*"/>', menue)
    neu = f'<object uri="{alt[1]}/{darueber}" name="Zustand"/>'
    hass.session.menu = menue.replace(alt[0], neu + (alt[0] if beide else ""))
    hass.session.texte[f"{alt[1]}/{darueber}"] = "Bereit"
    coordinator, sensoren = await einrichten(hass, entry)
    assert coordinator.discovered_uris[key] == f"{alt[1]}/{ausfuehrlich if beide else darueber}"
    if not beide:
        assert sensoren[key].native_value == "Bereit"
