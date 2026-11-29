"""scripts/check_submission.py: the real submission passes, a broken one fails on each rule."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_submission", ROOT / "scripts" / "check_submission.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def load():
    sub = json.loads(c.SUBMISSION.read_text())
    copies = {n: (c.COPY / f"{n}.deft.md").read_text() for n in c.COPY_NAMES}
    return sub, copies, c.source_numbers()


def test_real_submission_passes():
    assert c.main() == 0


def test_broken_submission_fails():
    sub, copies, known = load()
    bad = dict(sub, title="x" * 81, tagline=sub["tagline"] + " {{hits}}", published=True)
    bad["description"] = sub["description"].replace("742 days", "743 days").replace("Example:", "Example — a; b")
    bad["links"] = sub["links"] + [{"label": "Other", "url": "http://example.org"}]
    copies = dict(copies, **{"readme-intro": copies["readme-intro"].replace("Backcast finds", "Backcast sees", 1)})
    found = "\n".join(c.problems(bad, copies, known))
    for needle in ["title: 81 characters", "placeholder", "em dash", "description: semicolon", "743", "published", "links: 7", "unknown label", "differs from", "README.md"]:
        assert needle in found, needle
