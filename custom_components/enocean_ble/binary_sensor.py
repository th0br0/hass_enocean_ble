"""Binary sensor platform for EnOcean BLE integration."""
from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN, EVENT_ENOCEAN_BLE

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up EnOcean BLE binary sensor entities."""
    address = entry.data["address"]
    
    async_add_entities([
        EnoceanBleCommissionedSensor(hass, entry, address),
    ])


class EnoceanBleCommissionedSensor(BinarySensorEntity):
    """Binary sensor indicating if the device is commissioned."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        address: str,
    ) -> None:
        """Initialize the binary sensor."""
        self._hass = hass
        self._entry = entry
        self._address = address
        
        self._attr_unique_id = f"{address}_commissioned"
        self._attr_name = "Commissioned"
        
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            name=entry.title,
            manufacturer="EnOcean",
            model="PTM216B",
        )

    @property
    def is_on(self) -> bool:
        """Return True if the device is commissioned."""
        device_data = self._hass.data.get(DOMAIN, {}).get(self._entry.entry_id, {})
        return device_data.get("commissioned", False)

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional state attributes."""
        device_data = self._hass.data.get(DOMAIN, {}).get(self._entry.entry_id, {})
        attrs = {}
        
        if device_data.get("source_address"):
            attrs["source_address"] = device_data["source_address"]
        if device_data.get("last_sequence_counter") is not None:
            attrs["last_sequence_counter"] = device_data["last_sequence_counter"]
            
        return attrs

    async def async_added_to_hass(self) -> None:
        """Register for commissioned events."""
        await super().async_added_to_hass()
        
        @callback
        def handle_commissioned(event) -> None:
            """Handle commissioning event."""
            if event.data.get("type") != "commissioned":
                return
                
            if event.data.get("address", "").upper() == self._address.upper():
                self.async_write_ha_state()
        
        self.async_on_remove(
            self._hass.bus.async_listen(EVENT_ENOCEAN_BLE, handle_commissioned)
        )
