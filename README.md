# EnOcean PTM216B BLE for Home Assistant

This was entirely vibe coded over the course of about 90 minutes using Opus (until I ran into rate limits, thanks free plan!) and Gemini 3 Pro using the rather awesome antigravity.google

Custom component for EnOcean PTM216B Bluetooth Pushbutton Transmitter Modules.

## Features
- **Auto-discovery** via Home Assistant's Bluetooth integration.
- **Secure Commissioning**: Supports "Long-Short-Long" press sequence to securely exchange keys.
- **AES-128 CCM Security**: Verifies telegram signatures to prevent replay attacks and spoofing.
- **Event-based**: Fires `enocean_ble_button_pressed` events for automation (A0, A1, B0, B1).
- **Commissioning Status**: Binary sensor indicating if the device is securely paired.

## Installation via HACS
1. Go to HACS > Integrations > Top right menu > Custom repositories.
2. Add this repository URL.
3. Category: Integration.
4. Click "Download".
5. Restart Home Assistant.

## Configuration
1. Go to Settings > Devices & Services.
2. If the device is in range and you have a Bluetooth adapter, it should be discovered automatically.
3. Alternatively, click "Add Integration" and search for "EnOcean BLE".

## Commissioning
1. Put the PTM216B switch into **commissioning mode**:
   - Press and hold both a specific button for > 7 seconds.
   - Release, then quickly press and release again.
   - Press and hold again for > 7 seconds.
2. The integration will detect the commissioning telegram, save the security key, and turn the "Commissioned" sensor to `On`.

## Events
The integration fires a single `enocean_ble_event` which covers both button presses and commission events.

### Button Events
```yaml
event_type: enocean_ble_event
data:
  type: "press" (or "release")
  address: "E2:15:..."
  button: "button_a0"
  action: "press"
```

### Commissioning Events
```yaml
event_type: enocean_ble_event
data:
  type: "commissioned"
  address: "E2:15:..."
  source_address: "..."
```
