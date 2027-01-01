import os, time, threading, json
from http.server import HTTPServer, BaseHTTPRequestHandler
from vortex_app import whatsapp_bridge, ai_brain, quests

class CloudHandler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path == "/qr.png" and os.path.exists("wa_qr.png"):
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.end_headers()
            self.wfile.write(open("wa_qr.png", "rb").read())
        elif self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ONLINE", "wa": whatsapp_bridge.get_wa_status()}).encode())
        else:
            from vortex_app.ui import HTML_PAGE
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))

if __name__ == "__main__":
    os.environ["VORTEX_HEADLESS"] = "1"
    threading.Thread(target=whatsapp_bridge.start_bridge, daemon=True).start()
    port = int(os.environ.get("PORT", 8080))
    print(f"[VORTEX CLOUD] 24/7 Headless Core online on port {port}")
    HTTPServer(("0.0.0.0", port), CloudHandler).serve_forever()
