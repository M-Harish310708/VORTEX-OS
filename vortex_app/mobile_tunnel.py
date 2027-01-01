import os
import re
import time
import threading
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CF_EXE = os.path.join(BASE_DIR, "cloudflared.exe")
_tunnel_proc = None
_tunnel_url = ""

def get_tunnel_url():
    return _tunnel_url

def start_mobile_tunnel(port=8080, on_ready=None):
    global _tunnel_proc, _tunnel_url
    if _tunnel_url:
        return _tunnel_url
    if not os.path.exists(CF_EXE):
        return ""
    if _tunnel_proc is None or _tunnel_proc.poll() is not None:
        _tunnel_proc = subprocess.Popen(
            [CF_EXE, "tunnel", "--url", f"http://localhost:{port}", "--no-autoupdate"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        def _reader():
            global _tunnel_url
            for line in _tunnel_proc.stdout:
                m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                if m:
                    _tunnel_url = m.group(0)
                    print(f"[TUNNEL] Mobile HUD Live URL: {_tunnel_url}", flush=True)
                    if on_ready:
                        try:
                            on_ready(_tunnel_url)
                        except Exception:
                            pass
                    break
        threading.Thread(target=_reader, daemon=True).start()
    for _ in range(25):
        if _tunnel_url:
            return _tunnel_url
        time.sleep(0.4)
    return _tunnel_url
