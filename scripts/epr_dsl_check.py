#!/usr/bin/env python3
"""Check the EPR mock DSL files (docs/harness/18-skriptid.md). Logic: scripts/skriptid_lib/epr_dsl.py.
Usage: scripts/epr_dsl_check.py [DSL root, default DSL]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from skriptid_lib import epr_dsl  # noqa: E402

if __name__ == "__main__":
    sys.exit(epr_dsl.main(sys.argv[1:]))
