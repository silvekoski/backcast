"""Start-up check: variables (present or missing, never values), tool versions, OpenRouter and ElevenLabs credit."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
VARS = ["OPENROUTER_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "HF_TOKEN", "PROMPTHACK_URL"]
TOOLS = {"uv": "--version", "python3.12": "--version", "bun": "--version", "node": "--version", "ffmpeg": "-version",
         "ffprobe": "-version", "chromium": "--version", "vhs": "--version", "ttyd": "--version",
         "gitleaks": "version", "gh": "--version", "agent-browser": "--version"}
blocked = []
print("Variables")
for v in VARS:
    ok = bool(os.environ.get(v))
    print(f"  {v:22s} {'present' if ok else 'MISSING'}")
    if not ok:
        blocked.append(v)
print("Tools")
for t, flag in TOOLS.items():
    exe = shutil.which(t)
    ver = subprocess.run([exe, flag], capture_output=True, text=True).stdout.splitlines()[0][:60] if exe else "MISSING"
    print(f"  {t:14s} {ver}")
    if not exe:
        blocked.append(t)
print("Credit")
try:
    k = httpx.get("https://openrouter.ai/api/v1/key", timeout=20,
                  headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}).json()["data"]
    print(f"  OpenRouter: limit USD {k.get('limit')}, remaining USD {k.get('limit_remaining')}")
except Exception as e:  # report and continue, the check never stops the run
    print(f"  OpenRouter: unknown ({type(e).__name__})")
try:
    s = httpx.get("https://api.elevenlabs.io/v1/user/subscription", timeout=20,
                  headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}).json()
    print(f"  ElevenLabs: {s['character_limit'] - s['character_count']} characters left of {s['character_limit']}")
except Exception as e:
    print(f"  ElevenLabs: unknown ({type(e).__name__})")
print("Blocked: " + (", ".join(blocked) if blocked else "nothing"))
sys.exit(0)
