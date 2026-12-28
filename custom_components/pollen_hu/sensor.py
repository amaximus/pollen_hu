"""Sensors for Pollen Information Hungary."""

from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import PLATFORM_SCHEMA, SensorEntity
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import CONF_NAME
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.issue_registry import IssueSeverity, async_create_issue
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .const import (
    ATTRIBUTION,
    CONF_ALLDOMINANT,
    CONF_POLLENS,
    CONF_SSL,
    CONF_TOWN,
    DEFAULT_NAME,
    DEFAULT_POLLENS,
    DEFAULT_TOWN,
    DOMAIN,
    LEGACY_NAMES,
    POLLENS,
    TOWNS,
)
from .coordinator import PollenConfigEntry, PollenCoordinator

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
        vol.Optional(CONF_ALLDOMINANT, default=False): cv.boolean,
        vol.Optional(CONF_POLLENS, default=DEFAULT_POLLENS): vol.All(
            cv.ensure_list, [cv.string]
        ),
        vol.Optional(CONF_SSL, default=True): cv.boolean,
        vol.Optional(CONF_TOWN, default=DEFAULT_TOWN): cv.string,
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Import the YAML configuration into a config entry."""
    keys = (CONF_NAME, CONF_ALLDOMINANT, CONF_POLLENS, CONF_SSL, CONF_TOWN)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IMPORT},
        data={key: config[key] for key in keys},
    )
    if (
        result["type"] is FlowResultType.ABORT
        and result["reason"] != "already_configured"
    ):
        async_create_issue(
            hass,
            DOMAIN,
            f"yaml_import_{slugify(config[CONF_NAME])}",
            is_fixable=False,
            severity=IssueSeverity.ERROR,
            translation_key="yaml_import_unknown_town",
            translation_placeholders={
                "name": config[CONF_NAME],
                "town": config[CONF_TOWN],
            },
        )
        return
    async_create_issue(
        hass,
        HOMEASSISTANT_DOMAIN,
        f"deprecated_yaml_{DOMAIN}",
        is_fixable=False,
        issue_domain=DOMAIN,
        severity=IssueSeverity.WARNING,
        translation_key="deprecated_yaml",
        translation_placeholders={
            "domain": DOMAIN,
            "integration_title": "Pollen Information Hungary",
        },
        breaks_in_ha_version=None,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PollenConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors of a town."""
    coordinator = entry.runtime_data
    pollens = entry.data[CONF_POLLENS] or list(POLLENS)
    entities: list[PollenEntity] = [
        PollenSummarySensor(coordinator, pollens),
        *(PollenLevelSensor(coordinator, pollen) for pollen in pollens),
    ]

    # Remove the sensors of pollens that are no longer selected
    registry = er.async_get(hass)
    unique_ids = {entity.unique_id for entity in entities}
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registered.unique_id not in unique_ids:
            registry.async_remove(registered.entity_id)

    async_add_entities(entities)


class PollenEntity(CoordinatorEntity[PollenCoordinator], SensorEntity):
    """Base of the pollen sensors."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: PollenCoordinator, key: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data[CONF_NAME],
            manufacturer="NNGYK",
            entry_type=DeviceEntryType.SERVICE,
        )


class PollenLevelSensor(PollenEntity):
    """Level of a single pollen."""

    _attr_icon = "mdi:flower-pollen"

    def __init__(self, coordinator: PollenCoordinator, pollen: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, pollen)
        self._pollen = pollen
        self._attr_translation_key = pollen

    @property
    def native_value(self) -> int | None:
        """Return the level, or None when there is no data."""
        return self.coordinator.data.levels.get(self._pollen)


class PollenSummarySensor(PollenEntity):
    """Level of the dominant pollen, with all selected pollens as attributes."""

    _attr_icon = "mdi:blur"
    _attr_name = None

    def __init__(self, coordinator: PollenCoordinator, pollens: list[str]) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "summary")
        self._pollens = pollens
        self._all_dominant = coordinator.config_entry.data[CONF_ALLDOMINANT]

    @property
    def native_value(self) -> int | None:
        """Return the highest level, or None when there is no data."""
        levels = self.coordinator.data.levels
        return max(
            (
                level
                for pollen in self._pollens
                if (level := levels.get(pollen)) is not None
            ),
            default=None,
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the attributes, in the format pollen-hu-card relies on."""
        data = self.coordinator.data
        attributes: dict[str, Any] = {
            "pollens": [
                {
                    "name": LEGACY_NAMES.get(pollen, pollen),
                    "value": -1 if (level := data.levels[pollen]) is None else level,
                }
                for pollen in self._pollens
                if pollen in data.levels
            ]
        }
        # At level 0 no pollen is present, so none of them is dominant
        if highest := self.native_value:
            dominant = [
                item["name"]
                for item in attributes["pollens"]
                if item["value"] == highest
            ]
            if not self._all_dominant:
                dominant = dominant[:1]
            attributes["dominant_pollen_value"] = highest
            attributes["dominant_pollen"] = "|".join(dominant)
            attributes["dominant_pollens_nr"] = len(dominant)
        attributes["town"] = TOWNS[self.coordinator.config_entry.data[CONF_TOWN]]
        attributes["date"] = data.day.isoformat() if data.day else None
        attributes["provider"] = ATTRIBUTION
        attributes["last_poll"] = data.last_poll.strftime("%Y/%m/%d %H:%M")
        attributes["successful_poll"] = str(data.successful).lower()
        return attributes
