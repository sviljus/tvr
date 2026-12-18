#!/usr/bin/env python3
"""Markdown guide -> Confluence page tree (docs/harness/18-skriptid.md). Logic: scripts/skriptid_lib/confluence_publish.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from skriptid_lib import confluence_publish  # noqa: E402

if __name__ == "__main__":
    sys.exit(confluence_publish.main(sys.argv[1:]))
