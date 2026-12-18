"""uus_projekt: new-project launcher (docs/harness/16-uus-projekt.md)."""
import os
import sys

MIN_PYTHON = (3, 11)


def python_ok(version_info=None):
    """True when the running Python is new enough (tomllib needs 3.11+)."""
    return tuple((version_info or sys.version_info)[:2]) >= MIN_PYTHON


def version():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "VERSION"), encoding="utf-8") as handle:
        return handle.read().strip()
