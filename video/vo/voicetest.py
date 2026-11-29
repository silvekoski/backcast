# One short voice test (200 characters or fewer) with ELEVENLABS_VOICE_ID and the model in video.config.json.
# Writes out/voicetest.mp3 and prints its length. Usage: python3 vo/voicetest.py ["text"]
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from eleven import env, post

text = sys.argv[1] if len(sys.argv) > 1 else "Backcast finds a public purchase before the tender exists."
assert len(text) <= 200, "the test line must be 200 characters or fewer"
cfg = json.load(open("video.config.json"))["voice"]
voice = env("ELEVENLABS_VOICE_ID") or cfg["voiceId"]
if voice != cfg["voiceId"]:
    print("note: ELEVENLABS_VOICE_ID differs from video.config.json voice.voiceId")
d = json.loads(post(f"/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_192", {"text": text, "model_id": cfg["model"]}))
os.makedirs("out", exist_ok=True)
open("out/voicetest.mp3", "wb").write(base64.b64decode(d["audio_base64"]))
print(f"voice test ok: {len(text)} characters, {d['alignment']['character_end_times_seconds'][-1]:.2f} s, model {cfg['model']}")
