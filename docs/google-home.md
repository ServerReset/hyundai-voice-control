# Google Home setup

Google Assistant can talk to Home Assistant through the
[Google Assistant integration](https://www.home-assistant.io/integrations/google_assistant/).
This guide covers the car-specific parts.

## 1. Expose the car entities

Use `ha/google_assistant.yaml`. The entities that matter:

| Entity | Google device type | Voice |
|---|---|---|
| `climate.<car>_climate_control` | Thermostat | "set the car to 72", "turn off the car climate" |
| `lock.<car>_door_lock` | Lock | "lock the car", "unlock the car" (PIN) |
| `switch.<car>_ev_charging` | Switch | "turn on car charging" |
| `script.<car>_precondition` | Scene | "activate Daisy Car Precondition" |

## 2. The thermostat trap: a setpoint alone does not start the car

The kia_uvo climate entity only supports the `off` and `auto` HVAC modes, and
HA only tells Google about an `on` mode when the device supports
off + heat/cool/heatcool. So "start the climate at 72" arrives in Home
Assistant as **`ThermostatTemperatureSetpoint` only** - the setpoint changes,
the car stays off, and Google still answers "OK".

Fix it with an automation that turns the car on when a setpoint is set while
it is off:

```yaml
- id: car_climate_start_on_setpoint
  alias: 'Cars: start climate when target temperature is set while off'
  triggers:
  - platform: event
    event_type: call_service
    event_data:
      domain: climate
      service: set_temperature
  conditions:
  - condition: template
    value_template: >-
      {% set eid = trigger.event.data.service_data.entity_id %}
      {% set eid = eid[0] if eid is not string and eid is iterable else eid %}
      {{ eid in ['climate.driveway_daisy_climate_control',
                 'climate.driveway_lanas_whip_climate_control']
         and is_state(eid, 'off')
         and trigger.event.data.service_data.hvac_mode is not defined }}
  actions:
  - choose:
    - conditions: "{{ trigger.event.data.service_data.entity_id == 'climate.driveway_daisy_climate_control' }}"
      sequence:
      - action: script.daisy_precondition   # reads the saved helpers
    - conditions: "{{ trigger.event.data.service_data.entity_id == 'climate.driveway_lanas_whip_climate_control' }}"
      sequence:
      - action: script.lanas_whip_precondition
  mode: single
```

## 3. Locks

Google handles locks natively but **requires a PIN to unlock**. Set it in the
Home app on the lock device. Locking needs no PIN.

## 4. After changing exposure

`google_assistant.request_sync` tells Google to re-read the device list, but
new devices often only appear after a manual reconnect:

Home app -> Settings -> Works with Google -> `[test] Your Project` ->
**Reconnect account** -> sign in -> Allow.

## 5. What Google cannot do

Google's smart-home API has no field for free text, duration or seat levels.
Fixed commands therefore have to be scenes (HA scripts exposed to Google),
e.g. "Heat the front seats", and everything language-shaped goes through an
LLM surface (`docs/llm-surface.md`).
