"""Ollama-compatible subset over llama-server (llama.cpp), so the same runners measure llama.cpp builds (TASK-3).

Run:  python scripts/llamacpp_shim.py            (starts and manages llama-server itself)
Then run any runner with BENCH_RUNTIME=llama.cpp. Endpoints: /api/version, /api/tags, /api/ps, /api/show, POST /api/chat (stream false, tools).
Server flags are fixed per model in MODELS (the lead's flags, 2026-12-10). Differences from Ollama, recorded on purpose:
- llama-server context is fixed at start: the server runs at max(base ctx, requested num_ctx) and restarts only to grow;
  the context actually allocated is returned as "server_ctx" in every reply.
- Sampling comes from each request (temperature, seed, top_p, top_k, min_p, penalties), so one server serves both profiles.
- Prompt cache is off per request (cache_prompt false), standing in for `ollama stop` between runs.
Failures return HTTP 500 with JSON {"error": "..."}.
"""
import json, os, subprocess, sys, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("SHIM_PORT", "11436"))
SRV_PORT = int(os.environ.get("LLAMA_PORT", "18080"))  # 8080 is taken by wslrelay on the test machine
BUILD = "b13132"
EXE = ROOT / ".local" / "llamacpp" / BUILD / "llama-server.exe"
GG = ROOT / ".local" / "gguf" / "qwen3.6-35b-a3b"
# alias -> settings. Alias keeps the "qwen3.6:" family prefix so runner rules match.
MODELS = {
    "qwen3.6:35b-a3b-UD-IQ4_XS-llamacpp": {
        "file": GG / "Qwen3.6-35B-A3B-UD-IQ4_XS.gguf", "sha": "649d7508507b84638732c4f52c24c8b15843c6dca2f3ff793ae07c14a67ebbb3",
        "quant": "UD-IQ4_XS", "params": "35B-A3B", "ctx": 32768, "ctx_max": 262144,
        "args": ["--mmproj", str(GG / "mmproj-F16.gguf"), "--no-mmproj-offload", "-ngl", "99", "--n-cpu-moe", "28",
                 "-ctk", "q8_0", "-ctv", "q8_0", "--jinja", "--reasoning", "off"],
    },
}
_srv = {"proc": None, "model": None, "ctx": None, "load_s": 0.0}
_lock = threading.Lock()


def _get(path, timeout=5):
    with urllib.request.urlopen(f"http://127.0.0.1:{SRV_PORT}{path}", timeout=timeout) as r:
        return json.load(r)


def stop():
    p = _srv["proc"]
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()
    _srv.update(proc=None, model=None, ctx=None)


def ensure(name, want_ctx):
    """Start llama-server for name with ctx >= want_ctx. Returns load seconds (0 if reused)."""
    m = MODELS[name]
    ctx = max(m["ctx"], int(want_ctx or 0))
    if ctx > m["ctx_max"]:
        raise ValueError(f"num_ctx {ctx} above model maximum {m['ctx_max']}")
    p = _srv["proc"]
    if p and p.poll() is None and _srv["model"] == name and _srv["ctx"] >= ctx:
        return 0.0
    stop()
    log = open(ROOT / ".local" / "logs" / "llama-server.log", "a", encoding="utf-8")
    log.write(f"\n=== {time.strftime('%Y-%m-%dT%H:%M:%S')} start {name} ctx={ctx}\n"); log.flush()
    cmd = [str(EXE), "-m", str(m["file"]), *m["args"], "-c", str(ctx), "--host", "127.0.0.1", "--port", str(SRV_PORT), "-np", "1"]
    t0 = time.time()
    _srv["proc"] = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    while time.time() - t0 < 600:
        if _srv["proc"].poll() is not None:
            raise RuntimeError(f"llama-server exited with code {_srv['proc'].returncode}; see .local/logs/llama-server.log")
        try:
            if _get("/health").get("status") == "ok":
                _srv.update(model=name, ctx=ctx, load_s=time.time() - t0)
                return _srv["load_s"]
        except Exception:
            pass
        time.sleep(1)
    stop()
    raise RuntimeError("llama-server not healthy after 600 s")


def to_openai(msgs):
    """Ollama message shapes -> OpenAI shapes (string arguments, call ids, tool_call_id)."""
    out, pending = [], []
    for i, m in enumerate(msgs):
        m = dict(m)
        if m.get("tool_calls"):
            calls = []
            for j, c in enumerate(m["tool_calls"]):
                cid = f"call_{i}_{j}"
                a = c["function"].get("arguments", {})
                calls.append({"id": cid, "type": "function", "function": {"name": c["function"]["name"], "arguments": a if isinstance(a, str) else json.dumps(a)}})
                pending.append(cid)
            m["tool_calls"] = calls
            m.setdefault("content", "")
        elif m.get("role") == "tool":
            m.pop("tool_name", None)
            m["tool_call_id"] = pending.pop(0) if pending else "call_unknown"
        m.pop("images", None)
        m.pop("thinking", None)
        out.append(m)
    return out


SAMPLING = {"temperature": "temperature", "seed": "seed", "top_p": "top_p", "top_k": "top_k", "min_p": "min_p",
            "repeat_penalty": "repeat_penalty", "presence_penalty": "presence_penalty", "frequency_penalty": "frequency_penalty", "stop": "stop"}


def chat(body):
    name = body["model"]
    if name not in MODELS:
        raise ValueError(f"unknown model {name}")
    o = body.get("options", {})
    with _lock:
        load_s = ensure(name, o.get("num_ctx"))
        req = {"messages": to_openai(body["messages"]), "max_tokens": int(o.get("num_predict", 512)), "cache_prompt": False,
               "chat_template_kwargs": {"enable_thinking": bool(body.get("think"))}, "stream": False}
        req.update({v: o[k] for k, v in SAMPLING.items() if k in o})
        if body.get("tools"):
            req["tools"] = body["tools"]
        r = urllib.request.Request(f"http://127.0.0.1:{SRV_PORT}/v1/chat/completions", json.dumps(req).encode(), {"Content-Type": "application/json"})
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
    t = res.get("timings", {})
    return {"model": name, "message": {"role": "assistant", "content": msg.get("content") or "", "thinking": msg.get("reasoning_content") or "", **({"tool_calls": calls} if calls else {})},
            "done": True, "done_reason": "length" if ch.get("finish_reason") == "length" else "stop",
            "load_duration": int(load_s * 1e9), "prompt_eval_count": t.get("prompt_n", 0), "prompt_eval_duration": int(t.get("prompt_ms", 0) * 1e6),
            "eval_count": t.get("predicted_n", 0), "eval_duration": int(t.get("predicted_ms", 0) * 1e6), "server_ctx": _srv["ctx"]}


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/version":
            return self._send(200, {"version": f"llama.cpp {BUILD}"})
        if self.path == "/api/tags":
            return self._send(200, {"models": [{"name": n, "digest": m["sha"], "details": {"quantization_level": m["quant"], "parameter_size": m["params"]}} for n, m in MODELS.items()]})
        if self.path == "/api/ps":
            return self._send(200, {"model": _srv["model"], "ctx": _srv["ctx"], "n_cpu_moe": 28})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                m = MODELS[body["model"]]
                return self._send(200, {"model_info": {"qwen35moe.context_length": m["ctx_max"]}})
            if self.path == "/api/unload":
                with _lock:
                    stop()
                return self._send(200, {"ok": True})
            if self.path != "/api/chat" or body.get("stream"):
                return self._send(400, {"error": "only POST /api/chat with stream false"})
            self._send(200, chat(body))
        except Exception as e:
            self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    missing = [str(p) for p in [EXE, *[m["file"] for m in MODELS.values()]] if not p.exists()]
    if missing:
        print(json.dumps({"status": "fail", "reason": "missing files", "files": missing}), flush=True)
        sys.exit(1)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.daemon_threads = True
    print(json.dumps({"status": "ready", "port": PORT, "llama_server_port": SRV_PORT}), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop()
