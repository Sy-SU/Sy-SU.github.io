"""Validate the publisher secret against a harmless encrypted probe."""
import base64
import json
import os
from datetime import datetime, timezone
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

if os.environ.get("BOARD_KEY_CHECK_RESULT"):
    result = Path(os.environ["BOARD_KEY_CHECK_RESULT"])
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(json.dumps({"format": "xcpcio-storage-check-v1",
        "contains_contest_data": False, "key_matched": bool(encoded),
        "checked_at": datetime.now(timezone.utc).isoformat()}, indent=2))
