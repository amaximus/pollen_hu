"""Data update coordinator for Pollen Information Hungary."""

from dataclasses import dataclass, replace
from datetime import date, datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import PollenError, async_fetch_latest
from .const import (
    CONF_SSL,
    CONF_TOWN,
    DOMAIN,
    KEEP_ON_FAILURE,
    LOGGER,
    SCAN_INTERVAL,
)

type PollenConfigEntry = ConfigEntry[PollenCoordinator]


@dataclass(frozen=True)
class PollenData:
    """Pollen levels of the last published day."""

    day: date | None
    levels: dict[str, int | None]
    last_poll: datetime
    last_success: datetime
    successful: bool = True


class PollenCoordinator(DataUpdateCoordinator[PollenData]):
    """Fetch the levels of all pollens for the configured town."""

    config_entry: PollenConfigEntry

    def __init__(self, hass: HomeAssistant, entry: PollenConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> PollenData:
        """Fetch the last published levels."""
        now = dt_util.now()
        try:
            day, levels = await async_fetch_latest(
                async_get_clientsession(self.hass, self.config_entry.data[CONF_SSL]),
                self.config_entry.data[CONF_TOWN],
                now.date(),
            )
        except PollenError as err:
            # The levels are daily, so a short outage does not make them outdated
            if self.data and now - self.data.last_success < KEEP_ON_FAILURE:
                LOGGER.debug("Keeping the levels fetched earlier: %s", err)
                return replace(self.data, last_poll=now, successful=False)
            raise UpdateFailed(str(err)) from err
        return PollenData(day, levels, now, now)
