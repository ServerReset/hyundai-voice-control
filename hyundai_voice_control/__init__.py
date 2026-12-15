"""Voice-control helpers for Hyundai/Bluelink cars in Home Assistant.

The parser turns phrases like "heat the front row and wheel high" into the
values of the Home Assistant precondition helpers. It is dependency-free so
it can run inside an HA custom component, an MCP skill or a CLI.
"""
from .comfort_parser import (
    DEFAULT_CAPABILITIES,
    SEAT_KEYS,
    SEAT_OPTIONS,
    WHEEL_OPTIONS,
    auto_profile,
    merge_auto,
    parse_comfort_phrase,
)

__version__ = "0.2.0"

__all__ = [
    "DEFAULT_CAPABILITIES",
    "SEAT_KEYS",
    "SEAT_OPTIONS",
    "WHEEL_OPTIONS",
    "auto_profile",
    "merge_auto",
    "parse_comfort_phrase",
]
