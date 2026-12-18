#!/usr/bin/env python3
"""GitHub -> GitLab sync and merge request (docs/harness/18-skriptid.md). Logic: scripts/skriptid_lib/gh_gl_sync.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from skriptid_lib import gh_gl_sync  # noqa: E402

if __name__ == "__main__":
    sys.exit(gh_gl_sync.main(sys.argv[1:]))
