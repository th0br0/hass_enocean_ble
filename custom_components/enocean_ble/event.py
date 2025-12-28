"""Event platform for EnOcean BLE integration."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.event import (
    EventDeviceClass,
    EventEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    DOMAIN,
    EVENT_BUTTON_PRESSED,
    EVENT_BUTTON_RELEASED,
)

_LOGGER = logging.getLogger(__name__)


# Each button has press and release events
BUTTON_DEFINITIONS = {
    "button_a0": {"name": "Button A0", "event_types": ["press", "release"]},
    "button_a1": {"name": "Button A1", "event_types": ["press", "release"]},
    "button_b0": {"name": "Button B0", "event_types": ["press", "release"]},
    "button_b1": {"name": "Button B1", "event_types": ["press", "release"]},
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up EnOcean BLE event entities."""
    address = entry.data["address"]
    
    # Create one event entity per button
    entities = [
        EnoceanBleButtonEvent(entry, address, button_id, button_def)
        for button_id, button_def in BUTTON_DEFINITIONS.items()
    ]
    
    async_add_entities(entities)


class EnoceanBleButtonEvent(EventEntity):
    """Representation of a single EnOcean BLE button."""

    _attr_has_entity_name = True
    _attr_device_class = EventDeviceClass.BUTTON

    def __init__(
        self,
        entry: ConfigEntry,
        address: str,
        button_id: str,
        button_def: dict,
    ) -> None:
        """Initialize the event entity."""
        self._entry = entry
        self._address = address
        self._button_id = button_id
        
        self._attr_unique_id = f"{address}_{button_id}"
        self._attr_name = button_def["name"]
        self._attr_event_types = button_def["event_types"]
        
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            name=entry.title,
            manufacturer="EnOcean",
            model="PTM216B",
        )

    async def async_added_to_hass(self) -> None:
        """Register event listeners when added to hass."""
        await super().async_added_to_hass()
        
        @callback
        def handle_button_event(event: Any) -> None:
            """Handle button press/release events."""
            # Check if this event is for our device
            if event.data.get("address", "").upper() != self._address.upper():
                return
            
            # Check if this event is for our button
            button = event.data.get("button", "")
            if button != self._button_id:
                return
            
            action = event.data.get("action", "press")
            
            _LOGGER.debug(
                "Button %s triggered: action=%s, data=%s",
                self._button_id, action, event.data
            )
            
            # Trigger the event on this entity
            self._trigger_event(action, {
                "button": button,
                "action": action,
            })
            self.async_write_ha_state()
        
        # Listen for both press and release events
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_BUTTON_PRESSED, handle_button_event)
        )
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_BUTTON_RELEASED, handle_button_event)
        )
