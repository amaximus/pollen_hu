"""Tests for Pollen Information Hungary."""

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.pollen_hu.const import API_URL, DOMAIN, POLLENS

DATA = {
    "name": "Pollen HU",
    "town": "budapest",
    "pollens": ["parlagfu", "alternaria", "csalanfelek"],
    "all_dominant": False,
    "ssl": True,
}


@pytest.fixture(autouse=True)
def today(freezer):
    """Run the tests on the day after the measurement."""
    freezer.move_to("2026-08-28 10:00:00+00:00")


def answer(levels, total=None, day="2026-08-27"):
    """Build an answer of the API."""
    rows = [
        {"datum": day, "ertekek": {"noveny": POLLENS[key], "kategoria": level}}
        for key, level in levels.items()
    ]
    return {"rows": rows, "total": len(rows) if total is None else total}


LEVELS = answer({"parlagfu": "5", "alternaria": "5", "csalanfelek": "3"})


async def setup_entry(hass, **changes):
    """Set up a config entry."""
    entry = MockConfigEntry(domain=DOMAIN, title="Pollen HU", data={**DATA, **changes})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def setup_yaml(hass, *sensors):
    """Set up sensors from YAML."""
    config = [{"platform": DOMAIN, **sensor} for sensor in sensors]
    assert await async_setup_component(hass, "sensor", {"sensor": config})
    await hass.async_block_till_done()


async def test_sensors(hass, aioclient_mock):
    """The last published day feeds the summary and the sensor of each pollen."""
    aioclient_mock.get(API_URL, json=LEVELS)
    await setup_entry(hass)

    latest, levels = (
        json.loads(call[1].query["filter"]) for call in aioclient_mock.mock_calls
    )
    assert latest["datum"] == {"$gte": "2026-08-21"}
    assert levels == {"datum": "2026-08-27", "telepules": "budapest"}
    assert hass.states.get("sensor.pollen_hu_ragweed").state == "4"
    assert hass.states.get("sensor.pollen_hu_nettle_family").state == "2"
    summary = hass.states.get("sensor.pollen_hu")
    assert summary.state == "4"
    assert summary.name == "Pollen HU"
    assert summary.attributes["pollens"] == [
        {"name": "parlagfu", "value": 4},
        {"name": "alternaria", "value": 4},
        {"name": "csalanfelek", "value": 2},
    ]
    assert summary.attributes["dominant_pollen"] == "parlagfu"
    assert summary.attributes["dominant_pollen_value"] == 4
    assert summary.attributes["dominant_pollens_nr"] == 1
    assert summary.attributes["successful_poll"] == "true"
    assert summary.attributes["date"] == "2026-08-27"
    assert summary.attributes["town"] == "Budapest"


async def test_all_dominant(hass, aioclient_mock):
    """All pollens sharing the highest level are named."""
    aioclient_mock.get(API_URL, json=LEVELS)
    await setup_entry(hass, all_dominant=True)
    attributes = hass.states.get("sensor.pollen_hu").attributes
    assert attributes["dominant_pollen"] == "parlagfu|alternaria"
    assert attributes["dominant_pollens_nr"] == 2


async def test_no_dominant_when_none_present(hass, aioclient_mock):
    """No pollen is named as dominant when none of them is present."""
    aioclient_mock.get(API_URL, json=answer({"parlagfu": "1", "alternaria": "1"}))
    await setup_entry(hass)
    summary = hass.states.get("sensor.pollen_hu")
    assert summary.state == "0"
    assert "dominant_pollen" not in summary.attributes


async def test_no_selection_follows_all(hass, aioclient_mock):
    """An empty selection creates a sensor for every pollen."""
    aioclient_mock.get(API_URL, json=LEVELS)
    await setup_entry(hass, pollens=[])
    assert len(hass.states.async_all("sensor")) == len(POLLENS) + 1


async def test_nothing_published(hass, aioclient_mock):
    """The state is unknown, not 0, when there is no data for the day."""
    aioclient_mock.get(API_URL, json=answer({}))
    await setup_entry(hass)
    assert hass.states.get("sensor.pollen_hu").state == "unknown"
    assert hass.states.get("sensor.pollen_hu").attributes["pollens"] == []
    assert hass.states.get("sensor.pollen_hu_ragweed").state == "unknown"


async def test_no_data_for_a_pollen(hass, aioclient_mock):
    """A pollen without data does not hide the others."""
    aioclient_mock.get(
        API_URL, json=answer({"parlagfu": "nincs-adat", "csalanfelek": "1"})
    )
    await setup_entry(hass)
    summary = hass.states.get("sensor.pollen_hu")
    assert summary.state == "0"
    assert summary.attributes["pollens"][0] == {"name": "parlagfu", "value": -1}
    assert hass.states.get("sensor.pollen_hu_ragweed").state == "unknown"


async def test_paging(hass, aioclient_mock):
    """Further pages are requested when the answer does not fit in one."""
    pages = {
        "1": answer({"parlagfu": "5"}, total=2),
        "2": answer({"alternaria": "4"}, total=2),
    }

    async def respond(method, url, data):
        return AiohttpClientMockResponse(method, url, json=pages[url.query["page"]])

    aioclient_mock.get(API_URL, side_effect=respond)
    await setup_entry(hass)
    assert hass.states.get("sensor.pollen_hu_ragweed").state == "4"
    assert hass.states.get("sensor.pollen_hu_alternaria").state == "3"


async def test_latest_day_is_used(hass, aioclient_mock):
    """The newest of the recently published days is requested."""
    rows = [
        *answer({"parlagfu": "2"}, day="2026-08-24")["rows"],
        *answer({"parlagfu": "2"}, day="2026-08-26")["rows"],
        *answer({"parlagfu": "2"}, day="2026-08-25")["rows"],
    ]
    aioclient_mock.get(API_URL, json={"rows": rows, "total": 3})
    await setup_entry(hass)
    query = json.loads(aioclient_mock.mock_calls[1][1].query["filter"])
    assert query["datum"] == "2026-08-26"


async def test_failure_keeps_levels_for_a_day(hass, aioclient_mock, freezer):
    """The levels survive a short outage, but not a long one."""
    aioclient_mock.get(API_URL, json=LEVELS)
    entry = await setup_entry(hass)

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, status=500)
    for moment in ("2026-08-28 11:00:00+00:00", "2026-08-29 09:00:00+00:00"):
        freezer.move_to(moment)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        summary = hass.states.get("sensor.pollen_hu")
        assert summary.state == "4"
        assert summary.attributes["successful_poll"] == "false"

    freezer.move_to("2026-08-29 11:00:00+00:00")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.pollen_hu").state == "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, json=LEVELS)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.pollen_hu").state == "4"


@pytest.mark.parametrize(
    "response",
    [
        {"status": 500},
        {"exc": TimeoutError},
        {"text": "<html></html>"},
        {"json": []},
        {"json": {"rows": None, "total": 1}},
    ],
)
async def test_setup_retried(hass, aioclient_mock, response):
    """Setup is retried when the source does not answer properly."""
    aioclient_mock.get(API_URL, **response)
    entry = await setup_entry(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_user_flow(hass, aioclient_mock):
    """A town is set up from the UI, after an error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    user_input = {"town": "salgotarjan", "all_dominant": False, "ssl": True}

    aioclient_mock.get(API_URL, status=500)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["errors"] == {"base": "cannot_connect"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, json=LEVELS)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Pollen Salgótarján"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.pollen_salgotarjan").state == "4"

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=user_input
    )
    assert result["reason"] == "already_configured"


async def test_reconfigure(hass, aioclient_mock):
    """Town and pollens can be changed; deselected sensors are removed."""
    aioclient_mock.get(API_URL, json=LEVELS)
    entry = await setup_entry(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "town": "eger",
            "pollens": ["alternaria"],
            "all_dominant": True,
            "ssl": False,
        },
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data["town"] == "eger"
    # The name from YAML, and with it the entity id, is kept
    assert entry.title == "Pollen HU"
    assert hass.states.get("sensor.pollen_hu").attributes["pollens"] == [
        {"name": "alternaria", "value": 4}
    ]
    registry = er.async_get(hass)
    assert registry.async_get("sensor.pollen_hu_ragweed") is None
    assert registry.async_get("sensor.pollen_hu_alternaria")


async def test_yaml_import(hass, aioclient_mock):
    """YAML sensors are imported once and keep their names."""
    aioclient_mock.get(API_URL, json=LEVELS)
    sensors = [
        {"ssl": False},
        {
            "name": "Pollen adatok",
            "town": "Győr",
            "pollens": ["Parlagfű", "Ciprusfélék", "Tiszafafélék", "Bükk"],
        },
        {"name": "Minden", "all_dominant": True, "pollens": ["alternaria"]},
    ]
    await setup_yaml(hass, *sensors)

    entries = {e.title: e for e in hass.config_entries.async_entries(DOMAIN)}
    assert set(entries) == {"Pollen HU", "Pollen adatok", "Minden"}
    assert entries["Pollen HU"].data == {
        "name": "Pollen HU",
        "town": "budapest",
        "pollens": ["parlagfu"],
        "all_dominant": False,
        "ssl": False,
    }
    assert entries["Pollen adatok"].data["town"] == "gyor"
    assert entries["Pollen adatok"].data["pollens"] == [
        "parlagfu",
        "ciprusfelek_tiszafafelek",
    ]
    assert hass.states.get("sensor.pollen_hu").state == "4"
    assert hass.states.get("sensor.pollen_adatok").state == "4"
    assert ir.async_get(hass).async_get_issue(
        "homeassistant", "deprecated_yaml_pollen_hu"
    )

    # The next start imports nothing new, even if the town was changed since
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": "reconfigure",
            "entry_id": entries["Pollen HU"].entry_id,
        },
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"town": "eger", "all_dominant": False, "ssl": True}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "import"},
        data={**DATA, "pollens": ["parlagfu"]},
    )
    assert result["reason"] == "already_configured"


async def test_yaml_import_unknown_town(hass, aioclient_mock):
    """A town without a station raises a repair issue."""
    await setup_yaml(hass, {"town": "Szirák"})
    assert not hass.config_entries.async_entries(DOMAIN)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "yaml_import_pollen_hu")


@pytest.mark.parametrize("language", ["en", "hu"])
def test_translations(language):
    """Every pollen has a name in every language."""
    path = Path(__file__).parents[1] / "custom_components" / DOMAIN / "translations"
    translations = json.loads((path / f"{language}.json").read_text("utf-8"))
    assert set(translations["entity"]["sensor"]) == set(POLLENS)
    assert set(translations["selector"]["pollens"]["options"]) == set(POLLENS)
