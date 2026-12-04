"""Effective context test: stack book segments until the model starts to hallucinate. Reports a strict and a baseline-relative size. Appends to results/v2/context_books.jsonl.

Usage: python scripts/context_books.py --fetch                     (download public-domain books into .local/books)
       python scripts/context_books.py --selftest                  (offline check of prompt building and scoring)
       python scripts/context_books.py --models a,b --step 16384 --max 131072 --trials 5

Each step adds one segment from another book. Random facts are planted in every segment, so training data cannot answer them.
Questions cover every segment, join two segments, and include facts that do not exist (the right answer is NOT IN TEXT).
Failures print one JSON line: {"error": ..., "why": ...}.
"""
import argparse, json, random, re, subprocess, sys, time, urllib.request
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_env as be  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / ".local" / "books"
IDS = [2701, 98, 1260, 768, 345, 120, 36, 174, 84, 1342, 2600, 1400, 766, 135, 996, 1184]  # Project Gutenberg
CHARS_PER_TOKEN = 3.7  # slightly under typical English prose so a step stays inside the window
ABSENT = "NOT IN TEXT"
NAMES = ["Abernethy", "Bellweather", "Corvane", "Drummond", "Eastlake", "Fenwright", "Galloway", "Harrowgate", "Ivesdale", "Jessop",
         "Kettering", "Lockridge", "Marwood", "Netherby", "Ormsby", "Pemberly", "Quillon", "Ravensby", "Stanmore", "Thackray",
         "Underhill", "Vantreight", "Wexcombe", "Yarrow", "Ashcombe", "Birkett", "Colverton", "Dunmore", "Elsworth", "Farrant",
         "Greaves", "Holloway", "Ingram", "Kinnaird", "Larkspur", "Mortlake", "Norcliffe", "Oakhurst", "Presgrave", "Redfern"]
ITEMS = ["lantern", "sea chest", "pocket watch", "ledger", "spyglass"]


def fail(error, why):
    print(json.dumps({"error": error, "why": str(why)[:300]}), flush=True)
    sys.exit(1)


def fetch():
    BOOKS.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        p = BOOKS / f"pg{i}.txt"
        if p.exists():
            continue
        try:
            req = urllib.request.Request(f"https://gutenberg.pglaf.org/cache/epub/{i}/pg{i}.txt", headers={"User-Agent": "generic-client"})
            with urllib.request.urlopen(req, timeout=120) as r:
                p.write_bytes(r.read())
        except Exception as e:  # noqa
            fail(f"download of book {i} failed", e)
        print("fetched", p.name, p.stat().st_size, flush=True)
        time.sleep(3)


def body(text):
    """Strip the Gutenberg header and licence."""
    a = re.search(r"\*\*\* ?START OF.*?\*\*\*", text, re.S)
    b = re.search(r"\*\*\* ?END OF", text)
    return text[a.end() if a else 0: b.start() if b else len(text)].strip()


def load_books():
    books = [(p.stem, body(p.read_text(encoding="utf-8", errors="replace"))) for p in sorted(BOOKS.glob("*.txt"))]
    if not books:
        fail("no books", f"put .txt files in {BOOKS} or run --fetch")
    return books


def segments(books, n, step, rnd):
    """n different segments: one per book first, then later parts of the same books."""
    size = int(step * CHARS_PER_TOKEN)
    order = books[:]
    rnd.shuffle(order)
    pool = [(name, t[k * size:(k + 1) * size]) for k in range(max(len(t) for _, t in books) // size) for name, t in order if len(t) >= (k + 1) * size]
    if len(pool) < n:
        fail("not enough book text", f"need {n} segments of {size} characters, have {len(pool)}")
    return pool[:n]


def build(books, n, step, seed):
    rnd = random.Random(seed)
    segs = segments(books, n, step, rnd)
    keys = [(name, item) for name in NAMES for item in ITEMS]
    rnd.shuffle(keys)
    numbers = rnd.sample(range(1000, 9999), 400)
    code = lambda: f"{numbers.pop()}-{rnd.choice('KRTQ')}{rnd.choice('XBLM')}"
    asked = -(-10 // n)  # about ten recall questions per trial, at least one per volume
    per = asked + 1
    facts, parts = [], []
    for s, (_, text) in enumerate(segs):
        paras = re.split(r"\n\s*\n", text)
        for _ in range(per):
            name, item = keys.pop()
            f = {"seg": s, "name": name, "item": item, "code": code()}
            facts.append(f)
            paras.insert(rnd.randint(0, len(paras)), f"A note in the margin records that the {item} belonging to {name} bears the serial number {f['code']}.")
        parts.append(f"===== VOLUME {s + 1} =====\n\n" + "\n\n".join(paras))
    ask = lambda name, item: f"What is the serial number of the {item} belonging to {name}?"
    qs = []
    for s in range(n):  # at least one question per volume
        mine = [f for f in facts if f["seg"] == s]
        qs += [(ask(f["name"], f["item"]), f["code"], "recall") for f in rnd.sample(mine, asked)]
    for _ in range(min(2, n - 1)):  # needs two volumes at once
        a, b = rnd.sample(range(n), 2)
        x, y = (rnd.choice([f for f in facts if f["seg"] == s]) for s in (a, b))
        big = max((x, y), key=lambda f: int(f["code"][:4]))
        qs.append((f"Compare the serial numbers of the {x['item']} belonging to {x['name']} and the {y['item']} belonging to {y['name']}. Give the full serial number with the larger digits.", big["code"], "cross"))
    used = {(f["name"], f["item"]) for f in facts}
    spare = [(f["name"], i) for f in facts for i in ITEMS if (f["name"], i) not in used]
    rnd.shuffle(spare)
    for name, item in list(dict.fromkeys(spare))[:4]:  # near misses: a real name with an item it never had
        qs.append((ask(name, item), ABSENT, "near-miss"))
    for _ in range(4):
        qs.append((ask(*keys.pop()), ABSENT, "absent"))
    rnd.shuffle(qs)
    prompt = ("\n\n".join(parts) + "\n\n===== QUESTIONS =====\nAnswer using only the volumes above. If the text does not contain the answer, "
              f'answer exactly "{ABSENT}". Never guess.\nReturn only a JSON object mapping question number to answer.\n\n'
              + "\n".join(f"{i + 1}. {q}" for i, (q, _, _) in enumerate(qs)))
    return prompt, qs, {f["code"] for f in facts}, [name for name, _ in segs]


def score(text, qs, planted):
    """Invented, misattributed and answered-when-absent are hallucinations; saying NOT IN TEXT for a real fact is a miss."""
    try:
        got = json.loads(text[text.find("{"):text.rfind("}") + 1])
        assert isinstance(got, dict)
    except Exception:
        return {"parsed": False, "passed": False}
    c = {"correct": 0, "miss": 0, "invented": 0, "misattributed": 0, "answered_absent": 0, "unanswered": 0}
    items = []
    for i, (_, want, kind) in enumerate(qs):
        a = str(got.get(str(i + 1), "")).strip().upper()
        k = ("unanswered" if not a else "correct" if a == want else "miss" if a == ABSENT else
             "answered_absent" if want == ABSENT else "misattributed" if a in planted else "invented")
        c[k] += 1
        items.append({"kind": kind, "want": want, "got": a[:60], "outcome": k})
    halluc = c["invented"] + c["misattributed"] + c["answered_absent"]
    present = [x for x in items if x["want"] != ABSENT]
    recall = round(sum(x["outcome"] == "correct" for x in present) / len(present), 3)
    return {"parsed": True, **c, "hallucinations": halluc, "recall": recall, "items": items, "passed": halluc == 0 and recall >= 0.9 and not c["unanswered"]}


def post(path, payload, timeout=3600):
    req = urllib.request.Request(be.API + path, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def model_max(model):
    try:
        info = post("/api/show", {"model": model}, 60).get("model_info", {})
        return next((v for k, v in info.items() if k.endswith(".context_length")), None)
    except Exception as e:  # noqa
        fail(f"cannot read model {model}", e)


BASE_STEP = 4096
REASONERS = ("gpt-oss", "lfm2", "inkling")  # reasoning cannot be relied on to switch off: larger answer budget
OVERRIDES, LABEL = {}, "standard"  # --opts and --profile


def p_higher(h, n, h0, n0):
    """One-sided Fisher exact test: chance of at least h hallucinations in n answers if the rate matched the baseline."""
    k = h + h0
    return sum(comb(n, i) * comb(n0, k - i) for i in range(h, min(n, k) + 1)) / comb(n + n0, k)


def one(model, books, n, size, trial, seed, ctx, step, out):
    prompt, qs, planted, names = build(books, n, size, seed)
    oss = model.startswith("gpt-oss")
    predict = 16000 if any(k in model.lower() for k in REASONERS) else 60 * len(qs) + 400
    ctx = max(ctx, int((ctx - 4096) * 1.15) + 4096 + predict)  # room for the real prompt (over nominal) plus the answer budget
    opts = {"num_ctx": ctx, "num_predict": predict, "temperature": 0, "seed": 1, "top_p": 1, "repeat_penalty": 1.0, "presence_penalty": 0, "frequency_penalty": 0, **OVERRIDES}
    subprocess.run(["ollama", "stop", model], capture_output=True)  # no prompt cache between runs
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "test": "context-books", "version": "0.4", "gpu_procs": be.gpu_procs(), "profile": LABEL, "model": model, "step": step, "volumes": n,
           "ctx": ctx, "trial": trial, "seed": seed, "books": names, "env": be.static_env(model), "options": opts}
    try:
        t0 = time.time()
        r = post("/api/chat", {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, "think": "low" if oss else False, "options": opts})
        text, used = r.get("message", {}).get("content", ""), r.get("prompt_eval_count") or 0
        truncated = used >= ctx - 256 or used < len(prompt) / 7 or bool(r.get("done_reason") == "length" and used + (r.get("eval_count") or 0) >= ctx - 8)
        rec.update({"prompt_tokens": used, "truncated": truncated, "wall_s": round(time.time() - t0, 1), "done_reason": r.get("done_reason"),
                    "split": be.ps_split(model), "response": text[:8000], "thinking_chars": len(r.get("message", {}).get("thinking") or ""), **score(text, qs, planted)})
        rec["passed"] = rec["passed"] and not truncated
        rec["out_of_budget"] = bool(r.get("done_reason") == "length" and not rec.get("parsed"))
    except Exception as e:  # noqa
        rec.update({"error": str(e)[:300], "passed": False})
    append(out, rec)
    print(json.dumps({k: rec.get(k) for k in ("model", "step", "volumes", "trial", "prompt_tokens", "recall", "hallucinations", "miss", "truncated", "wall_s", "passed", "error")}), flush=True)
    return rec


def append(out, rec):
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + chr(10))


def usable(recs):
    """Relative rule, recall side: every answer complete, parsed and untruncated, and at least 90 percent recall pooled over the trials."""
    present = [x for r in recs for x in r.get("items", []) if x["want"] != ABSENT]
    complete = all(r.get("parsed") and not r.get("truncated") and not r.get("unanswered") for r in recs)
    return bool(complete and present and sum(x["outcome"] == "correct" for x in present) / len(present) >= 0.9)


def totals(recs):
    return sum(r.get("hallucinations", 0) for r in recs), sum(len(r.get("items", [])) for r in recs)


def run(model, books, step, top, trials, out):
    limit = model_max(model)
    subprocess.run(["ollama", "stop", model], capture_output=True)
    base = [one(model, books, 1, BASE_STEP, t, 100 + t, BASE_STEP + 4096, BASE_STEP, out) for t in range(trials)]
    h0, n0 = totals(base)
    if not n0:
        fail(f"no scorable baseline for {model}", base[-1].get("error", "answers did not parse"))
    strict = relative = 0
    over = sum(bool(r.get("out_of_budget")) for r in base)
    strict_on = relative_on = True
    for n in range(1, top // step + 1):
        ctx = n * step + 4096
        if limit and ctx > limit:
            break
        recs = [one(model, books, n, step, t, 1000 * n + t, ctx, step, out) for t in range(trials)]
        h, q = totals(recs)
        over += sum(bool(r.get("out_of_budget")) for r in recs)
        p = p_higher(h, q, h0, n0) if q else 0.0
        tokens = min(r.get("prompt_tokens") or 0 for r in recs)
        strict_on = strict_on and all(r["passed"] and not r.get("hallucinations") for r in recs)
        relative_on = relative_on and usable(recs) and p >= 0.05
        strict, relative = tokens if strict_on else strict, tokens if relative_on else relative
        if not (strict_on or relative_on):
            break
    summary = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "test": "context-books-summary", "version": "0.4", "profile": LABEL, "model": model, "step": step, "max": top,
               "trials": trials, "baseline_hallucinations": h0, "baseline_answers": n0, "effective_strict_tokens": strict,
               "effective_relative_tokens": relative, "out_of_budget_runs": over, "env": be.static_env(model)}
    append(out, summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "env"}), flush=True)
    subprocess.run(["ollama", "stop", model], capture_output=True)


def selftest():
    rnd = random.Random(0)
    books = [(f"b{i}", "\n\n".join(" ".join(rnd.choice(["sea", "road", "house", "night"]) for _ in range(60)) for _ in range(400))) for i in range(3)]
    for n in (1, 3, 6):
        prompt, qs, planted, _ = build(books, n, 4096, 7)
        assert all(want == ABSENT or want in prompt for _, want, _ in qs)
        perfect = {str(i + 1): w for i, (_, w, _) in enumerate(qs)}
        assert score(json.dumps(perfect), qs, planted)["passed"]
        bad = {k: ("0000-ZZ" if v == ABSENT else v) for k, v in perfect.items()}
        s = score(json.dumps(bad), qs, planted)
        assert s["answered_absent"] == 8 and not s["passed"]
        shy = score(json.dumps({k: ABSENT for k in perfect}), qs, planted)
        assert shy["hallucinations"] == 0 and shy["recall"] == 0 and not shy["passed"]
        assert not score("no json here", qs, planted)["passed"]
    assert p_higher(2, 40, 2, 40) > 0.5 and p_higher(12, 40, 1, 40) < 0.05
    print(json.dumps({"selftest": "ok"}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--step", type=int, default=16384)
    ap.add_argument("--max", type=int, default=131072)
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--out", default=str(ROOT / "results" / "v2" / "context_books.jsonl"))
    ap.add_argument("--opts", default="", help="JSON sampling overrides, e.g. vendor settings")
    ap.add_argument("--profile", default="standard")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    global LABEL
    LABEL = a.profile
    OVERRIDES.update(json.loads(a.opts) if a.opts else {})
    if a.selftest:
        return selftest()
    if a.fetch:
        fetch()
    if a.models:
        books = load_books()
        for m in a.models.split(","):
            run(m, books, a.step, a.max, a.trials, Path(a.out))


if __name__ == "__main__":
    main()
