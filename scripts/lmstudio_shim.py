"""Ollama-compatible subset over LM Studio's server, so the same runners measure LM Studio (TASK-4).

Run:  lms server start -p 11437   (ports 1061-1660 are reserved by Windows on the test machine), then
      python scripts/lmstudio_shim.py
Then run any runner with BENCH_RUNTIME=lmstudio. Endpoints as scripts/llamacpp_shim.py.
Settings are LM Studio defaults (automatic GPU offload, default parallel slots, default KV cache), except, on purpose:
- context: loaded at max(32768, requested num_ctx) with `lms load -c`, reloading only to grow (LM Studio's default 4096 would truncate tests);
- thinking: off when the runner asks for think false (reasoning_effort "none"), as on every other runtime;
- sampling comes from each request.
Timing: LM Studio's generation_time includes prompt processing, so eval_duration = generation_time - time_to_first_token
(fixed 2026-12-10; earlier lmstudio records understate gen_tps), prompt_eval_duration = time to first token.
Failures return HTTP 500 with JSON {"error": "..."}.
"""
import json, os, subprocess, sys, threading, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llamacpp_shim as base  # noqa: E402  (reuses message conversion and the HTTP handler)

PORT = int(os.environ.get("SHIM_PORT", "11438"))
LMS_API = os.environ.get("LMS_API", "http://127.0.0.1:11437")
LMS = str(Path.home() / ".lmstudio" / "bin" / "lms.exe")
IDENT = "qwen36-lms"
MODELS = {"qwen3.6:35b-a3b-UD-IQ4_XS-lmstudio": {"key": "qwen3.6-35b-a3b", "sha": base.MODELS["qwen3.6:35b-a3b-UD-IQ4_XS-llamacpp"]["sha"],
                                                 "quant": "UD-IQ4_XS", "params": "35B-A3B", "ctx": 32768, "ctx_max": 262144}}
_st = {"ctx": None, "runtime": None}
_lock = threading.Lock()


def lms(*args, timeout=900):
    r = subprocess.run([LMS, *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"lms {' '.join(args)} failed: {(r.stderr or r.stdout)[-400:]}")
    return r.stdout


def loaded_ctx():
    try:
        with urllib.request.urlopen(f"{LMS_API}/api/v0/models/{IDENT}", timeout=10) as r:
            m = json.load(r)
        return m.get("loaded_context_length") if m.get("state") == "loaded" else None
    except Exception:
        return None


def ensure(name, want):
    m = MODELS[name]
    ctx = max(m["ctx"], int(want or 0))
    if ctx > m["ctx_max"]:
        raise ValueError(f"num_ctx {ctx} above model maximum {m['ctx_max']}")
    cur = loaded_ctx()  # ask every time: LM Studio can drop the model (seen 2026-12-10 after an HTTP 500 at 81k)
    if cur and cur >= ctx:
        _st["ctx"] = cur
        return 0.0
    import time
    t0 = time.time()
    try:
        lms("unload", IDENT, timeout=120)
    except Exception:
        pass
    lms("load", m["key"], "-c", str(ctx), "--identifier", IDENT, "-y")
    _st["ctx"] = ctx
    return time.time() - t0


def chat(body):
    name = body["model"]
    if name not in MODELS:
        raise ValueError(f"unknown model {name}")
    o = body.get("options", {})
    with _lock:
        load_s = ensure(name, o.get("num_ctx"))
        req = {"model": IDENT, "messages": base.to_openai(body["messages"]), "max_tokens": int(o.get("num_predict", 512)), "stream": False}
        if not body.get("think"):
            req["reasoning_effort"] = "none"
        req.update({v: o[k] for k, v in base.SAMPLING.items() if k in o})
        if body.get("tools"):
            req["tools"] = body["tools"]
        r = urllib.request.Request(f"{LMS_API}/api/v0/chat/completions", json.dumps(req).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=7200) as resp:
            res = json.load(resp)
    ch = res["choices"][0]
    msg = ch.get("message", {})
    calls = []
    for c in msg.get("tool_calls") or []:
        a = c["function"].get("arguments") or "{}"
        try:
            a = json.loads(a) if isinstance(a, str) else a
        except Exception:
            a = {"_raw": a}
        calls.append({"function": {"name": c["function"]["name"], "arguments": a}})
    u, s = res.get("usage", {}), res.get("stats", {})
    _st["runtime"] = res.get("runtime", {})
    return {"model": name, "message": {"role": "assistant", "content": msg.get("content") or "", "thinking": msg.get("reasoning_content") or "", **({"tool_calls": calls} if calls else {})},
            "done": True, "done_reason": "length" if ch.get("finish_reason") == "length" else "stop",
            "load_duration": int(load_s * 1e9), "prompt_eval_count": u.get("prompt_tokens", 0), "prompt_eval_duration": int(s.get("time_to_first_token", 0) * 1e9),
            "eval_count": u.get("completion_tokens", 0), "eval_duration": int(max(s.get("generation_time", 0) - s.get("time_to_first_token", 0), 0) * 1e9), "server_ctx": _st["ctx"]}


class H(base.H):
    def do_GET(self):
        if self.path == "/api/version":
            rt = _st["runtime"] or {}
            return self._send(200, {"version": f"lmstudio {rt.get('name', '?')} {rt.get('version', '?')}"})
        if self.path == "/api/tags":
            return self._send(200, {"models": [{"name": n, "digest": m["sha"], "details": {"quantization_level": m["quant"], "parameter_size": m["params"]}} for n, m in MODELS.items()]})
        if self.path == "/api/ps":
            return self._send(200, {"model": IDENT, "ctx": _st["ctx"], "n_cpu_moe": "lmstudio-default"})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                return self._send(200, {"model_info": {"qwen35moe.context_length": MODELS[body["model"]]["ctx_max"]}})
            if self.path == "/api/unload":
                return self._send(200, {"ok": True})
            if self.path != "/api/chat" or body.get("stream"):
                return self._send(400, {"error": "only POST /api/chat with stream false"})
            self._send(200, chat(body))
        except Exception as e:
            self._send(500, {"error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    if not Path(LMS).exists():
        print(json.dumps({"status": "fail", "reason": "lms CLI not found", "path": LMS}), flush=True)
        sys.exit(1)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.daemon_threads = True
    print(json.dumps({"status": "ready", "port": PORT, "lmstudio_api": LMS_API}), flush=True)
    srv.serve_forever()
