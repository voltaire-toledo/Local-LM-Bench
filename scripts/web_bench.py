"""Generate the web-apps suite pages. Score them afterwards with scripts/webscore/score.mjs.

Usage: python web_bench.py --models a,b [--only subnet-splitter] [--repeats 3] [--source .local/transcript.txt]
Writes results/web/<model>/<task>-<n>.html and appends to results/web/generations.jsonl.
"""
import argparse, hashlib, json, re, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "suites" / "web-apps.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--source", default="")
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    d, spec_hash = spec["defaults"], hashlib.sha256(SPEC.read_bytes()).hexdigest()[:12]
    source = Path(a.source).read_text(encoding="utf-8") if a.source else ""
    out = bench_env.results_dir() / "web"
    for model in a.models.split(","):
        folder = out / re.sub(r"[^\w.-]+", "_", model)
        folder.mkdir(parents=True, exist_ok=True)
        for task in spec["tasks"]:
            if a.only and task["id"] != a.only:
                continue
            if task.get("needs_source") and not source:
                print(task["id"], "skipped: pass --source", flush=True)
                continue
            for rep in range(1, a.repeats + 1):
                body = {"model": model, "messages": [{"role": "user", "content": task["prompt"].replace("@@SOURCE@@", source)}],
                        "stream": False, "think": d["think"],
                        "options": {k: d[k] for k in ("temperature", "num_ctx", "num_predict")} | {"seed": rep}}
                rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "suite": spec["suite"], "version": spec["version"], "hash": spec_hash,
                       "task": task["id"], "model": model, "rep": rep, "ctx": d["num_ctx"], "env": bench_env.static_env(model)}
                try:
                    req = urllib.request.Request(bench_env.API + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=3600) as r:
                        res = json.load(r)
                    text = res.get("message", {}).get("content", "")
                    m = re.search(r"```(?:html)?\s*\n(.*)\n```", text, re.S)
                    page = m.group(1) if m else text
                    path = folder / f"{task['id']}-{rep}.html"
                    path.write_text(page, encoding="utf-8")
                    rec.update({"file": path.relative_to(out).as_posix(), "tokens": res.get("eval_count"), "prompt_tokens": res.get("prompt_eval_count"),
                                "done_reason": res.get("done_reason"), "secs": round(res.get("total_duration", 0) / 1e9, 1),
                                "gen_tps": round(res["eval_count"] / (res["eval_duration"] / 1e9), 1) if res.get("eval_duration") else None,
                                "split": bench_env.ps_split(model)})
                except Exception as e:  # noqa
                    rec["error"] = str(e)[:300]
                with (out / "generations.jsonl").open("a", encoding="utf-8") as f:
                    f.write(bench_env.record_line(rec))
                print(model, task["id"], rep, rec.get("tokens"), rec.get("done_reason"), rec.get("error", ""), flush=True)
        bench_env.unload(model)


if __name__ == "__main__":
    main()
