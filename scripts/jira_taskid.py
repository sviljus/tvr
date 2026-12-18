#!/usr/bin/env python3
"""Jira EPIC and task spec -> checked Jira issues, plus evidence check (docs/harness/19-jira-taskid.md). Logic: scripts/skriptid_lib/jira_taskid.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from skriptid_lib import jira_taskid  # noqa: E402

if __name__ == "__main__":
    sys.exit(jira_taskid.main(sys.argv[1:]))
