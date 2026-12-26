"""Search and fetch for research tests, and nothing else (TinyFish's free, non-interactive calls).

The model never gets a shell or the CLI: it can only call these two tools, within per-attempt caps.
Every call and result is appended to a log, so a run can be audited or replayed.

Usage: python -I research_tools.py --selftest
"""
import argparse, json, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlsplit

LIMITS = {"search": 10, "fetch": 15}
MAX_CHARS = 12000  # per result, so a few pages still fit in a 32K context
TOOLS = [
    {"type": "function", "function": {"name": "search", "description": "Search the web.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "fetch", "description": "Read one public web page as markdown.",
        "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
]


def cli():
    """[node, script]: skip the Windows .cmd shim, where cmd.exe would interpret model-written text."""
    shim = shutil.which("tinyfish")
    if not shim:
        raise SystemExit("tinyfish CLI not found")
    pkg = Path(shim).parent / "node_modules" / "@tiny-fish" / "cli"
    if not pkg.exists():
        return [str(Path(shim).resolve())]
    entry = json.loads((pkg / "package.json").read_text(encoding="utf-8"))["bin"]
    return [shutil.which("node"), str(pkg / (entry if isinstance(entry, str) else entry["tinyfish"]))]


class Research:
    def __init__(self, log, replay=None):
        self.log, self.used = Path(log), {k: 0 for k in LIMITS}
        self.replay = {}
        if replay:  # reuse recorded results so every model sees the same web
            for line in Path(replay).read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                self.replay[(r["tool"], r["arg"])] = r["result"]

    def call(self, tool, args):
        if tool not in LIMITS:
            return f"error: unknown tool {tool}"
        arg = str(args.get("query" if tool == "search" else "url", "")).strip()
        if not arg or len(arg) > 500 or arg.startswith("-"):
            return "error: invalid argument"
        if tool == "fetch" and urlsplit(arg).scheme not in ("http", "https"):
            return "error: only http and https URLs"
        if self.used[tool] >= LIMITS[tool]:
            return f"error: {tool} limit of {LIMITS[tool]} reached"
        self.used[tool] += 1
        result = self.replay.get((tool, arg)) or self._run(tool, arg)
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "tool": tool, "arg": arg, "result": result}) + "\n")
        return result

    def _run(self, tool, arg):
        cmd = ["search", "query", "--", arg] if tool == "search" else ["fetch", "content", "get", "--format", "markdown", "--", arg]
        try:
            r = subprocess.run(cli() + cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        except subprocess.TimeoutExpired:
            return "error: timeout"
        return (r.stdout if r.returncode == 0 else "error: " + (r.stderr or r.stdout))[:MAX_CHARS]


def selftest():
    with tempfile.TemporaryDirectory() as d:
        r = Research(Path(d) / "log.jsonl")
        assert r.call("agent", {}).startswith("error: unknown")
        assert r.call("fetch", {"url": "file:///c:/x"}).startswith("error: only")
        assert r.call("search", {"query": "--help"}) == "error: invalid argument"
        r.used["search"] = LIMITS["search"]
        assert "limit" in r.call("search", {"query": "x"})
    print("guards ok; cli:", cli()[-1])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true", required=True)
    ap.parse_args()
    selftest()
