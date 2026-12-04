"""Re-score stored summary and case answers with the current checkers. Appends to suites.jsonl (BENCH_RESULTS folder if set); no model calls.

Use --dry-run first. Safe to re-run: records already at the current scorer tag are skipped. Latest record per task wins in exports.
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_runner as sr  # noqa: E402

TAG = "scorer-1.2"
SCORE = {"checklist": sr.score_checklist, "case": sr.score_case, "labels": sr.score_labels}


def main():
    dry = "--dry-run" in sys.argv
    out = sr.OUT  # follows BENCH_RESULTS
    specs = {n: json.loads((sr.SUITES / f"{n}.json").read_text(encoding="utf-8")) for n in ("summarize-categorize", "consulting-cases")}
    tasks = {(n, t["id"]): t for n, s in specs.items() for t in s["tasks"] if t["type"] in SCORE}
    latest = {}
    for line in out.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if (r.get("suite"), r.get("task")) in tasks and r.get("response") is not None:
            latest[(r["model"], r["suite"], r["task"], r.get("profile") or "")] = r
    new = []
    for (model, suite, task, _), r in sorted(latest.items()):
        if r.get("rescored") == TAG:
            continue
        t = tasks[(suite, task)]
        pts, mx, det = SCORE[t["type"]](t, r["response"])
        if (pts, mx) != (r.get("score"), r.get("max")):
            print(f"{model[:44]:44} {task:20} {r.get('score')}/{r.get('max')} -> {pts}/{mx}")
        new.append({**r, "version": specs[suite]["version"], "hash": specs[suite]["hash"], "score": pts, "max": mx, "detail": det,
                    "rescored": TAG, "previous_score": r.get("score"), "previous_max": r.get("max"), "previous_detail": r.get("detail")})
    if not dry:
        with out.open("a", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + chr(10) for r in new))
    changed = sum((r["score"], r["max"]) != (r["previous_score"], r["previous_max"]) for r in new)
    print(json.dumps({"ok": True, "dry_run": dry, "rescored": len(new), "changed": changed}))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa
        print(json.dumps({"error": "rescore failed", "why": str(e)}))
        sys.exit(1)
