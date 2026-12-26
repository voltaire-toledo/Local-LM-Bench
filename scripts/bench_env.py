"""Shared environment/power capture for all benchmark scripts."""
import hashlib, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IS_MAC = sys.platform == "darwin"
# Runtime switch (schema v3): BENCH_RUNTIME=mlx-lm points every runner at scripts/mlx_shim.py, an Ollama-compatible subset.
RUNTIME = os.environ.get("BENCH_RUNTIME", "ollama")
# BENCH_RUNTIME=llama.cpp points them at scripts/llamacpp_shim.py (TASK-3).
FORMAT = {"ollama": "gguf", "mlx-lm": "mlx", "llama.cpp": "gguf", "lmstudio": "gguf"}.get(RUNTIME, "unknown")
API = os.environ.get("BENCH_API", {"mlx-lm": "http://localhost:11435", "llama.cpp": "http://localhost:11436", "lmstudio": "http://localhost:11438"}.get(RUNTIME, "http://localhost:11434"))


def _sysctl(name):
    try:
        return subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def mac_profile():
    """Chip and unified memory of this Mac (empty dict elsewhere)."""
    if not IS_MAC:
        return {}
    chip = _sysctl("machdep.cpu.brand_string")
    mem = _sysctl("hw.memsize")
    return {"chip": chip, "mem_gb": round(int(mem) / 2**30) if mem.isdigit() else None, "cores": _sysctl("hw.ncpu")}


def _hw_id():
    if not IS_MAC:
        return "win-rtx3060-12g"
    p = mac_profile()
    chip = re.sub(r"[^a-z0-9]+", "-", p.get("chip", "").lower().replace("apple", "")).strip("-") or "unknown"
    return f"mac-{chip}-{p.get('mem_gb')}g"


HW_ID = _hw_id()  # quality is keyed by model+quant; speed by this id (machine) and power setting
HARNESS_VERSION = "2"  # bump when checkers or runners change
_digests = {}


def _smi(fields):
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        return [x.strip() for x in out.strip().split(",")]
    except Exception:
        return []


def gpu_now():
    v = _smi("power.draw,power.limit,temperature.gpu,clocks.gr,memory.used")
    try:
        return {"power_w": float(v[0]), "power_limit_w": float(v[1]), "temp_c": float(v[2]), "clock_mhz": float(v[3]), "vram_mib": float(v[4])}
    except Exception:
        return {}


def gpu_procs():
    """Other processes holding GPU memory (detects STT apps, browsers, etc. that skew results)."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"], capture_output=True, text=True, timeout=10).stdout
        return [x.strip() for x in out.strip().splitlines() if x.strip() and "ollama" not in x.lower() and "llama-server" not in x.lower()]
    except Exception:
        return []


def throttle_counters():
    """Cumulative microseconds spent in each throttle reason (diff two reads to get a run's share)."""
    try:
        out = subprocess.run(["nvidia-smi", "-q", "-d", "PERFORMANCE"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return {}
    res = {}
    for name in ("SW Power Capping", "SW Thermal Slowdown", "HW Thermal Slowdown", "HW Power Brake Slowdown"):
        m = re.search(name + r"\s*:\s*(\d+) us", out)
        if m:
            res[name] = int(m.group(1))
    return res


def ollama_version():
    try:
        with urllib.request.urlopen(API + "/api/version", timeout=5) as r:
            return json.load(r)["version"]
    except Exception:
        return None


def digest(model):
    if not _digests:
        try:
            with urllib.request.urlopen(API + "/api/tags", timeout=5) as r:
                for m in json.load(r)["models"]:
                    _digests[m["name"]] = (m["digest"][:12], m.get("details", {}).get("quantization_level"), m.get("details", {}).get("parameter_size"))
        except Exception:
            pass
    return _digests.get(model, (None, None, None))


def prompts_hash():
    p = ROOT / "prompts" / "prompts.json"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.exists() else None


def ollama_ram_mb():
    if IS_MAC:
        try:
            out = subprocess.run(["ps", "-axo", "rss=,comm="], capture_output=True, text=True, timeout=20).stdout
            kb = sum(int(l.split(None, 1)[0]) for l in out.splitlines() if "ollama" in l.lower() and l.split(None, 1)[0].isdigit())
            return round(kb / 1024) if kb else None
        except Exception:
            return None
    try:
        out =subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process {'llama-server' if RUNTIME in ('llama.cpp', 'lmstudio') else 'ollama*'} -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum).Sum"], capture_output=True, text=True, timeout=20).stdout.strip()
        return round(int(out) / 1048576) if out else None
    except Exception:
        return None


def ps_split(model):
    """CPU/GPU split from `ollama ps`, matching the exact model name only. MLX: always GPU; size is peak unified memory."""
    if RUNTIME in ("llama.cpp", "lmstudio"):  # layers on GPU, experts of the first --n-cpu-moe layers on CPU: no single percent split
        try:
            with urllib.request.urlopen(API + "/api/ps", timeout=5) as r:
                ps = json.load(r)
            return {"cpu": None, "gpu": None, "size_gb": None, "n_cpu_moe": ps.get("n_cpu_moe"), "server_ctx": ps.get("ctx")}
        except Exception:
            return None
    if RUNTIME == "mlx-lm":
        try:
            with urllib.request.urlopen(API + "/api/ps", timeout=5) as r:
                return {"cpu": 0, "gpu": 100, "size_gb": json.load(r).get("peak_gb")}
        except Exception:
            return None
    try:
        out = subprocess.run(["ollama", "ps"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return None
    for line in out.splitlines():
        if line.split() and line.split()[0] == model:
            m = re.search(r"(\d+)%/(\d+)% CPU/GPU", line)
            size = re.search(r"(\d+(?:\.\d+)?) (GB|MB)", line)
            gb = (float(size.group(1)) / (1 if size.group(2) == "GB" else 1024)) if size else None
            if m:
                return {"cpu": int(m.group(1)), "gpu": int(m.group(2)), "size_gb": gb}
            if "100% GPU" in line:
                return {"cpu": 0, "gpu": 100, "size_gb": gb}
            if "100% CPU" in line:
                return {"cpu": 100, "gpu": 0, "size_gb": gb}
    return None


def unload(model):
    """Free the model between runs (no prompt cache carried over). Ollama: `ollama stop`; llama.cpp shim: cache is off per request."""
    if RUNTIME == "ollama":
        subprocess.run(["ollama", "stop", model], capture_output=True)


def record_line(rec):
    """One JSONL line, with the local account name removed from home-folder paths (public repo)."""
    user = re.escape(Path.home().name)
    return re.sub(r"(?i)(users(?:\\+|/+))" + user + r"\b", r"\1<user>", json.dumps(rec)) + "\n"


def results_dir():
    """Where runners write. Set BENCH_RESULTS to keep a round separate from published records (never mix power limits)."""
    root = Path(__file__).resolve().parent.parent
    d = Path(os.environ["BENCH_RESULTS"]) if os.environ.get("BENCH_RESULTS") else root / "results"
    d = d if d.is_absolute() else root / d
    d.mkdir(parents=True, exist_ok=True)
    return d


def with_profile(model, body):
    """Apply models/run_options.json when BENCH_PROFILE is set. Returns (body, timeout seconds or None, fields to record)."""
    profile = os.environ.get("BENCH_PROFILE")
    if not profile:
        return body, None, {}
    if not os.environ.get("BENCH_RESULTS"):
        raise SystemExit(json.dumps({"error": "refused", "why": "BENCH_PROFILE needs BENCH_RESULTS so profiled runs never enter published results"}))
    cfg = json.loads((Path(__file__).resolve().parent.parent / "models" / "run_options.json").read_text(encoding="utf-8"))
    layers = [cfg["_all"], cfg["models"].get(model, {})]
    if profile != "standard":
        layers.append(cfg["profiles"][profile].get(model, {}))
    body = {**body, "options": dict(body["options"])}
    timeout = None
    for layer in layers:
        body["options"].update(layer.get("options", {}))
        if "num_predict_min" in layer:
            body["options"]["num_predict"] = max(body["options"].get("num_predict", 0), layer["num_predict_min"])
        if "think" in layer:
            body["think"] = layer["think"]
        timeout = layer.get("timeout", timeout)
    return body, timeout, {"profile": profile, "ctx": body["options"].get("num_ctx"), "options": body["options"], "think": body.get("think")}


def static_env(model=None):
    g = gpu_now()
    d = digest(model) if model else (None, None, None)
    env = {"hw": HW_ID, "power_limit_w": g.get("power_limit_w"), "ollama": ollama_version(), "harness": HARNESS_VERSION,
           "prompts_hash": prompts_hash(), "digest": d[0], "quant": d[1], "params": d[2], "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "runtime": RUNTIME, "format": FORMAT}  # schema v3 (TASK-3)
    if IS_MAC:
        env["mac"] = mac_profile()  # Macs have no software power limit; power fields stay empty unless measured separately
    return env


class PowerSampler:
    """Background sampler of GPU power/clock/temp/VRAM while a request runs."""
    def __init__(self, interval=0.5):
        import threading
        self.interval, self.samples, self._stop = interval, [], threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            s = gpu_now()
            if s:
                self.samples.append(s)
            self._stop.wait(self.interval)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self._t.join(timeout=5)

    def summary(self):
        if not self.samples:
            return {}
        pw = [s["power_w"] for s in self.samples]
        return {"power_avg_w": round(sum(pw) / len(pw), 1), "power_max_w": max(pw), "clock_avg_mhz": round(sum(s["clock_mhz"] for s in self.samples) / len(self.samples)),
                "temp_max_c": max(s["temp_c"] for s in self.samples), "vram_peak_mib": max(s["vram_mib"] for s in self.samples), "n_samples": len(self.samples)}
