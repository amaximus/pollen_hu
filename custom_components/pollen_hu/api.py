"""Client for the pollen data published by NNGYK."""

import json
from datetime import date
from typing import Any

import aiohttp

from .const import API_URL, HTTP_TIMEOUT, MAX_AGE, POLLENS

_KEYS = {pollen_id: key for key, pollen_id in POLLENS.items()}


class PollenError(Exception):
    """The pollen data could not be retrieved."""


async def _async_search(
    session: aiohttp.ClientSession, query: dict[str, Any]
) -> list[dict[str, Any]]:
    """Return all rows matching a query."""
    rows: list[dict[str, Any]] = []
    page = 1
    while True:
        async with session.get(
            API_URL,
            params={"filter": json.dumps(query), "page": str(page)},
            timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT),
        ) as response:
            response.raise_for_status()
            data = await response.json(content_type=None)
        rows.extend(data["rows"])
        if not data["rows"] or len(rows) >= data["total"]:
            return rows
        page += 1


async def async_fetch_latest(
    session: aiohttp.ClientSession, town: str, today: date
) -> tuple[date | None, dict[str, int | None]]:
    """Return the last published day of a town, with the level of each pollen.

    The levels are daily averages, published on the following day or later. The
    day is None when nothing recent has been published. A level is None when the
    station reported no data for that pollen.
    """
    try:
        # Every published day has a row for each pollen, so one is enough here
        rows = await _async_search(
            session,
            {
                "datum": {"$gte": (today - MAX_AGE).isoformat()},
                "telepules": town,
                "ertekek.noveny": {"$eq": POLLENS["parlagfu"]},
            },
        )
        if not rows:
            return None, {}
        day = max(date.fromisoformat(row["datum"]) for row in rows)

        levels: dict[str, int | None] = {}
        for row in await _async_search(
            session, {"datum": day.isoformat(), "telepules": town}
        ):
            values = row["ertekek"]
            if key := _KEYS.get(str(values["noveny"])):
                # Categories go from 1 (not present) to 5 (very high)
                category = str(values["kategoria"])
                levels[key] = int(category) - 1 if category.isdigit() else None
        return day, levels
    except (aiohttp.ClientError, TimeoutError) as err:
        raise PollenError(f"Error connecting to the pollen service: {err}") from err
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise PollenError(
            f"Unexpected answer from the pollen service: {err!r}"
        ) from err
