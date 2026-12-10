"""Local tests for agent/privacy.py. Run from the repo root:
PYTHONPATH=. python3 evals/test_privacy.py
"""
from agent.privacy import PLACEHOLDER, redact

CASES = [
    ("Mi CURP es gaoj800101hdfrnn09 y quiero mi pensión", "CURP"),
    ("Mi CURP es GAOJ800101HDFRNN09", "CURP"),
    ("Escríbeme a usuario@example.com", "correo"),
    ("Mi RFC es gaoj800101ab3", "RFC"),
    ("Mi NSS: 12345678901", "NSS"),
    ("Mi CLABE es 012345678901234567", "CLABE"),
    ("Mi tarjeta 4111 1111 1111 1111", "tarjeta"),
    ("Mi celular es 55 1234 5678", "teléfono"),
    ("¿Cuántas semanas necesito para pensionarme?", None),
    ("Tengo 60 años y 500 semanas cotizadas", None),
]

failures = 0
for text, expected in CASES:
    redacted, found = redact(text)
    if expected is None:
        ok = not found
    else:
        ok = expected in found and PLACEHOLDER in redacted
    failures += not ok
    print("OK  " if ok else "FAIL", "|", redacted, "|", found)

print("\nfailures:", failures)
raise SystemExit(1 if failures else 0)
