"""Validate the publisher secret against a harmless encrypted probe."""
import base64
import json
import os
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from archive_lib import decode_key

encoded = os.environ.get("BOARD_ARCHIVE_KEY", "")
if not encoded:
    print("Publisher key not configured; public frozen updates remain available.")
else:
    probe = json.loads((Path(__file__).resolve().parents[1] / "key-check.json").read_text())
    try:
        plain = AESGCM(decode_key(encoded)).decrypt(base64.b64decode(probe["nonce"]),
            base64.b64decode(probe["ciphertext"]), b"xcpcio-pages-key-check-v1")
        assert plain == b"xcpcio-pages-publisher-key-check"
    except Exception:
        raise SystemExit("Publisher key validation failed; no final data was published") from None
    print("Publisher key matches the server archive key.")
