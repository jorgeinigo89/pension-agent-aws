"""Personal-data redaction enforced in code, before text reaches the model or logs.

Bedrock's PII filter does not run on this account, so this module is the control.
Names are not detected here; the system prompt tells the model not to ask for them.
"""
import re

PLACEHOLDER = "[DATO PERSONAL OMITIDO]"

# Order matters: specific formats first, generic digit patterns last.
PATTERNS = [
    ("correo", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("CURP", re.compile(r"\b[A-Za-z][AEIOUaeiou][A-Za-z]{2}\d{6}[HMhm][A-Za-z]{5}[A-Za-z0-9]\d\b")),
    ("RFC", re.compile(r"\b[A-Za-zÑñ&]{3,4}\d{6}[A-Za-z0-9]{3}\b")),
    ("NSS", re.compile(r"(?i)\b(?:NSS|n[úu]mero de seguridad social)\s*[:#-]?\s*\d{11}\b")),
    ("CLABE", re.compile(r"(?<!\d)\d{18}(?!\d)")),
    ("tarjeta", re.compile(r"(?<!\d)(?:\d[ -]?){13,18}\d(?!\d)")),
    ("teléfono", re.compile(r"(?<!\d)(?:\+?52[ -]?)?\d{2,3}[ -]?\d{3,4}[ -]?\d{4}(?!\d)")),
]


def redact(text: str) -> tuple[str, list[str]]:
    """Return (redacted_text, categories_found)."""
    found = []
    for label, pattern in PATTERNS:
        text, count = pattern.subn(PLACEHOLDER, text)
        if count:
            found.append(label)
    return text, found
