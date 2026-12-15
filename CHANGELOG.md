# Changelog

## 0.2.0 - 2026-12-15

- Packaged as an installable Python package: `hyundai_voice_control/` with
  `pyproject.toml` and a `hyundai-comfort` console script (also
  `python -m hyundai_voice_control [--outside F] "phrase"`).
- `examples/capabilities.example.json` replaces the old parser directory.
- CI installs the package before running the test suite.

## 0.1.0 - 2026-12-14

- Initial release.
- Home Assistant preconditioning package (helpers + scripts for
  `kia_uvo.start_climate`) and Google Assistant exposure snippet.
- Dependency-free comfort parser: seats by name, row, side, all, exceptions,
  mixed levels, relative `warmer`/`cooler`, steering wheel, front defrost,
  rear-window heating, and `auto`.
- Per-car capability filtering (e.g. a car with front-seat heat only).
- Auto comfort profile from the outside temperature.
- Google Home and LLM/MCP setup guides, pytest suite, GitHub Actions CI.
