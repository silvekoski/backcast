# Prints the ElevenLabs character credit left on the key (never the key). Usage: python3 vo/credit.py
import json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from eleven import API, key

req = urllib.request.Request(API + "/user/subscription", headers={"xi-api-key": key()})
s = json.load(urllib.request.urlopen(req, timeout=30))
left = s["character_limit"] - s["character_count"]
print(f"ElevenLabs {s.get('tier')}: {s['character_count']:,} of {s['character_limit']:,} characters used, {left:,} left, resets {s.get('next_character_count_reset_unix')}")
