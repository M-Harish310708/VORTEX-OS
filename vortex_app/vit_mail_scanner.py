import os
import json
import re
import imaplib
import email
from email.header import decode_header
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE_DIR, "vit_mail_config.json")
CACHE_PATH = os.path.join(BASE_DIR, "vit_mail_cache.json")

SPAM_KEYWORDS = (
    "club", "chapter", "fest", "riviera", "technovit", "vibrance",
    "register now", "workshop", "webinar", "hackathon", "recruitment",
    "audition", "cultural", "sponsor", "merch", "promo", "newsletter"
)

IMPORTANT_KEYWORDS = (
    "cat", "fat", "pat", "exam", "schedule", "timetable", "venue",
    "seating", "deadline", "assignment", "quiz", "viva", "lab",
    "attendance", "debarred", "hall ticket", "arrears", "retest",
    "bacse", "bachy", "bamat", "bahum", "bager", "slot", "rescheduled"
)

def get_mail_config():
    if os.path.exists(CFG_PATH):
        try:
            return json.load(open(CFG_PATH, "r", encoding="utf-8"))
        except Exception:
            pass
    return {"email": "", "app_password": "", "enabled": False}

def save_mail_config(email_addr, app_pass):
    cfg = {"email": email_addr.strip(), "app_password": app_pass.replace(" ", "").strip(), "enabled": bool(email_addr and app_pass)}
    with open(CFG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    return cfg

def _decode_str(val):
    if not val:
        return ""
    parts = decode_header(val)
    out = []
    for text, enc in parts:
        if isinstance(text, bytes):
            out.append(text.decode(enc or "utf-8", errors="ignore"))
        else:
            out.append(str(text))
    return "".join(out).strip()

def scan_vit_inbox(max_emails=25):
    cfg = get_mail_config()
    if not cfg.get("enabled") or not cfg.get("email") or not cfg.get("app_password"):
        return {"ok": False, "error": "VIT Gmail not configured yet. Use !setmail <your_id@vitstudent.ac.in> <16-char-app-password>"}

    cache = {"seen_ids": [], "alerts": []}
    if os.path.exists(CACHE_PATH):
        try:
            cache = json.load(open(CACHE_PATH, "r", encoding="utf-8"))
        except Exception:
            pass

    seen = set(cache.get("seen_ids", []))
    new_alerts = []
    spam_blocked = 0

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(cfg["email"], cfg["app_password"])
        mail.select("inbox")
        status, messages = mail.search(None, "ALL")
        if status != "OK":
            return {"ok": False, "error": "Could not read inbox."}

        msg_ids = messages[0].split()[-max_emails:]
        for num in reversed(msg_ids):
            uid = num.decode()
            if uid in seen:
                continue
            seen.add(uid)
            _, data = mail.fetch(num, "(RFC822)")
            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)
            subj = _decode_str(msg.get("Subject", ""))
            sender = _decode_str(msg.get("From", ""))

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        payload = part.get_payload(decode=True)
                        if payload:
                            body = payload.decode(errors="ignore")
                            break
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode(errors="ignore")

            blob = f"{subj} {sender} {body[:600]}".lower()
            is_imp = any(k in blob for k in IMPORTANT_KEYWORDS)
            is_spam = any(k in blob for k in SPAM_KEYWORDS) and not is_imp

            if is_spam:
                spam_blocked += 1
                continue

            if is_imp:
                snippet = re.sub(r"\s+", " ", body).strip()[:180]
                item = {
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "subject": subj,
                    "sender": sender,
                    "snippet": snippet
                }
                new_alerts.append(item)
                cache.setdefault("alerts", []).insert(0, item)

        mail.logout()
        cache["seen_ids"] = list(seen)[-300:]
        cache["alerts"] = cache.get("alerts", [])[:30]
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)

        return {"ok": True, "new_alerts": new_alerts, "spam_blocked": spam_blocked, "all_alerts": cache["alerts"]}
    except Exception as e:
        return {"ok": False, "error": str(e)}
