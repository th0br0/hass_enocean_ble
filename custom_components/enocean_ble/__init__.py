"""EnOcean BLE integration for Home Assistant."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from cryptography.hazmat.primitives.ciphers.aead import AESCCM

from homeassistant.components.bluetooth import (
    BluetoothScanningMode,
    BluetoothServiceInfoBleak,
    async_register_callback,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback

from .const import (
    DOMAIN,
    MANUFACTURER_ID,
    BUTTON_NAMES,
    ENERGY_BAR,
    EVENT_ENOCEAN_BLE,
    DATA_TELEGRAM_MIN_LENGTH,
    COMMISSIONING_TELEGRAM_LENGTH,
    SIGNATURE_LENGTH,
    DATA_TELEGRAM_TYPE,
)

if TYPE_CHECKING:
    from bleak.backends.device import BLEDevice
    from bleak.backends.scanner import AdvertisementData

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.EVENT, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up EnOcean BLE from a config entry."""
    address = entry.data["address"]
    
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "address": address,
        "last_sequence_counter": None,
        "security_key": entry.data.get("security_key"),
        "source_address": entry.data.get("source_address"),
        "commissioned": entry.data.get("security_key") is not None,
    }
    
    @callback
    def _async_handle_advertisement(
        service_info: BluetoothServiceInfoBleak,
        change: int,
    ) -> None:
        """Handle a Bluetooth advertisement."""
        if service_info.address.upper() != address.upper():
            return
            
        if MANUFACTURER_ID not in service_info.manufacturer_data:
            return
            
        data = service_info.manufacturer_data[MANUFACTURER_ID]
        _process_advertisement(hass, entry, address, data)
    
    entry.async_on_unload(
        async_register_callback(
            hass,
            _async_handle_advertisement,
            {"manufacturer_id": MANUFACTURER_ID},
            BluetoothScanningMode.PASSIVE,
        )
    )
    
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    
    _LOGGER.info("EnOcean BLE device %s setup complete", address)
    return True


def _process_advertisement(
    hass: HomeAssistant,
    entry: ConfigEntry,
    address: str,
    data: bytes,
) -> None:
    """Process manufacturer data from advertisement."""
    data_len = len(data)
    
    # Determine telegram type based on length
    if data_len >= COMMISSIONING_TELEGRAM_LENGTH:
        _process_commissioning_telegram(hass, entry, address, data)
    elif data_len >= DATA_TELEGRAM_MIN_LENGTH:
        _process_data_telegram(hass, entry, address, data)
    else:
        # Only log short packets at debug to avoid spam
        _LOGGER.debug("Manufacturer data too short: %d bytes", data_len)


def _process_commissioning_telegram(
    hass: HomeAssistant,
    entry: ConfigEntry,
    address: str,
    data: bytes,
) -> None:
    """Process a commissioning telegram containing the security key."""
    # Commissioning telegram format (26 bytes):
    # Sequence Counter (4 bytes) + Security Key (16 bytes) + Source Address (6 bytes)
    
    sequence_counter = int.from_bytes(data[0:4], byteorder='little')
    security_key = data[4:20]
    source_address = data[20:26]
    
    security_key_hex = security_key.hex()
    source_address_hex = source_address.hex()
    
    _LOGGER.info(
        "PTM216B commissioning successful: address=%s, source_address=%s",
        address, source_address_hex
    )
    
    # Store the security key in memory
    device_data = hass.data[DOMAIN].get(entry.entry_id, {})
    device_data["security_key"] = security_key_hex
    device_data["source_address"] = source_address_hex
    device_data["commissioned"] = True
    device_data["last_sequence_counter"] = sequence_counter
    
    # Persist the security key and source address to the config entry
    new_data = entry.data.copy()
    new_data["security_key"] = security_key_hex
    new_data["source_address"] = source_address_hex
    
    hass.config_entries.async_update_entry(entry, data=new_data)
    
    # Fire a commissioning event
    event_data = {
        "type": "commissioned",
        "device_id": entry.entry_id,
        "address": address,
        "source_address": source_address_hex,
        "sequence_counter": sequence_counter,
    }
    hass.bus.async_fire(EVENT_ENOCEAN_BLE, event_data)


def _verify_signature(
    security_key: bytes,
    source_address: bytes,
    sequence_counter: int,
    payload: bytes,
    signature: bytes,
) -> bool:
    """Verify the AES128 CCM signature of a data telegram.
    
    Uses PTM216B specific Authentication Data structure:
    - Nonce: Source Address (6) + Sequence Counter (4 LE) + Padding (3 x 0x00)
    - AAD: Length (1) + Type (1) + MfgId(2 LE) + Seq (4 LE) + Payload
    """
    try:
        # 1. Build Nonce
        # Source Address (6 bytes) + Sequence Counter (4 bytes LE) + Padding (0x00 x 3)
        seq_bytes_le = sequence_counter.to_bytes(4, byteorder='little')
        padding = b'\x00\x00\x00'
        nonce = source_address + seq_bytes_le + padding
        
        # 2. Build AAD (Authenticated Associated Data)
        # Total length = Type(1) + MfgID(2) + Seq(4) + Payload(N) + Sig(4)
        total_len = 1 + 2 + 4 + len(payload) + 4
        length_byte = total_len.to_bytes(1, byteorder='big')
        
        # Fixed Header Values
        ad_type = bytes([DATA_TELEGRAM_TYPE])  # 0xFF
        mfg_id_le = b'\xda\x03' # 0x03DA Little Endian
        
        # Combined AAD
        aad = length_byte + ad_type + mfg_id_le + seq_bytes_le + payload
        
        # 3. Verify using AES-CCM
        aesccm = AESCCM(security_key, tag_length=4)
        
        # Encrypt empty plaintext with AAD to get the MAC (Tag)
        computed_tag = aesccm.encrypt(nonce, b"", associated_data=aad)
        
        if computed_tag == signature:
            return True
            
        _LOGGER.warning("PTM216B signature validation failed. Seq=%d", sequence_counter)
        return False
        
    except Exception as e:
        _LOGGER.error("Internal verification error: %s", e)
        return False


def _process_data_telegram(
    hass: HomeAssistant,
    entry: ConfigEntry,
    address: str,
    data: bytes,
) -> None:
    """Process a data telegram containing button status."""
    # Data telegram format:
    # Sequence Counter (4 bytes) + Switch Status (1 byte) + Optional (0-4) + Signature (4)
    
    sequence_counter = int.from_bytes(data[0:4], byteorder='little')
    
    # The signature is always the last 4 bytes
    signature = data[-SIGNATURE_LENGTH:]
    
    # Payload is everything between sequence counter and signature
    # This includes switch status and optional data
    payload = data[4:-SIGNATURE_LENGTH]
    
    # Sanity check payload
    if not payload:
        return
        
    switch_status = payload[0]
    
    # Check for duplicate (same sequence counter)
    device_data = hass.data[DOMAIN].get(entry.entry_id, {})
    last_seq = device_data.get("last_sequence_counter")
    
    if last_seq is not None and sequence_counter <= last_seq:
        return
    
    # Verify signature if device is commissioned
    security_key_hex = device_data.get("security_key")
    source_address_hex = device_data.get("source_address")
    
    if security_key_hex and source_address_hex:
        security_key = bytes.fromhex(security_key_hex)
        source_address = bytes.fromhex(source_address_hex)
        
        if not _verify_signature(security_key, source_address, sequence_counter, payload, signature):
            return
    
    device_data["last_sequence_counter"] = sequence_counter
    
    # Determine if this is a press or release based on energy bar bit
    is_pressed = bool(switch_status & ENERGY_BAR)
    
    # Find which buttons are active
    active_buttons = []
    for button_mask, button_name in BUTTON_NAMES.items():
        if switch_status & button_mask:
            active_buttons.append(button_name)
    
    # Fire events
    # event_type = EVENT_BUTTON_PRESSED if is_pressed else EVENT_BUTTON_RELEASED
    
    for button_name in active_buttons:
        event_data = {
            "type": "press" if is_pressed else "release",
            "device_id": entry.entry_id,
            "address": address,
            "button": button_name,
            "action": "press" if is_pressed else "release",
        }
        hass.bus.async_fire(EVENT_ENOCEAN_BLE, event_data)
    
    # If no specific button detected but energy bar triggered, still fire event
    if not active_buttons and is_pressed:
        event_data = {
            "type": "press",
            "device_id": entry.entry_id,
            "address": address,
            "button": "unknown",
            "action": "press",
        }
        hass.bus.async_fire(EVENT_ENOCEAN_BLE, event_data)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
