# Hyundai Voice Control

Voice control for Hyundai (Bluelink) preconditioning in **Home Assistant**,
with first-class **Google Home** support and an optional LLM/MCP surface for the
parts Google Assistant cannot express.

Built for IONIQ 5 owners, but it works with any Hyundai/Kia/Genesis car that
the [kia_uvo](https://github.com/Hyundai-Kia-Connect/kia_uvo) integration
supports.

```
        voice / chat
             |
   +---------+----------+
   |                    |
Google Assistant    LLM (Gemini, MCP client, Assist)
   |                    |
   | thermostat,        | free text: "heat the front seats,
   | lock, on/off       | wheel high, auto"
   v                    v
 Home Assistant  <--- comfort parser (this repo)
   helpers (input_number / input_boolean / input_select)
        |
        v
 kia_uvo.start_climate  -->  Bluelink  -->  the car
```

## What you get

- **Climate on/off and setpoint** from Google Home ("set the car to 72").
- **Seat heat/vent** with free-text parsing: driver by default, rows, sides,
  names, mixed levels, exceptions, relative steps ("warmer").
- **Steering-wheel heat** and **front defrost / rear-window heating**.
- **Per-car capabilities**: a car that only has front-seat heat is configured
  as such - unsupported requests are skipped with a clear message instead of
  being silently sent.
- **Auto comfort**: reads the outside temperature (at the car's GPS position
  via Open-Meteo, or a weather entity you already have) and picks seats,
  wheel, defrost and cabin setpoint.
- **Locks, charging and status** through the Bluelink entities Home Assistant
  already exposes (Google Home handles lock/unlock natively, with its PIN).
- Works for one car or many; all state lives in Home Assistant helpers.

## What each surface can actually do

Google Assistant's smart-home API only sends a few commands to Home
Assistant. Everything else needs an LLM surface (Gemini via MCP, an
LLM-backed Assist agent, or the Home Assistant app).

| Capability | Google Home | LLM / MCP | HA app |
|---|---|---|---|
| Climate on/off | yes (thermostat mode) | yes | yes |
| Cabin setpoint | yes | yes | yes |
| Duration | no | yes | yes |
| Seat heat/vent | no | yes | yes |
| Steering wheel | no | yes | yes |
| Defrost / rear window | no | yes | yes |
| Lock / unlock | yes (PIN) | via `lock` service | yes |
| Charging on/off | yes (switch) | via `switch` service | yes |

Google does not accept free text for home devices, so "heat the seats" cannot
be routed to Home Assistant by Google Assistant itself. Use a scene (a HA
script exposed to Google) for fixed commands, or an LLM surface for language.

## Quick start

1. **Home Assistant**
   - Install the [kia_uvo](https://github.com/Hyundai-Kia-Connect/kia_uvo)
     integration and log into Bluelink.
   - Copy `ha/car_precondition.yaml` to `/config/packages/` and include the
     packages directory in `configuration.yaml`.
   - Put your car device ids in `secrets.yaml` (see `secrets.example.yaml`).
   - Merge `ha/setpoint_autostart.yaml` into your automations so "set the car
     to 74" actually starts it (Google only sends a thermostat setpoint).
   - Restart Home Assistant.

2. **Google Home**
   - Follow `docs/google-home.md` to expose the entities and link the
     `[test] Home Of Mine` project (or your own Google Assistant action).
   - Reconnect the account after changing exposure - `request_sync` alone is
     not enough.

3. **LLM surface (optional but recommended)**
   - The `hyundai_voice_control` package is dependency-free; wire it into any
     MCP server, HA Assist agent or custom component (see
     `docs/llm-surface.md`).

4. **Configure capabilities** per car (`examples/capabilities.example.json`):
   which seats have heat, which have vent/cool, wheel and defrost support.

## Auto comfort

`auto_profile(outside_f)` picks a profile:

| Outside | Seats | Wheel | Defrost | Cabin |
|---|---|---|---|---|
| <= 32 °F | High Heat | High | on | 74 |
| 33-45 | Medium Heat | High | on | 72 |
| 46-55 | Medium Heat | Low | off | 72 |
| 56-64 | Low Heat | Off | off | 70 |
| 65-74 | Off | Off | off | 70 |
| 75-85 | Low Cool | Off | off | 68 |
| > 85 | High Cool | Off | off | 66 |

Say `auto` (or "whatever's comfortable") and the caller merges this with
anything explicit you said, e.g. `auto heat the driver seat`.

When you ask for `heat`/`cool` without a level and the outside temperature is
known, the intensity is picked from the weather (cold -> high, mild ->
medium, warm -> low).

## Repo layout

```
hyundai_voice_control/  pip-installable parser package (+ CLI)
ha/        Home Assistant package and Google Assistant exposure snippet
examples/  per-car capability config example
tests/     pytest suite for the parser
docs/      Google Home and LLM/MCP setup notes
```

## Use it from Python

```sh
pip install -e .          # or: pip install hyundai-voice-control
python -m hyundai_voice_control "heat the front row and wheel high"
python -m hyundai_voice_control --outside 38 "auto"     # weather-aware profile
```

```python
from hyundai_voice_control import auto_profile, merge_auto, parse_comfort_phrase

parsed = parse_comfort_phrase("front row low heat and back row cool",
                              outside_f=48)
profile = auto_profile(48)          # seats/wheel/defrost/cabin for the weather
parsed = merge_auto(parsed, 48)      # explicit words win over the profile
```

`parse_comfort_phrase` returns `{"seats": {...}, "steering_wheel": ...,
"defrost": ..., "rear_window": ..., "auto": bool, "outside_f": ...}` - the
option labels of the Home Assistant helpers.

## Repo layout

```
hyundai_voice_control/  pip-installable parser package (+ CLI)
ha/        Home Assistant package and Google Assistant exposure snippet
examples/  per-car capability config example
tests/     pytest suite for the parser
docs/      Google Home and LLM/MCP setup notes
```

## Testing

```sh
pip install -e . pytest
pytest tests -q
```

## License

MIT - see `LICENSE`.
