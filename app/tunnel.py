"""
Public link for players, using a free Cloudflare "Quick Tunnel".

Why: school/campus Wi-Fi often stops devices from reaching each other, so
phones can't open the game on the host's computer directly. A Cloudflare
Quick Tunnel gives the game a temporary public https address (like
https://some-random-words.trycloudflare.com) that works from any Wi-Fi or
phone data. No Cloudflare account is needed.

How it works: when the game starts, we run the `cloudflared` program in the
background, read the link it prints, and the host screen's QR code uses it.
The link changes every time the game starts, and stops working when the
game stops. If cloudflared isn't installed, or the network blocks it, the
game still works on the local network and the host screen says why.

Settings (environment variables, e.g. in PyCharm's Run configuration):
    TUNNEL=off            don't start the public link
    CLOUDFLARED_PATH=...  full path to cloudflared if it isn't found automatically
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time

_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
CONNECT_TIMEOUT = 45  # seconds to wait for Cloudflare before giving up

_lock = threading.Lock()
_state = {"status": "off", "url": None, "message": "The public link is turned off."}
_proc = None


def status():
    """{'status': off|missing|starting|ready|failed, 'url': str|None, 'message': str}"""
    with _lock:
        return dict(_state)


def public_url():
    """The tunnel's https address once it is connected, else None."""
    with _lock:
        return _state["url"] if _state["status"] == "ready" else None


def _set(**kw):
    with _lock:
        _state.update(kw)


def disable(reason):
    _set(status="off", url=None, message=reason)


def enabled():
    return os.environ.get("TUNNEL", "on").strip().lower() not in ("off", "0", "false", "no")


def find_cloudflared():
    """Locate the cloudflared program (PATH, the usual install folders, or CLOUDFLARED_PATH)."""
    override = os.environ.get("CLOUDFLARED_PATH", "").strip().strip('"')
    if override:
        return override if os.path.isfile(override) else None
    found = shutil.which("cloudflared")
    if found:
        return found
    candidates = []
    if sys.platform.startswith("win"):
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                candidates.append(os.path.join(base, "cloudflared", "cloudflared.exe"))
        # winget installs a shortcut here
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(os.path.join(local, "Microsoft", "WinGet", "Links", "cloudflared.exe"))
    else:
        candidates += ["/opt/homebrew/bin/cloudflared",   # Homebrew on Apple Silicon Macs
                       "/usr/local/bin/cloudflared", "/usr/bin/cloudflared",
                       os.path.expanduser("~/cloudflared"), os.path.expanduser("~/.local/bin/cloudflared")]
    # a copy dropped into the tools/ folder (project folder, or next to the .exe) also works
    from .paths import TOOLS_DIR
    candidates.append(os.path.join(TOOLS_DIR, "cloudflared.exe" if sys.platform.startswith("win") else "cloudflared"))
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


# ---------- make sure cloudflared stops when the game stops ----------

def _tie_to_parent_windows(proc):
    """Windows: put cloudflared in a 'job' that is closed (killing it) when Python exits,
    even if PyCharm's Stop button kills Python abruptly."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class EXTENDED(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.OpenProcess.restype = wintypes.HANDLE
        job = k32.CreateJobObjectW(None, None)
        info = EXTENDED()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        handle = k32.OpenProcess(0x0101, False, proc.pid)  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
        k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(handle))
        _tie_to_parent_windows.job = job  # keep the job handle open for as long as Python runs
    except Exception:
        pass  # worst case cloudflared keeps running until closed in Task Manager


def _die_with_parent_linux():
    """Linux (Raspberry Pi): ask the kernel to stop cloudflared if Python exits."""
    try:
        import ctypes
        import signal
        ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except Exception:
        pass


def stop():
    global _proc
    if status()["status"] in ("starting", "ready"):          # normal shutdown, not a failure
        _set(status="off", url=None, message="The public link was stopped.")
    p, _proc = _proc, None
    if p and p.poll() is None:
        try:
            p.terminate()
            p.wait(timeout=5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


# ---------- start ----------

def start(port):
    """Start the public link in the background. Returns immediately."""
    global _proc
    if not enabled():
        _set(status="off", url=None, message="The public link is turned off (TUNNEL=off).")
        return
    exe = find_cloudflared()
    if not exe:
        _set(status="missing", url=None,
             message="cloudflared isn't installed, so there's no public link. See the README to install it.")
        print("[public link] cloudflared not found - players must be on the same network. See README.")
        return

    _set(status="starting", url=None, message="Starting the public link…")
    cmd = [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"]
    kwargs = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                  text=True, encoding="utf-8", errors="replace", bufsize=1)
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    else:
        kwargs["preexec_fn"] = _die_with_parent_linux
    try:
        _proc = subprocess.Popen(cmd, **kwargs)
    except OSError as e:
        _set(status="failed", message=f"Couldn't run cloudflared ({e}).")
        return
    if sys.platform.startswith("win"):
        _tie_to_parent_windows(_proc)
    import atexit
    atexit.register(stop)

    threading.Thread(target=_watch, args=(_proc,), daemon=True).start()
    threading.Thread(target=_timeout, args=(_proc,), daemon=True).start()


def _watch(proc):
    """Read cloudflared's output: grab the link, notice when it's connected or fails."""
    url, last_error = None, ""
    for line in proc.stdout:
        line = line.strip()
        m = _URL_RE.search(line)
        if m and not url:
            url = m.group(0)
            _set(url=url)
        low = line.lower()
        if " err " in f" {low} " or "error" in low or low.startswith("failed") or " failed " in low:
            last_error = line
        # cloudflared prints "Registered tunnel connection" once Cloudflare can reach us
        if url and "Registered tunnel connection" in line and status()["status"] != "ready":
            _set(status="ready", url=url, message="Players can join from any Wi-Fi or phone data.")
            print(f"[public link] ready: {url}")
    # cloudflared exited (keep a more specific message that's already there)
    if status()["status"] in ("starting", "ready"):
        hint = _explain(last_error)
        _set(status="failed", url=None, message=f"Couldn't start the public link. {hint}")
        print(f"[public link] not available. {hint}")
        if last_error:
            print(f"[public link] cloudflared said: {last_error}")


def _timeout(proc):
    deadline = time.time() + CONNECT_TIMEOUT
    while time.time() < deadline:
        if status()["status"] != "starting" or proc.poll() is not None:
            return
        time.sleep(1)
    if status()["status"] == "starting":
        _set(status="failed", url=None,
             message="Couldn't connect to Cloudflare. This network may block it; try another network or a phone hotspot.")
        print("[public link] couldn't connect to Cloudflare in time - this network may block it.")
        stop()


def _explain(err):
    e = err.lower()
    if "429" in e or "too many requests" in e:
        return "Cloudflare is limiting new links right now; wait a minute and restart the game."
    if any(w in e for w in ("dial", "timeout", "connection refused", "no such host", "network is unreachable",
                            "quic", "lookup", "tls", "certificate", "connection reset")):
        return "This network seems to block Cloudflare; try another network or a phone hotspot."
    return "Restart the game to try again."
