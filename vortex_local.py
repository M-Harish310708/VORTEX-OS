import json
import os
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
import schedule

from vortex_app.quests import (
    load_data,
    add_quest,
    complete_quest,
    delete_quest,
    reset_all_progress,
    reset_daily_quests,
    trigger_penalty_check,
    format_briefing,
)
from vortex_app.ai_brain import process_user_message
from vortex_app.whatsapp_bridge import WhatsAppBridge
from vortex_app.ui import HTML_PAGE

PORT = 8080
bridge = WhatsAppBridge()


class VortexHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, payload):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))

    def do_GET(self):
        if self.path == "/api/state":
            state = load_data()
            state["wa_status"] = bridge.status
            state["wa_logs"] = bridge.logs[-25:]
            self._send_json(state)
        elif self.path == "/api/wayfinder":
            tt_f = os.path.join("vortex_app", "timetable.json")
            ci_f = os.path.join("vortex_app", "checkins.json")
            tt = json.load(open(tt_f, encoding="utf-8")) if os.path.exists(tt_f) else {}
            ci = json.load(open(ci_f, encoding="utf-8")) if os.path.exists(ci_f) else {}
            from datetime import datetime
            today_str = datetime.now().strftime("%Y-%m-%d")
            day_key = datetime.now().strftime("%a").upper()
            self._send_json({"timetable": tt, "checkins": ci.get(today_str, []), "today_day": day_key, "today_date": today_str})

        elif self.path == "/api/memory":
            from vortex_app import ai_brain
            self._send_json({"memories": ai_brain._load_memories()})

        elif self.path == "/logo.png":
            if os.path.exists("vortex_logo.png"):
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.end_headers()
                with open("vortex_logo.png", "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404)
                self.end_headers()
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        if self.path == "/api/chat":
            text = body.get("text", "").strip()
            send_wa = body.get("send_wa", False)
            reply = process_user_message(text, is_owner=True, chat_context="HUD Console")
            if send_wa and reply:
                bridge.queue_outgoing(reply)
            self._send_json({"reply": reply})

        elif self.path == "/api/checkin":
            cid = body.get("id", "")
            ci_f = os.path.join("vortex_app", "checkins.json")
            from datetime import datetime
            today_str = datetime.now().strftime("%Y-%m-%d")
            ci = json.load(open(ci_f, encoding="utf-8")) if os.path.exists(ci_f) else {}
            lst = ci.setdefault(today_str, [])
            if cid in lst:
                lst.remove(cid)
            else:
                lst.append(cid)
            json.dump(ci, open(ci_f, "w", encoding="utf-8"), indent=2)
            self._send_json({"ok": True, "checkins": lst})

        elif self.path == "/api/timetable/update":
            day = body.get("day", "MON")
            cid = body.get("id", "")
            room = body.get("room", "").strip().upper()
            tt_f = os.path.join("vortex_app", "timetable.json")
            tt = json.load(open(tt_f, encoding="utf-8")) if os.path.exists(tt_f) else {}
            for c in tt.get(day, []):
                if c.get("id") == cid and room:
                    c["room"] = room
                    c["block"] = room.split("-")[0] if "-" in room else "AB1"
            json.dump(tt, open(tt_f, "w", encoding="utf-8"), indent=2)
            self._send_json({"ok": True})
        elif self.path == "/api/eod_review":
            from vortex_app.ai_brain import generate_eod_review
            rev = generate_eod_review()
            if body.get("send_wa"):
                bridge.queue_outgoing(rev, target_chat="VORTEX OS")
            self._send_json({"ok": True, "review": rev})
        elif self.path == "/api/vitmail":
            from vortex_app.vit_mail_scanner import scan_vit_inbox, save_mail_config
            if body.get("email") and body.get("app_password"):
                save_mail_config(body["email"], body["app_password"])
            self._send_json(scan_vit_inbox(25))

        elif self.path == "/api/memory/add":
            from vortex_app import ai_brain
            entry = ai_brain.save_memory(body.get("note", ""), body.get("category", "GENERAL"))
            self._send_json({"ok": True, "entry": entry, "memories": ai_brain._load_memories()})

        elif self.path == "/api/memory/edit":
            from vortex_app import ai_brain
            ok = ai_brain.edit_memory(body.get("id", ""), note=body.get("note"), category=body.get("category"))
            self._send_json({"ok": bool(ok), "memories": ai_brain._load_memories()})


        elif self.path in ("/api/quest/add", "/api/add_quest", "/api/add"):
            add_quest(
                body.get("title", "New Quest"),
                category=body.get("category", "ROUTINE"),
                xp=int(body.get("xp", 50)),
                recurring=bool(body.get("recurring", False)),
            )
            self._send_json({"ok": True})

        elif self.path in ("/api/quest/done", "/api/done_quest", "/api/done"):
            msg = complete_quest(str(body.get("id", "")).strip())
            if body.get("notify_wa") and msg:
                bridge.queue_outgoing(msg)
            self._send_json({"ok": True, "message": msg})

        elif self.path in ("/api/quest/edit", "/api/edit_quest", "/api/edit"):
            from vortex_app import quests
            quests.edit_quest(
                str(body.get("id", "")).strip(),
                title=body.get("title"),
                xp=int(body["xp"]) if body.get("xp") is not None else None,
                category=body.get("category"),
                recurring=body.get("recurring")
            )
            self._send_json({"ok": True})

        elif self.path in ("/api/quest/delete", "/api/delete_quest", "/api/delete"):
            delete_quest(str(body.get("id", "")).strip())
            self._send_json({"ok": True})

        elif self.path in ("/api/penalty/config", "/api/penalty_settings"):
            from vortex_app import quests
            quests.update_penalty_settings(
                penalty_time=body.get("penalty_time"),
                penalty_xp=body.get("penalty_xp"),
                penalty_str=body.get("penalty_str"),
                penalty_reset_streak=body.get("penalty_reset_streak")
            )
            self._send_json({"ok": True})

        elif self.path == "/api/memory/delete":
            from vortex_app import ai_brain
            removed = ai_brain.forget_memory(body.get("id", ""))
            self._send_json({"ok": True, "removed": removed, "memories": ai_brain._load_memories()})

        elif self.path == "/api/delete":
            delete_quest(int(body.get("id", 0)))
            self._send_json({"ok": True})

        elif self.path == "/api/reset":
            reset_all_progress()
            self._send_json({"ok": True})

        elif self.path == "/api/reset_daily":
            count = reset_daily_quests()
            self._send_json({"ok": True, "count": count})

        elif self.path == "/api/ping":
            bridge.queue_outgoing(format_briefing())
            self._send_json({"ok": True})

        elif self.path == "/api/penalty":
            msg = trigger_penalty_check()
            if body.get("notify_wa"):
                bridge.queue_outgoing(msg)
            self._send_json({"message": msg})



try:
    from vortex_app.mobile_tunnel import start_mobile_tunnel
    start_mobile_tunnel(8080, on_ready=lambda u: bridge.queue_outgoing(f"[VORTEX 🤖] 📱 MOBILE HUD LINK READY:\n{u}", target_chat="VORTEX OS"))
except Exception as _te:
    print(f"[TUNNEL] Startup notice: {_te}", flush=True)

def scheduler_loop():
    schedule.every().day.at("05:30").do(reset_daily_quests)
    schedule.every().day.at("05:45").do(lambda: bridge.queue_outgoing(format_briefing()))
    schedule.every().day.at("23:59").do(lambda: bridge.queue_outgoing(trigger_penalty_check()))
    while True:
        schedule.run_pending()
        time.sleep(15)


if __name__ == "__main__":
    os.makedirs("vortex_app", exist_ok=True)
    threading.Thread(target=scheduler_loop, daemon=True).start()
    threading.Thread(target=bridge.start, daemon=True).start()
    print(f"[*] VORTEX OS ONLINE -> http://localhost:{PORT}")
    print("[*] All-Chat Wake-Word Mode ACTIVE: Always on in (You), say 'vortex' in ANY chat!")
    webbrowser.open(f"http://localhost:{PORT}")
    HTTPServer(("127.0.0.1", PORT), VortexHandler).serve_forever()
