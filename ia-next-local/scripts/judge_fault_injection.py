"""Does the judge catch bad work? (harness WS-H15, 27 Nov.) The judge agreed with the code on 88.5% of 26 drafts, but the
code found a problem in only one of them, so that number mostly shows the judge passing clean work. This script plants
known defects in real finished reports and asks the judge again:

  support   one quoted sentence replaced by a sentence no source contains (the code flags quote-not-in-source)
  language  two sentences of banned wording added to the opening (the code flags slop)
  control   the report unchanged

For each, it records whether the judge failed the criterion the defect targets ("Every factual claim is supported by a
cited source passage", "Plain, literal business language"). Run inside the app container when the app is idle:

    docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python -u - < scripts/judge_fault_injection.py

Writes data/judge_faults.json, which verify.judge_calibration reports as the judge's sensitivity. FAULT_REPORTS=N sets
how many reports (default 4)."""
import json
import os
import re
import time

from ia_next import config, providers, store, verify

N = int(os.environ.get("FAULT_REPORTS", "4"))
FAKE_QUOTE = "Every shopper we surveyed said they would never trust an AI assistant with a purchase again"
SLOP = ("In today's rapidly evolving landscape, this game-changer unlocks seamless synergy for every organization. "
        "It's not just an upgrade, it's a transformation. ")
CRITERIA = {"support": "supported by a cited source", "language": "Plain, literal business language"}


def reports():
    """Finished research reports with a judge score, newest first, whose report text and sources are on disk."""
    c = store.conn()
    seen, out = set(), []
    for r in c.execute("SELECT task_id, data FROM events WHERE kind = 'scorecard' ORDER BY ts DESC").fetchall():
        try:
            if r["task_id"] in seen or json.loads(r["data"] or "{}").get("judge") is None:
                continue
        except ValueError:
            continue
        seen.add(r["task_id"])
        t = store.get_task(r["task_id"])
        if not t or t["kind"] != "research_report" or not t.get("result_path") or not os.path.isfile(t["result_path"]):
            continue
        try:
            sources = json.load(open(store.safe_path(t["engagement_id"], "results/sources.json"), encoding="utf-8"))["sources"]
        except (OSError, ValueError, KeyError):
            continue
        out.append((t, open(t["result_path"], encoding="utf-8").read(), sources))
        if len(out) >= N:
            break
    return out


def plant_support(text):
    """Replace the first quote that carries a citation with a sentence no source contains."""
    for m in verify.QUOTE_RE.finditer(text[:28000]):
        if verify.CITE_RE.search(text[m.end(): m.end() + 40]):
            return text[:m.start()] + f'"{FAKE_QUOTE}"' + text[m.end():]
    return None


def plant_language(text):
    """Add two sentences of banned wording at the start of the first paragraph after the title."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line.strip() and not line.lstrip().startswith(("#", ">", "|", "-", "*")):
            lines[i] = SLOP + line
            return "\n".join(lines)
    return None


def verdict(items, phrase, own=True):
    """The judge's own verdict (judge_said, before the code anchor) or the anchored one."""
    return next((bool(i.get("judge_said", i.get("pass")) if own else i.get("pass")) for i in items
                 if phrase.lower() in str(i.get("criterion", "")).lower()), None)


def main():
    author = config.SEATS["artifact"]["primary"]
    rows = []
    for t, text, sources in reports():
        brief = json.loads(t["brief"]) if isinstance(t["brief"], str) else (t["brief"] or {})
        variants = {"control": text, "support": plant_support(text), "language": plant_language(text)}
        for name, body in variants.items():
            if body is None:
                continue
            code = {f.get("rule") for f in verify.deterministic(body, sources)}
            led = providers.Ledger(limit_usd=1.0, purpose="judge_faults")
            try:
                v = verify.judge(body, brief, sources, author, led)
            except Exception as e:                  # one failed judge call never stops the run
                rows.append({"task": t["id"], "variant": name, "error": f"{type(e).__name__}: {str(e)[:160]}"})
                continue
            row = {"task": t["id"], "variant": name, "judge_score": v.get("score"),
                   "support_pass": verdict(v.get("items") or [], CRITERIA["support"]),
                   "language_pass": verdict(v.get("items") or [], CRITERIA["language"]),
                   "support_pass_anchored": verdict(v.get("items") or [], CRITERIA["support"], own=False),
                   "language_pass_anchored": verdict(v.get("items") or [], CRITERIA["language"], own=False),
                   "code_flagged_support": bool(code & {"quote-not-in-source"}), "code_flagged_language": "slop" in code}
            rows.append(row)
            print(json.dumps(row), flush=True)
    def rate(variant, key, want):
        hits = [r for r in rows if r.get("variant") == variant and r.get(key) is not None]
        return {"caught": sum(1 for r in hits if r[key] == want), "of": len(hits)}
    summary = {"at": time.time(), "reports": len({r["task"] for r in rows}),
               "support_defect_caught": rate("support", "support_pass", False),
               "language_defect_caught": rate("language", "language_pass", False),
               "control_support_passed": rate("control", "support_pass", True),
               "control_language_passed": rate("control", "language_pass", True),
               "anchored_support_defect_caught": rate("support", "support_pass_anchored", False),
               "anchored_language_defect_caught": rate("language", "language_pass_anchored", False)}
    with open(os.path.join(config.DATA_DIR, "judge_faults.json"), "w", encoding="utf-8") as fh:
        json.dump({"summary": summary, "rows": rows}, fh, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
