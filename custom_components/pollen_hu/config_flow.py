"""Config flow for Pollen Information Hungary."""

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .api import PollenError, async_fetch_levels
from .const import (
    CONF_ALLDOMINANT,
    CONF_POLLENS,
    CONF_SSL,
    CONF_TOWN,
    DEFAULT_POLLENS,
    DEFAULT_TOWN,
    DOMAIN,
    LOGGER,
    POLLEN_ALIASES,
    POLLENS,
    TOWNS,
)

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TOWN, default=DEFAULT_TOWN): SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=town, label=label)
                    for town, label in TOWNS.items()
                ],
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Optional(CONF_POLLENS): SelectSelector(
            SelectSelectorConfig(
                options=list(POLLENS),
                multiple=True,
                mode=SelectSelectorMode.DROPDOWN,
                translation_key=CONF_POLLENS,
                sort=True,
            )
        ),
        vol.Required(CONF_ALLDOMINANT, default=False): BooleanSelector(),
        vol.Required(CONF_SSL, default=True): BooleanSelector(),
    }
)


class PollenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of a town."""

    VERSION = 1

    async def _async_validate(self, user_input: dict[str, Any]) -> dict[str, str]:
        """Check that the source can be reached with these settings."""
        try:
            await async_fetch_levels(
                async_get_clientsession(self.hass, user_input[CONF_SSL]),
                user_input[CONF_TOWN],
                dt_util.now().date(),
            )
        except PollenError as err:
            LOGGER.debug("Validation failed: %s", err)
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up a town from the UI."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_TOWN: user_input[CONF_TOWN]})
            errors = await self._async_validate(user_input)
            if not errors:
                name = f"Pollen {TOWNS[user_input[CONF_TOWN]]}"
                return self.async_create_entry(
                    title=name,
                    data={CONF_POLLENS: [], **user_input, CONF_NAME: name},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the settings of a town."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_TOWN] != entry.data[CONF_TOWN]:
                self._async_abort_entries_match({CONF_TOWN: user_input[CONF_TOWN]})
            errors = await self._async_validate(user_input)
            if not errors:
                data = {**entry.data, CONF_POLLENS: [], **user_input}
                title = entry.title
                # Follow the town, unless the user chose a name of their own
                if entry.data[CONF_NAME] == f"Pollen {TOWNS[entry.data[CONF_TOWN]]}":
                    data[CONF_NAME] = f"Pollen {TOWNS[user_input[CONF_TOWN]]}"
                    if title == entry.data[CONF_NAME]:
                        title = data[CONF_NAME]
                return self.async_update_reload_and_abort(entry, title=title, data=data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import a sensor from configuration.yaml."""
        town = slugify(import_data[CONF_TOWN])
        if town not in TOWNS:
            return self.async_abort(reason="unknown_town")
        name = import_data[CONF_NAME]
        # Identifies the YAML sensor even after its entry has been reconfigured
        await self.async_set_unique_id(f"{town}_{name}")
        self._abort_if_unique_id_configured()

        pollens: list[str] = []
        for configured in import_data[CONF_POLLENS]:
            key = slugify(configured)
            key = POLLEN_ALIASES.get(key, key)
            if key not in POLLENS:
                LOGGER.warning("No data is published for pollen %s", configured)
            elif key not in pollens:
                pollens.append(key)

        return self.async_create_entry(
            title=name,
            data={
                CONF_NAME: name,
                CONF_TOWN: town,
                CONF_POLLENS: pollens or DEFAULT_POLLENS,
                CONF_ALLDOMINANT: import_data[CONF_ALLDOMINANT],
                CONF_SSL: import_data[CONF_SSL],
            },
        )
