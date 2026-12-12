"""Guard automatic publication until both the time and actual contest state allow it."""
import json
import os
from datetime import datetime, timezone
from update import BOARD, PublicationPending, require_release_window

config = json.loads((BOARD / "config.json").read_text())
try:
    # Cron has no year field; future annual invocations must stay inert.
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and datetime.now(timezone.utc).date().isoformat() != "2026-12-12":
        raise PublicationPending("This contest's scheduled publication date has passed")
    require_release_window(config)
    print("ready=true")
except (PublicationPending, OSError, ValueError):
    print("ready=false")
