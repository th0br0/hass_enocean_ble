"""Constants for the EnOcean BLE integration."""

DOMAIN = "enocean_ble"

# EnOcean manufacturer ID (0x03DA = 986)
MANUFACTURER_ID = 0x03DA

# PTM216B button bit positions in Switch Status byte
BUTTON_A0 = 0x02  # Bit 1
BUTTON_A1 = 0x04  # Bit 2
BUTTON_B0 = 0x08  # Bit 3
BUTTON_B1 = 0x10  # Bit 4
ENERGY_BAR = 0x01  # Bit 0 (1=pressed, 0=released)

# Button names for events
BUTTON_NAMES = {
    BUTTON_A0: "button_a0",
    BUTTON_A1: "button_a1",
    BUTTON_B0: "button_b0",
    BUTTON_B1: "button_b1",
}

# Event types
EVENT_BUTTON_PRESSED = f"{DOMAIN}_button_pressed"
EVENT_BUTTON_RELEASED = f"{DOMAIN}_button_released"

# Data telegram constants
# Data telegram constants
DATA_TELEGRAM_TYPE = 0xFF
DATA_TELEGRAM_MIN_LENGTH = 9  # Seq(4) + Status(1) + Sig(4)
COMMISSIONING_TELEGRAM_LENGTH = 26  # Seq(4) + Key(16) + Src(6)
SIGNATURE_LENGTH = 4
