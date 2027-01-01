from vortex_app import gist_sync
gist_sync.pull_state()
import os, json
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime
from vortex_app import ai_brain, quests
from vortex_app.ui import HTML_PAGE

PIN = os.environ.get("VORTEX_PIN", "3107")

class CloudHUDHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args): pass

    def _send_json(self, payload, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))

    def do_GET(self):
        if self.path == "/health":
            return self._send_json({"status": "ONLINE"})
        if self.path == "/api/state":
            st = quests.get_state()
            st["wa_status"] = {"connected": False, "mode": "CLOUD 3D HUD (MOBILE)"}
            st["wa_logs"] = ["[CLOUD] 24/7 Mobile HUD Active"]
            return self._send_json(st)
                if self.path == "/api/study":
            from vortex_app import study_tracker
            return self._send_json(study_tracker.get_analytics())
        if self.path == "/api/memory":
            return self._send_json({"memories": ai_brain._load_memories()})
        if self.path == "/api/wayfinder":
            tt_f = os.path.join("vortex_app", "timetable.json")
            ci_f = os.path.join("vortex_app", "checkins.json")
            tt = json.load(open(tt_f, encoding="utf-8")) if os.path.exists(tt_f) else {}
            ci = json.load(open(ci_f, encoding="utf-8")) if os.path.exists(ci_f) else {}
            today_str = datetime.now().strftime("%Y-%m-%d")
            day_key = datetime.now().strftime("%a").upper()
            return self._send_json({"timetable": tt, "checkins": ci.get(today_str, []), "today_day": day_key, "today_date": today_str})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.encode("utf-8"))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if self.path == "/api/chat":
            reply = ai_brain.process_user_message(body.get("text", "").strip())
            return self._send_json({"reply": reply})
        if self.path in ("/api/add", "/api/quest/add", "/api/add_quest"):
            quests.add_quest(body.get("title", "New Quest"), body.get("category", "ROUTINE"), int(body.get("xp", 50)), bool(body.get("recurring", False)))
            return self._send_json({"ok": True})
        if self.path in ("/api/done", "/api/quest/done"):
            msg = quests.complete_quest(str(body.get("id", "")))
            return self._send_json({"ok": True, "message": msg})
        if self.path in ("/api/edit", "/api/quest/edit", "/api/edit_quest"):
            quests.edit_quest(str(body.get("id", "")), title=body.get("title"), category=body.get("category"), xp=int(body["xp"]) if body.get("xp") is not None else None, recurring=body.get("recurring"))
            return self._send_json({"ok": True})
        if self.path in ("/api/delete", "/api/quest/delete", "/api/delete_quest"):
            quests.delete_quest(str(body.get("id", "")))
            return self._send_json({"ok": True})
                if self.path == "/api/study/add":
            from vortex_app import study_tracker
            study_tracker.log_session(int(body.get("minutes", 0)), subject=body.get("subject", "General Study"), note=body.get("note", ""))
            return self._send_json(study_tracker.get_analytics())
        if self.path == "/api/study/delete":
            from vortex_app import study_tracker
            study_tracker.delete_session(str(body.get("id", "")))
            return self._send_json(study_tracker.get_analytics())
        if self.path == "/api/memory/add":
            entry = ai_brain.save_memory(body.get("note", ""), body.get("category", "GENERAL"))
            return self._send_json({"ok": True, "entry": entry, "memories": ai_brain._load_memories()})
        if self.path == "/api/memory/edit":
            ok = ai_brain.edit_memory(body.get("id", ""), note=body.get("note"), category=body.get("category"))
            return self._send_json({"ok": bool(ok), "memories": ai_brain._load_memories()})
        if self.path == "/api/memory/delete":
            removed = ai_brain.forget_memory(body.get("id", ""))
            return self._send_json({"ok": True, "removed": removed, "memories": ai_brain._load_memories()})
        if self.path == "/api/checkin":
            cid = body.get("id", "")
            ci_f = os.path.join("vortex_app", "checkins.json")
            today_str = datetime.now().strftime("%Y-%m-%d")
            ci = json.load(open(ci_f, encoding="utf-8")) if os.path.exists(ci_f) else {}
            lst = ci.setdefault(today_str, [])
            if cid in lst: lst.remove(cid)
            else: lst.append(cid)
            json.dump(ci, open(ci_f, "w", encoding="utf-8"), indent=2)
            return self._send_json({"ok": True, "checkins": lst})
        if self.path in ("/api/penalty/config", "/api/penalty_settings"):
            quests.update_penalty_settings(penalty_time=body.get("penalty_time"), penalty_xp=body.get("penalty_xp"), penalty_str=body.get("penalty_str"), penalty_reset_streak=body.get("penalty_reset_streak"))
            return self._send_json({"ok": True})
        self._send_json({"ok": False}, 404)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"[VORTEX CLOUD HUD] Live on port {port}")
    HTTPServer(("0.0.0.0", port), CloudHUDHandler).serve_forever()
