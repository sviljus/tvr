"""A secret value that never prints itself."""


class Saladus:
    """Wraps a secret; str(), repr() and f-strings show *** so it cannot leak into logs or error messages."""

    __slots__ = ("_value",)

    def __init__(self, value):
        if not isinstance(value, str) or not value:
            raise ValueError("Saladus ei tohi olla tühi")
        if any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
            raise ValueError("Saladus ei tohi sisaldada juhtmärke ega reavahetust")
        self._value = value

    def reveal(self):
        """Return the raw value; call only where it is handed to the process that needs it."""
        return self._value

    def __repr__(self):
        return "Saladus(***)"

    def __str__(self):
        return "***"

    def __format__(self, spec):
        return "***"

    def __eq__(self, other):
        return isinstance(other, Saladus) and self._value == other._value

    def __hash__(self):
        return hash(self._value)


def mask(text, secrets):
    """Replace every secret value in text with ***; use on any output that may contain one."""
    for secret in secrets:
        raw = secret.reveal() if isinstance(secret, Saladus) else secret
        if raw:
            text = text.replace(raw, "***")
    return text
