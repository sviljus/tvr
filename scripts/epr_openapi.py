#!/usr/bin/env python3
"""Generate or validate the EPR mock OpenAPI spec (docs/harness/18-skriptid.md). Logic: scripts/skriptid_lib/epr_openapi.py.
Usage: scripts/epr_openapi.py generate [--execute|--check] | validate"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from skriptid_lib import epr_openapi  # noqa: E402

if __name__ == "__main__":
    sys.exit(epr_openapi.main(sys.argv[1:]))
