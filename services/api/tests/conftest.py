import os
import sys
from pathlib import Path

os.environ.setdefault("R2P_BACKGROUND_TASKS", "false")
os.environ.setdefault("R2P_LIVE_TRAFFIC", "false")
os.environ.setdefault("ESTATE_URL", "http://localhost:18001")
os.environ.setdefault("PARTNERS_URL", "http://localhost:18002")
for name in ("FOUNDRY_OPENAI_ENDPOINT", "FOUNDRY_ENDPOINT"):
    if os.environ.get("R2P_TEST_USE_FOUNDRY") != "1":
        os.environ.pop(name, None)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
