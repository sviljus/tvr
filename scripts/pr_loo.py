#!/usr/bin/env python3
"""Open a pull request after the harness checks (docs/harness/18-skriptid.md). Logic: scripts/skriptid_lib/pr_loo.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from skriptid_lib import pr_loo  # noqa: E402

if __name__ == "__main__":
    sys.exit(pr_loo.main(sys.argv[1:]))
