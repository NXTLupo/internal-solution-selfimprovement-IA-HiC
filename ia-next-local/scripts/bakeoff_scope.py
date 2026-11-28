"""Bake-off for the audience check ("checking who each finding is about", evidencequality.scope), 28 Nov 2026. The owner
chose to move it to a small model that fits on the card beside Qwen, only if it labels the groups as well as Qwen and the
owner approves. Run inside the app container when the app is idle:

    docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python /tmp/rscripts/bakeoff_scope.py task_a task_b ...

For each research task, the exact call the Analyst step makes is replayed on its findings (those kept and those left
out) with Qwen twice (its own run-to-run agreement is the ceiling) and with each candidate once. Writes
data/bakeoff_scope.json and prints the agreement with Qwen's first labels, the 'outside' calls, and seconds."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bakeoff_tools import wait_idle  # noqa: E402

from ia_next import config, evidencequality, providers, store  # noqa: E402

MODELS = [("qwen", config.QWEN), ("qwen again", config.QWEN), ("minicpm5-2b", config.MINICPM), ("qwen3-4b", config.QWEN_4B)]


def labels_for(model, request, findings, sources):
    seen = {}

    def call(system, message, schema):
        led = providers.Ledger(limit_usd=1.0, purpose="bakeoff_scope")
        raw, _, _ = providers.claude(model, system, [{"role": "user", "content": message}], led, max_tokens=1200,
                                     effort="low", json_schema=schema)
        got = providers.parse_json(raw)
        seen["fit"] = {int(x["n"]): x["fit"] for x in got.get("groups") or []}
        seen["population"] = got.get("population")
        return got
    t0 = time.time()
    try:
        kept, out, pop = evidencequality.scope(request, [dict(f) for f in findings], sources, call)
        err = ""
    except Exception as e:
        kept, out, pop, err = [], [], "", f"{type(e).__name__}: {str(e)[:160]}"
    return {"fit": seen.get("fit") or {}, "population": seen.get("population") or pop, "kept": len(kept), "left_out": len(out),
            "seconds": round(time.time() - t0, 1), "error": err}


def main(tids):
    rows = []
    for tid in tids:
        t = store.get_task(tid)
        eid, brief = t["engagement_id"], t["brief"]
        fd = json.load(open(store.safe_path(eid, f"results/tasks/{tid}/findings.json"), encoding="utf-8"))
        findings = list(fd.get("findings") or []) + [{k: v for k, v in f.items() if k != "left_out"} for f in fd.get("left_out_of_scope") or []]
        sources = json.load(open(store.safe_path(eid, f"results/tasks/{tid}/sources.json"), encoding="utf-8"))["sources"]
        request = " ".join(dict.fromkeys(x for x in (brief.get("goal"), brief.get("scope"), brief.get("request")) if x))
        row = {"task": tid, "findings": len(findings)}
        for name, model in MODELS:
            wait_idle()
            row[name] = labels_for(model, request, findings, sources)
            print(json.dumps({"task": tid, "model": name, **{k: row[name][k] for k in ("kept", "left_out", "seconds", "error")},
                              "groups": len(row[name]["fit"])}), flush=True)
        rows.append(row)
    summary = {}
    for name, _ in MODELS[1:]:
        same = total = out_ref = out_hit = 0
        secs = []
        for r in rows:
            ref, got = r["qwen"]["fit"], r[name]["fit"]
            for n, f in ref.items():
                total += 1
                same += int(got.get(n, "inside") == f)
                if f == "outside":
                    out_ref += 1
                    out_hit += int(got.get(n) == "outside")
            secs.append(r[name]["seconds"])
        summary[name] = {"agreement_with_qwen": f"{same} of {total}", "outside_caught": f"{out_hit} of {out_ref}",
                         "mean_seconds": round(sum(secs) / max(1, len(secs)), 1)}
    summary["qwen"] = {"mean_seconds": round(sum(r["qwen"]["seconds"] for r in rows) / max(1, len(rows)), 1)}
    out = {"at": time.time(), "summary": summary, "rows": rows}
    with open(os.path.join(config.DATA_DIR, "bakeoff_scope.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(summary, indent=1), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
