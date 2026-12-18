#!/usr/bin/env python3
"""Uue projekti käivitus (docs/harness/16-uus-projekt.md). Nõuab Python 3.11 või uuemat."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from uus_projekt_lib import MIN_PYTHON, python_ok  # noqa: E402


def run():
    if not python_ok():
        print(
            f"Vajalik on Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} või uuem (praegu {sys.version_info.major}.{sys.version_info.minor}). "
            "Paigalda näiteks: brew install python@3.12",
            file=sys.stderr,
        )
        return 1
    from uus_projekt_lib import cli

    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(run())
