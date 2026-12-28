"""Client for the pollen data published by NNGYK."""

import json
from datetime import date

import aiohttp

from .const import API_URL, HTTP_TIMEOUT, POLLENS

_KEYS = {pollen_id: key for key, pollen_id in POLLENS.items()}


class PollenError(Exception):
    """The pollen data could not be retrieved."""


async def async_fetch_levels(
    session: aiohttp.ClientSession, town: str, day: date
) -> dict[str, int | None]:
    """Return the level of every pollen reported for a town on a day.

    A level is None when the station reported no data for that pollen. The
    result is empty when nothing has been published for the day.
    """
    levels: dict[str, int | None] = {}
    seen = 0
    page = 1
    query = json.dumps({"datum": day.isoformat(), "telepules": town})
    try:
        while True:
            async with session.get(
                API_URL,
                params={"filter": query, "page": str(page)},
                timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT),
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
            rows = data["rows"]
            for row in rows:
                values = row["ertekek"]
                if key := _KEYS.get(str(values["noveny"])):
                    level = str(values["kategoria"])
                    levels[key] = int(level) if level.isdigit() else None
            seen += len(rows)
            if not rows or seen >= data["total"]:
                return levels
            page += 1
    except (aiohttp.ClientError, TimeoutError) as err:
        raise PollenError(f"Error connecting to the pollen service: {err}") from err
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise PollenError(
            f"Unexpected answer from the pollen service: {err!r}"
        ) from err
