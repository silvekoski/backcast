# Fills the {{placeholders}} in beats.json from the export files and writes script.json (the rows the template
# reads) and script.draft.md (the text for the plain-English pass). A placeholder whose file or field is missing
# stays as {{name}} and is reported. --strict stops (exit 1) on a missing value, a value to confirm, or a script
# that is not frozen: the voice step runs it first, so no credit goes to a draft.
# Usage: uv run --project .. python vo/bind.py [--strict] [--data <dir with backtest.json and cases.json>]
import datetime as dt, json, os, re, sys

PH = re.compile(r"\{\{(\w+)\}\}")
TOKEN = re.compile(r"\.?([A-Za-z_]\w*)|\[(\w+)=([^\]]+)\]|\[(\d+)\]")
MONTHS = "January February March April May June July August September October November December".split()
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORD = ("_ first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth "
       "sixteenth seventeenth eighteenth nineteenth twentieth").split()


def day_words(n):
    """1 -> 'first', 19 -> 'nineteenth', 31 -> 'thirty-first'."""
    if n <= 20:
        return ORD[n]
    t, o = divmod(n, 10)
    return f"{TENS[t]}-{ORD[o]}" if o else TENS[t][:-1] + "ieth"


def get(data, path):
    """'overall.hits', 'baselines[baseline=B1].median_lead_days', '[case_id=noodi].events[kind=tender].date|min'.
    A [k=v] filter keeps every match; at the end |min, |max or the first match picks one. Raises on no value."""
    path, _, agg = path.partition("|")
    cur, many = data, False
    for name, k, v, idx in TOKEN.findall(path):
        if name:
            cur = [x[name] for x in cur] if many else cur[name]
        elif k:
            items = [y for x in cur for y in x] if many and cur and isinstance(cur[0], list) else cur
            cur, many = [x for x in items if str(x.get(k)) == v], True
        else:
            cur = cur[int(idx)]
    if many:
        cur = {"min": min, "max": max}.get(agg, lambda xs: xs[0])(cur)
    if cur is None:
        raise KeyError(path)
    return cur



def year_words(y):
    hi, lo = divmod(int(y), 100)
    if lo == 0:
        return f"{ONES[hi // 10]} thousand" if hi % 10 == 0 else str(y)
    lo_w = ("oh " + ONES[lo]) if 0 < lo < 10 else ONES[lo] if lo < 20 else TENS[lo // 10] + ("-" + ONES[lo % 10] if lo % 10 else "")
    return f"{TENS[hi // 10]} {lo_w}" if hi >= 20 else str(y)


def say(x, kind):
    """The spoken form of a value. The captions use the same words."""
    if kind == "int":
        return f"{round(float(x)):,}"
    if kind == "pct":
        return f"{round(float(x) * 100)} percent"
    if kind == "usd":
        return f"{round(float(x) * 100)} cents" if float(x) < 1 else f"${float(x):,.2f}"
    if kind == "month_year":
        d = dt.date.fromisoformat(str(x)[:10])
        return f"{MONTHS[d.month - 1]} {year_words(d.year)}"
    if kind == "date":
        d = dt.date.fromisoformat(str(x)[:10])
        return f"{MONTHS[d.month - 1]} {day_words(d.day)}, {year_words(d.year)}"
    if kind == "year":
        return year_words(str(x)[:4])
    return str(x)


def resolve(spec, files):
    """(spoken value, source note) for one entry of beats.json 'values'. Raises when the value is not there yet."""
    if "value" in spec:
        return spec["value"], spec["src"]
    data = files[spec["file"]]
    if "between" in spec:
        a, b = (dt.date.fromisoformat(str(get(data, p))[:10]) for p in spec["between"])
        days = (b - a).days
        return str(round(days / 30.44 if spec["say"] == "months" else days / 365.25)), spec["file"]
    return say(get(data, spec["path"]), spec.get("say", "text")), spec["file"]


def load(path):
    if not os.path.exists(path):
        return None
    if path.endswith((".yaml", ".yml")):
        import yaml  # from the repo's uv environment
        return yaml.safe_load(open(path))
    return json.load(open(path))


def bind(beats, files):
    """Returns (script rows, missing {name: reason}, to confirm {name: note})."""
    values, missing, confirm = {}, {}, {}
    for name, spec in beats["values"].items():
        try:
            if "file" in spec and files.get(spec["file"]) is None:
                raise FileNotFoundError(beats["data"][spec["file"]])
            values[name] = resolve(spec, files)[0]
        except (KeyError, IndexError, TypeError, ValueError, FileNotFoundError) as e:
            missing[name] = f"{type(e).__name__}: {e}"
        if spec.get("confirm"):
            confirm[name] = spec["confirm"]
    fill = lambda s: PH.sub(lambda m: values.get(m[1], m[0]), s)
    rows = []
    for b in beats["beats"]:
        row = {k: v for k, v in b.items() if k not in ("show",)}
        if "text" in b:
            row["text"] = fill(b["text"])
            row["placeholders"] = PH.findall(b["text"])
        # A cue on a number lands on its first spoken word ("267", or "33" of "33 percent").
        row["sfx"] = [{**c, "word": fill(c["word"]).split()[0]} if "word" in c else c for c in b.get("sfx", [])]
        if not row["sfx"]:
            del row["sfx"]
        rows.append(row)
    return rows, missing, confirm


def draft(beats, rows):
    out = ["# Video script (draft)", "",
           "Generated by `npm run bind` from video/beats.json. Edit beats.json, then run bind again.",
           "Each line shows the text with its placeholders, the bound text, what the screen shows, and the source files.", ""]
    words = 0
    for b, r in zip(beats["beats"], rows):
        if "text" not in b:
            out += [f"**{b['id']}** (part {b['part']}): no voice. {b.get('show', '')}", ""]
            continue
        words += len(r["text"].split())
        out += [f"**{b['id']}** (part {b['part']})", "", f"> {b['text']}", ""]
        if r["text"] != b["text"]:
            out += [f"Bound: {r['text']}", ""]
        out += [f"Screen: {b.get('show', '')}", "", f"Source: {', '.join(b['src']) or 'none'}", ""]
    out.insert(3, f"{words} words. At 150 words per minute that is {words / 150:.1f} minutes of voice.\n")
    return "\n".join(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    strict = "--strict" in args
    beats = json.load(open("beats.json"))
    paths = dict(beats["data"])
    if "--data" in args:
        d = args[args.index("--data") + 1]
        paths.update({k: os.path.join(d, os.path.basename(p)) for k, p in paths.items() if p.endswith(".json")})
    files = {k: load(p) for k, p in paths.items()}
    rows, missing, confirm = bind(beats, files)
    json.dump(rows, open("script.json", "w"), indent=1, ensure_ascii=False)
    open("script.draft.md", "w").write(draft(beats, rows))
    words = sum(len(r.get("text", "").split()) for r in rows)
    print(f"script.json: {len(rows)} scenes, {words} words, {len(beats['values']) - len(missing)} of {len(beats['values'])} values bound")
    for k, v in missing.items():
        print(f"  unbound {{{{{k}}}}}: {v}")
    for k, v in confirm.items():
        print(f"  confirm {{{{{k}}}}}: {v}")
    if strict and (missing or confirm or not beats.get("frozen")):
        sys.exit("bind --strict: the script is not ready for the voice" + ("" if beats.get("frozen") else " (beats.json frozen is false)"))
