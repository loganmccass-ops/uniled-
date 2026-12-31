"""Diagnostics support for UniLED."""
from __future__ import annotations
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import DOMAIN

TO_REDACT = {CONF_USERNAME, CONF_PASSWORD}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    data: dict[str, Any] = {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "device": None,
    }
    if coordinator := hass.data.get(DOMAIN, {}).get(entry.entry_id):
        device = coordinator.device
        data["device"] = {
            "transport": device.transport,
            "model": device.model_name if device.model else None,
            "started": device.started,
            "available": device.available,
            "rssi": getattr(device, "rssi", None),
            "last_update_success": coordinator.last_update_success,
            "last_exception": repr(coordinator.last_exception),
            "channels": [
                {"id": channel.number, "status": dict(channel.status.dump())}
                for channel in device.channel_list
            ],
        }
    return data
