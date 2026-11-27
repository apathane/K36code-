#!/usr/bin/env python3
"""budget-sense. `budget.py statusline` (statusLine command) | `budget.py hook` (all hook events)."""
import glob, json, os, re, subprocess, sys, time
CFG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
STATE = os.path.join(CFG, "state", "budget.json")
CONF = os.path.join(CFG, "state", "budget-sense.json")
SEEN = os.path.join(CFG, "state", "budget-seen.json")
STALE = 600

def load(p, d):
    try: return json.load(open(p))
    except Exception: return d

def save(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    t = p + ".tmp"; json.dump(d, open(t, "w")); os.replace(t, p)

def conf():
    c = {"weekly_stop": 40, "five_hour_pause": 90, "enforce_sessions": [],
         "allow_when_stopped": [r"HANDOFF\.md", r"^\s*git (add|commit|push|status|log|diff)", r"umbrel\.local/mcp/files/upload"]}
    c.update(load(CONF, {})); return c

def pct(rl, k):
    v = (rl or {}).get(k) or {}
    return v.get("used_percentage"), v.get("resets_at")

def statusline():
    raw = sys.stdin.read()
    try: d = json.loads(raw)
    except Exception: d = {}
    rl = d.get("rate_limits") or {}
    h5, r5 = pct(rl, "five_hour"); d7, r7 = pct(rl, "seven_day")
    ctx = (d.get("context_window") or {}).get("used_percentage")
    if rl or ctx is not None:
        prev = load(STATE, {})
        st = {"ts": time.time(), "five_hour": h5, "five_hour_resets": r5, "seven_day": d7, "seven_day_resets": r7}
        if h5 is None and d7 is None:  # keep last known limits
            for k in ("five_hour", "five_hour_resets", "seven_day", "seven_day_resets"): st[k] = prev.get(k)
        st["ctx"] = {**prev.get("ctx", {}), d.get("session_id", "?"): ctx}
        save(STATE, st)
    f = lambda v: "?" if v is None else f"{v:.0f}%"
    stop = conf()["weekly_stop"]
    col = "31" if (d7 or 0) >= stop else "33" if (d7 or 0) >= stop - 10 else "36"
    out = f"\033[{col}m5h {f(h5)} · 7d {f(d7)}\033[0m · ctx {f(ctx)}"
    for pat in ("caveman/caveman/*/src/hooks/caveman-statusline.sh", "ponytail/ponytail/*/hooks/ponytail-statusline.sh"):
        s = sorted(glob.glob(os.path.join(CFG, "plugins/cache", pat)))
        if s:
            try: out += " " + subprocess.run(["bash", s[-1]], input=raw, capture_output=True, text=True, timeout=2).stdout.strip()
            except Exception: pass
    print(out)

def emit(event, **kw):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, **kw}})); sys.exit(0)

def hook():
    try: h = json.load(sys.stdin)
    except Exception: sys.exit(0)
    ev, sid = h.get("hook_event_name", ""), h.get("session_id", "")
    c, st = conf(), load(STATE, {})
    fresh = st and time.time() - st.get("ts", 0) < STALE
    d7, h5 = st.get("seven_day"), st.get("five_hour")
    ctx = (st.get("ctx") or {}).get(sid)
    enforce = sid in c["enforce_sessions"] or "*" in c["enforce_sessions"]
    f = lambda v: "?" if v is None else f"{v:.0f}%"
    if not fresh or d7 is None:
        line = "budget: unknown (status line not reporting; check /usage)"
    else:
        line = f"budget: 7d {f(d7)}" + (f" (stop at {c['weekly_stop']}%)" if enforce else "") + f", 5h {f(h5)}, ctx {f(ctx)}"
        if h5 is not None and h5 >= c["five_hour_pause"]:
            line += f". 5h window nearly full: pause until {st.get('five_hour_resets')}"
    stopped = enforce and fresh and d7 is not None and d7 >= c["weekly_stop"]
    if ev == "PreToolUse":
        if not stopped: sys.exit(0)
        blob = json.dumps(h.get("tool_input", {}))
        cmd = (h.get("tool_input") or {}).get("command", "")
        if h.get("tool_name") in ("Read", "TaskStop") or any(re.search(p, cmd) or re.search(p, blob) for p in c["allow_when_stopped"]):
            sys.exit(0)
        emit(ev, permissionDecision="deny", permissionDecisionReason=
             f"budget-sense: weekly usage {f(d7)} >= {c['weekly_stop']}%. Write HANDOFF.md, git commit/push, upload to Umbrel, give a short summary, then stop.")
    if ev == "PostToolUse":
        seen = load(SEEN, {})
        key = [None if v is None else int(v // 5) for v in (d7, h5, ctx)]
        if seen.get(sid) == key and not stopped: sys.exit(0)
        seen[sid] = key; save(SEEN, seen)
    if stopped: line += ". STOP THRESHOLD REACHED: wrap up now."
    if ev in ("SessionStart", "UserPromptSubmit", "PostToolUse"):
        emit(ev, additionalContext=line)

if __name__ == "__main__":
    statusline() if sys.argv[1:2] == ["statusline"] else hook()
