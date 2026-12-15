# LLM / MCP surface

Google Assistant cannot carry free text to Home Assistant, so natural-language
comfort commands ("heat the front seats, wheel high, auto") need an LLM in the
loop. `hyundai_voice_control/comfort_parser.py` is dependency-free and designed to be the
parsing step of such a tool.

## Tool schema

Expose one tool per car action, e.g.:

```json
{
  "name": "car_precondition",
  "description": "Start remote climate/preconditioning. Seat phrases: 'heat the seats' (driver by default), 'front row low heat and back row cool', 'wheel high', 'all seats off', 'warmer', 'auto'.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "car": {"type": "string", "enum": ["daisy", "lanas_whip"]},
      "temperature_f": {"type": "integer", "minimum": 62, "maximum": 82},
      "duration_minutes": {"type": "integer", "minimum": 1, "maximum": 30},
      "seats": {"type": "string"},
      "steering_wheel": {"type": "string", "enum": ["off", "low", "high"]},
      "defrost": {"type": "boolean"}
    },
    "required": ["car"]
  }
}
```

The handler:

```python
from hyundai_voice_control import merge_auto, parse_comfort_phrase

outside = get_outside_temperature_f()          # weather API or HA sensor
current = read_saved_helper_values()           # input_select / input_number
parsed = parse_comfort_phrase(args.get("seats", ""), current,
                              CAPABILITIES[args["car"]], outside)
if parsed["auto"]:
    parsed = merge_auto(parsed, outside, CAPABILITIES[args["car"]])

write_helpers(args["car"], parsed)             # seats, wheel, defrost, temp
run_script(f"script.{args['car']}_precondition")
```

Then the Home Assistant script sends `kia_uvo.start_climate` with the saved
helpers (see `ha/car_precondition.yaml`).

## Outside temperature

`auto` and the intensity of an unqualified "heat"/"cool" use the outside
temperature when it is available. Any source works:

- a weather entity: `state_attr("weather.home", "temperature")`
- the car's GPS position + a weather API (Open-Meteo needs no key)
- a local sensor

Pass `None` when it is unknown - the parser falls back to medium.

## Capabilities

`capabilities` describes the physical car (see
`examples/capabilities.example.json`). Unsupported requests are dropped and
reported under `skipped`, so a front-only car never gets a rear-seat command.

## Safety

- Keep the LLM on the narrow tool surface; do not give it raw shell or
  credentials.
- Unlocking a car is security-relevant: require an explicit confirmation (or
  a PIN) before calling `lock.unlock`.
- Rate limits: Bluelink silently ignores remote starts after several in a
  short window; serialize car actions.
