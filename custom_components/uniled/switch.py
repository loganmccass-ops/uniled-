"""Platform for UniLED switch integration."""
from __future__ import annotations
from typing import cast

from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from homeassistant.components.switch import SwitchEntity

from .entity import (
    AddEntitiesCallback,
    UniledUpdateCoordinator,
    UniledChannel,
    UniledEntity,
    Platform,
    async_uniled_entity_setup,
)

from .lib.ble.device import UNILED_TRANSPORT_BLE
from .lib.attributes import (
    UniledAttribute,
    UniledGroup,
    SwitchAttribute,
)

import logging

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the UniLED switch platform."""
    await async_uniled_entity_setup(
        hass, entry, async_add_entities, _add_switch_entity, Platform.SWITCH
    )


def _add_switch_entity(
    coordinator: UniledUpdateCoordinator,
    channel: UniledChannel,
    feature: UniledAttribute | None,
) -> UniledEntity | None:
    """Create UniLED switch entity."""
    if feature:
        return UniledSwitchEntity(coordinator, channel, feature)
    if channel.number == 0 and coordinator.device.transport == UNILED_TRANSPORT_BLE:
        return UniledConnectionSwitch(coordinator, channel)
    return None


class UniledSwitchEntity(
    UniledEntity, CoordinatorEntity[UniledUpdateCoordinator], SwitchEntity
):
    """Defines a UniLED switch control."""

    _unrecorded_attributes = frozenset(
        {
            "state",
        }
    )

    def __init__(
        self,
        coordinator: UniledUpdateCoordinator,
        channel: UniledChannel,
        feature: SwitchAttribute,
    ) -> None:
        """Initialize a UniLED switch control."""
        super().__init__(coordinator, channel, feature)
    
    @property
    def icon(self) -> str | None:
        """Return Icon based on switch state"""
        return self.feature.state_icon(self.is_on) if self.available else "mdi:help"

    @property
    def is_on(self) -> bool:
        """Is the switch currently on or not."""
        return self.device.get_state(self.channel, self.feature.attr)

    async def async_turn_on(self, **kwargs) -> None:
        """Turn the entity on."""
        await self._async_state_change(value=True)

    async def async_turn_off(self, **kwargs) -> None:
        """Turn the entity off."""
        await self._async_state_change(value=False)


class UniledConnectionSwitch(
    UniledEntity, CoordinatorEntity[UniledUpdateCoordinator], SwitchEntity
):
    """Holds, or gives up, the only Bluetooth connection a controller allows.

    Turn this off to use the manufacturers phone app, and on again afterwards.
    """

    def __init__(
        self, coordinator: UniledUpdateCoordinator, channel: UniledChannel
    ) -> None:
        """Initialize the connection switch."""
        super().__init__(
            coordinator,
            channel,
            SwitchAttribute(
                None,
                "Bluetooth connection",
                "mdi:bluetooth-connect",
                "mdi:bluetooth-off",
                key="connection",
                group=UniledGroup.CONFIGURATION,
            ),
        )

    @property
    def available(self) -> bool:
        """Always usable, or a released device could never be taken back."""
        return True

    @property
    def icon(self) -> str | None:
        """Return Icon based on switch state"""
        return self.feature.state_icon(self.is_on)

    @property
    def is_on(self) -> bool:
        """Is Home Assistant using the device."""
        return self.device.started

    async def async_turn_on(self, **kwargs) -> None:
        """Take the connection back."""
        await self.device.startup()
        await self.coordinator.async_refresh()
        self.coordinator.async_update_listeners()

    async def async_turn_off(self, **kwargs) -> None:
        """Release the connection and stop polling."""
        async with self.coordinator.lock:
            await self.device.shutdown()
        self.coordinator.async_update_listeners()
