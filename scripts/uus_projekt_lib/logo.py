"""HUXLEY block-letter logo (always the same text)."""

_LETTERS = {
    "H": ["█   █", "█   █", "█████", "█   █", "█   █"],
    "U": ["█   █", "█   █", "█   █", "█   █", " ███ "],
    "X": ["█   █", " █ █ ", "  █  ", " █ █ ", "█   █"],
    "L": ["█    ", "█    ", "█    ", "█    ", "█████"],
    "E": ["█████", "█    ", "████ ", "█    ", "█████"],
    "Y": ["█   █", " █ █ ", "  █  ", "  █  ", "  █  "],
}
TEXT = "HUXLEY"
TAGLINE = "U U S   P R O J E K T"
GAP = "  "


def logo_lines(unicode_ok=True):
    """Return the logo as equal-width rows; falls back to '#' when the terminal cannot show block characters."""
    rows = [GAP.join(_LETTERS[letter][row] for letter in TEXT) for row in range(5)]
    width = len(rows[0])
    rows.append("")
    rows.append(TAGLINE.center(width))
    if not unicode_ok:
        rows = [row.replace("█", "#") for row in rows]
    return rows
