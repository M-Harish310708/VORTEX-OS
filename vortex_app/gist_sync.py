import os, json, threading, urllib.request

TOKEN = os.environ.get("GIST_TOKEN", "").strip()
if not TOKEN and os.path.exists(".vortex_gist_token"):
    TOKEN = open(".vortex_gist_token", encoding="utf-8").read().strip()

API_BASE = "".join(["https://", "https://github.com", "/gists"])
STATE_FILES = ["vortex_quests.json", "vortex_memory.json"]
APP_FILES = ["checkins.json", "expenses.json"]
_gist_id_cache = os.environ.get("GIST_ID", "").strip()
_lock = threading.Lock()

def _gh_req(url, method="GET", payload=None):
    headers = {
        "Authorization": f"token {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "VORTEX-OS-Sync"
    }
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

def _find_or_create_gist():
    global _gist_id_cache
    if not TOKEN:
        return ""
    if _gist_id_cache:
        return _gist_id_cache
    gists = _gh_req(API_BASE)
    for g in gists:
        if g.get("description") == "VORTEX_OS_PRIVATE_STATE":
            _gist_id_cache = g["id"]
            return _gist_id_cache
    created = _gh_req(API_BASE, method="POST", payload={
        "description": "VORTEX_OS_PRIVATE_STATE",
        "public": False,
        "files": {"vortex_sync_meta.json": {"content": json.dumps({"init": True})}}
    })
    _gist_id_cache = created["id"]
    return _gist_id_cache

def pull_state():
    if not TOKEN:
        return False
    try:
        gid = _find_or_create_gist()
        if not gid:
            return False
        data = _gh_req(f"{API_BASE}/{gid}")
        files = data.get("files", {})
        for fn in STATE_FILES:
            if fn in files and files[fn].get("content"):
                with open(fn, "w", encoding="utf-8") as f:
                    f.write(files[fn]["content"])
        for fn in APP_FILES:
            if fn in files and files[fn].get("content"):
                os.makedirs("vortex_app", exist_ok=True)
                with open(os.path.join("vortex_app", fn), "w", encoding="utf-8") as f:
                    f.write(files[fn]["content"])
        return True
    except Exception:
        return False

def _push_worker():
    if not TOKEN:
        return
    with _lock:
        try:
            gid = _find_or_create_gist()
            if not gid:
                return
            payload_files = {}
            for fn in STATE_FILES:
                if os.path.exists(fn):
                    payload_files[fn] = {"content": open(fn, encoding="utf-8").read()}
            for fn in APP_FILES:
                p = os.path.join("vortex_app", fn)
                if os.path.exists(p):
                    payload_files[fn] = {"content": open(p, encoding="utf-8").read()}
            if payload_files:
                _gh_req(f"{API_BASE}/{gid}", method="PATCH", payload={"files": payload_files})
        except Exception:
            pass

def push_state_async():
    if TOKEN:
        threading.Thread(target=_push_worker, daemon=True).start()
