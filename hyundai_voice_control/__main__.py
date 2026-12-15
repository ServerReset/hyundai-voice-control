"""CLI: parse one comfort phrase and print the helper values as JSON.

    python -m hyundai_voice_control "heat the front row and wheel high"
    python -m hyundai_voice_control --outside 38 "auto"
"""
from __future__ import annotations

import json
import sys

from .comfort_parser import merge_auto, parse_comfort_phrase


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    outside = None
    if "--outside" in args:
        i = args.index("--outside")
        try:
            outside = float(args[i + 1])
        except (IndexError, ValueError):
            print("--outside needs a Fahrenheit number", file=sys.stderr)
            return 2
        del args[i:i + 2]
    text = " ".join(args)
    if not text:
        print('usage: python -m hyundai_voice_control [--outside F] "heat the seats"',
              file=sys.stderr)
        return 2
    parsed = parse_comfort_phrase(text, outside_f=outside)
    if parsed["auto"] and outside is not None:
        parsed = merge_auto(parsed, outside)
    print(json.dumps(parsed, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
