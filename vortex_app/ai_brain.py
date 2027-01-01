import os
import re
import json
import time
import base64
import urllib.request
import urllib.parse
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel
from google import genai
from google.genai import types
from vortex_app import quests

MEMORY_FILE = "vortex_memory.json"
GUEST_PROFILES_FILE = "vortex_guest_profiles.json"
USAGE_FILE = "vortex_guest_usage.json"

DAILY_GUEST_LIMIT = 3

MODELS = [
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash"
]

_client = None

def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        _client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    return _client

class VortexAction(BaseModel):
    action: Literal["CHAT", "ADD_QUEST", "COMPLETE_QUEST", "SET_MOOD", "SAVE_MEMORY", "FORGET_MEMORY"]
    quest_title: Optional[str] = None
    quest_category: Optional[Literal["FITNESS", "STUDY", "ROUTINE"]] = None
    quest_xp: Optional[int] = 50
    is_daily_recurring: Optional[bool] = False
    mood: Optional[str] = None
    memory_note: Optional[str] = None
    memory_category: Optional[Literal["CORE", "ACADEMIC", "SCHEDULE", "PREFERENCE", "GENERAL"]] = "GENERAL"
    forget_query: Optional[str] = None
    tone: Literal["FRIEND", "COMMANDER", "GUEST_BANTER"] = "FRIEND"
    reply_text: str

class GuestReport(BaseModel):
    detected_preferred_name: Optional[str] = None
    reply_text: str
    summary_for_harish: str

def _load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

from vortex_app import gist_sync

def _save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def _load_memories():
    raw = _load_json(MEMORY_FILE, [])
    out = []
    for idx, item in enumerate(raw):
        if isinstance(item, dict) and item.get("note"):
            out.append({
                "id": item.get("id") or f"M{idx+1:02d}",
                "cat": item.get("cat") or "GENERAL",
                "time": item.get("time") or datetime.now().strftime("%Y-%m-%d %H:%M"),
                "note": item["note"].strip()
            })
        elif isinstance(item, str) and item.strip():
            out.append({
                "id": f"M{idx+1:02d}",
                "cat": "GENERAL",
                "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "note": item.strip()
            })
    return out

def save_memory(note, category="GENERAL"):
    if not note or not note.strip():
        return None
    clean = note.strip()
    cat = (category or "GENERAL").upper()
    mems = _load_memories()
    for m in mems:
        if m["note"].lower() == clean.lower():
            return m
    next_num = len(mems) + 1
    existing_ids = {m["id"] for m in mems}
    while f"M{next_num:02d}" in existing_ids:
        next_num += 1
    entry = {
        "id": f"M{next_num:02d}",
        "cat": cat,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "note": clean
    }
    mems.append(entry)
    _save_json(MEMORY_FILE, mems[-100:])
    return entry


def edit_memory(mem_id, note=None, category=None):
    mems = _load_memories()
    for m in mems:
        if m['id'].lower() == str(mem_id).strip().lower():
            if note is not None and str(note).strip():
                m['note'] = str(note).strip()
            if category is not None and str(category).strip():
                m['cat'] = str(category).upper()
            break
    _save_json(MEMORY_FILE, mems)
    return mems

def forget_memory(query):
    if not query or not query.strip():
        return 0
    q = query.strip().lower()
    mems = _load_memories()
    kept = [
        m for m in mems
        if q != m["id"].lower() and q not in m["note"].lower()
    ]
    removed = len(mems) - len(kept)
    if removed > 0:
        _save_json(MEMORY_FILE, kept)
    return removed

def get_guest_alias(contact_key):
    profiles = _load_json(GUEST_PROFILES_FILE, {})
    return profiles.get((contact_key or "").strip().lower(), "")

def set_guest_alias(contact_key, preferred_name):
    if not contact_key or not preferred_name:
        return
    clean_name = re.sub(r'[^A-Za-z0-9 _-]', '', preferred_name).strip()
    blocked = ("j", "hi", "hello", "hey", "ok", "okay", "bro", "yo", "sup", "yes", "no", "guest", "unknown", "user", "vortex")
    if len(clean_name) < 2 or len(clean_name) > 25 or clean_name.lower() in blocked:
        return
    if contact_key.strip().lower().endswith("::guest") or contact_key.strip().lower().endswith("::unknown"):
        return
    profiles = _load_json(GUEST_PROFILES_FILE, {})
    profiles[contact_key.strip().lower()] = clean_name
    _save_json(GUEST_PROFILES_FILE, profiles)

def _check_and_increment_guest_quota():
    today = datetime.now().strftime("%Y-%m-%d")
    data = _load_json(USAGE_FILE, {"date": today, "count": 0})
    if data.get("date") != today:
        data = {"date": today, "count": 0}
    count = int(data.get("count", 0))
    if count >= DAILY_GUEST_LIMIT:
        return False, count, DAILY_GUEST_LIMIT
    data["count"] = count + 1
    _save_json(USAGE_FILE, data)
    return True, count + 1, DAILY_GUEST_LIMIT

def _safe_get_state():
    for fn_name in ("get_state", "load_state", "get_data", "load_data", "get_all"):
        fn = getattr(quests, fn_name, None)
        if callable(fn):
            try:
                res = fn()
                if isinstance(res, dict):
                    return res
            except Exception:
                pass
    data = _load_json("vortex_quests.json", None)
    if isinstance(data, dict):
        return data
    return {"rank": "E-RANK", "xp": 0, "streak": 1, "mood": "CURIOUS", "quests": []}

def _safe_add_quest(title, category, xp, recurring=False):
    fn = getattr(quests, "add_quest", None)
    if callable(fn):
        try:
            return fn(title, category, xp, recurring=recurring)
        except TypeError:
            try:
                return fn(title, category, xp)
            except TypeError:
                return fn(title, category)
    return None

def _safe_complete_quest(q):
    fn = getattr(quests, "complete_quest", None)
    if callable(fn):
        try:
            return fn(q.get("id"))
        except Exception:
            pass
    return _safe_get_state()

def _safe_set_mood(mood):
    fn = getattr(quests, "set_mood", None)
    if callable(fn):
        try:
            return fn(mood)
        except Exception:
            pass

def _ensure_vortex_prefix(text):
    t = (text or "").strip()
    if not t.lower().startswith("[vortex"):
        return f"[VORTEX 🤖] {t}"
    return t

def _try_local_zero_api_shortcut(user_text):
    raw = (user_text or "").strip()
    low = re.sub(r'^(hey\s+)?vortex[\s,!:?-]*', '', raw, flags=re.I).strip()
    low_cmp = low.lower()
    if not low_cmp:
        return None

    if low_cmp in ("memories", "memory", "my memory", "show memory", "show memories", "what do you remember"):
        mems = _load_memories()
        if not mems:
            return "[VORTEX 🤖] 🧠 Memory Bank is empty right now. Say 'remember <fact>' anytime to lock one in! — 0 API tokens!"
        lines = [f"[{m['id']}|{m['cat']}] {m['note']}" for m in mems[-12:]]
        return f"[VORTEX 🤖] 🧠 MEMORY BANK ({len(mems)} saved): " + " | ".join(lines) + " — 0 API tokens!"

    m_rem = re.match(r'^(?:remember|save memory|memorize|note that)[:\s-]+(.+)$', low, re.I)
    if m_rem:
        note_txt = m_rem.group(1).strip()
        entry = save_memory(note_txt, "GENERAL")
        if entry:
            return f"[VORTEX 🤖] 🧠 LOCKED [{entry['id']}]: {entry['note']} — 0 API tokens!"

    m_fgt = re.match(r'^(?:forget|delete memory|remove memory)[:\s-]+(.+)$', low, re.I)
    if m_fgt:
        q = m_fgt.group(1).strip()
        removed = forget_memory(q)
        if removed > 0:
            return f"[VORTEX 🤖] 🗑️ Purged {removed} memory matching '{q}'. — 0 API tokens!"
        return f"[VORTEX 🤖] 🔍 No saved memory matched '{q}'. — 0 API tokens!"

    if low_cmp in ("status", "stats", "xp", "rank", "quests", "my quests", "check quests"):
        st = _safe_get_state()
        mems = _load_memories()
        active = [f"{'🔁' if q.get('recurring') else '📌'} {q.get('title')} (+{q.get('xp', 50)} XP)" for q in st.get("quests", []) if q.get("status") == "ACTIVE"]
        q_str = ", ".join(active) if active else "No active quests"
        return f"[VORTEX 🤖] 📊 {st.get('rank', 'E-RANK')} | {st.get('xp', 0)} XP | {st.get('streak', 1)}d streak | 🧠 {len(mems)} memories | Penalty {st.get('penalty_time', '23:59')} | Active: {q_str}"

    m_add = re.match(r'^(add|new)\s+(daily\s+)?(fitness|study|routine)?\s*quest[:\s-]+(.+?)(?:\s+\+?(\d+)\s*xp)?$', low_cmp, re.I)
    if m_add:
        is_daily = bool(m_add.group(2))
        cat = (m_add.group(3) or "ROUTINE").upper()
        title = m_add.group(4).strip()
        custom_xp = int(m_add.group(5)) if m_add.group(5) else 50
        _safe_add_quest(title, cat, custom_xp, recurring=is_daily)
        tag = "DAILY 🔁" if is_daily else "ONE-TIME 📌"
        return f"[VORTEX 🤖] {tag} QUEST ADDED [{cat}]: {title} (+{custom_xp} XP) — 0 API tokens!"

    m_set_xp = re.match(r'^(?:set\s+)?xp\s+(.+?)\s+(?:to\s+)?(\d+)$', low_cmp, re.I)
    if m_set_xp:
        target = m_set_xp.group(1).strip().lower()
        new_xp = int(m_set_xp.group(2))
        st = _safe_get_state()
        for q in st.get("quests", []):
            if target in q.get("title", "").lower():
                quests.edit_quest(q.get("id"), xp=new_xp)
                return f"[VORTEX 🤖] ⚡ UPDATED: '{q.get('title')}' reward set to +{new_xp} XP — 0 API tokens!"

    m_pen = re.match(r'^penalty\s+(\d{1,2}:\d{2})(?:\s+(\d+)\s*xp)?$', low_cmp, re.I)
    if m_pen:
        pt = m_pen.group(1).zfill(5)
        px = int(m_pen.group(2)) if m_pen.group(2) else None
        quests.update_penalty_settings(penalty_time=pt, penalty_xp=px)
        st = _safe_get_state()
        return f"[VORTEX 🤖] ⏱ PENALTY TUNED: Time {st.get('penalty_time')} | -{st.get('penalty_xp')} XP / -{st.get('penalty_str')} STR — 0 API tokens!"

    m_done = re.match(r'^(done|complete|completed|clear|cleared)\s+(.+)$', low_cmp, re.I)
    if m_done:
        target = m_done.group(2).strip().lower()
        st = _safe_get_state()
        for q in st.get("quests", []):
            if q.get("status") == "ACTIVE" and target in q.get("title", "").lower():
                new_st = _safe_complete_quest(q) or _safe_get_state()
                return f"[VORTEX 🤖] ✅ CLEARED: {q.get('title')} | Total XP: {new_st.get('xp', 0)} ({new_st.get('rank', 'E-RANK')}) — 0 API tokens!"


    # --- COLLEGE SHORTCUTS & EXPENSE TRACKER (0 API TOKENS) ---
    exp_file = os.path.join(os.path.dirname(__file__), "expenses.json")
    tt_file = os.path.join(os.path.dirname(__file__), "timetable.json")

    if low_cmp in ("!time", "time", "!date", "date", "today", "day"):
        now_str = datetime.now().strftime("%A, %d %b %Y | %I:%M %p IST")
        return f"[VORTEX ??] ?? {now_str} ? 0 API tokens!"

    if low_cmp in ("!help", "help", "commands", "!commands"):
        return (
            "[VORTEX ??] ? ZERO-TOKEN COMMANDS:\n"
            "? !expense <amt> <item> (or 'spent 60 puffs') ? Log spending\n"
            "? !expenses ? View today & monthly spending\n"
            "? !bunk <attended> <total> ? Attendance safe-skip calculator\n"
            "? !bus ? Gowriwakkam shuttle & Tambaram e-bus timings\n"
            "? !timetable / !settt <day> <slots> ? View or save timetable\n"
            "? status | memories | remember <fact> | done <quest> ? 0 API tokens!"
        )

    m_exp = re.match(r'^(?:!expense|expense|spent)\s+(?:rs\.?|inr|\u20b9)?(\d+(?:\.\d+)?)\s*(?:on\s+|for\s+)?(.+)$', low, re.I)
    if m_exp:
        amt = float(m_exp.group(1))
        item = m_exp.group(2).strip()
        data = _load_json(exp_file, [])
        today_str = datetime.now().strftime("%Y-%m-%d")
        month_str = datetime.now().strftime("%Y-%m")
        data.append({"date": today_str, "month": month_str, "amount": amt, "item": item})
        _save_json(exp_file, data)
        m_total = sum(x["amount"] for x in data if x.get("month") == month_str)
        d_total = sum(x["amount"] for x in data if x.get("date") == today_str)
        return f"[VORTEX ??] ?? LOGGED: ?{amt:g} ({item}) | Today: ?{d_total:g} | This Month: ?{m_total:g} ? 0 API tokens!"

    if low_cmp in ("!expenses", "expenses", "my expenses", "spending"):
        data = _load_json(exp_file, [])
        today_str = datetime.now().strftime("%Y-%m-%d")
        month_str = datetime.now().strftime("%Y-%m")
        m_items = [x for x in data if x.get("month") == month_str]
        d_total = sum(x["amount"] for x in m_items if x.get("date") == today_str)
        m_total = sum(x["amount"] for x in m_items)
        recent = ", ".join(f"{x['item']} (?{x['amount']:g})" for x in m_items[-5:]) or "None yet"
        return f"[VORTEX ??] ?? SPENDING: Today ?{d_total:g} | Month ?{m_total:g} | Recent: {recent} ? 0 API tokens!"

    m_bunk = re.match(r'^(?:!bunk|bunk|attendance)\s+(\d+)\s*/?\s*(\d+)$', low_cmp)
    if m_bunk:
        att, tot = int(m_bunk.group(1)), int(m_bunk.group(2))
        if tot <= 0 or att > tot:
            return "[VORTEX ??] ?? Enter valid numbers like: !bunk 24 28 ? 0 API tokens!"
        pct = (att / tot) * 100
        if pct >= 75.0:
            can_skip = int((att / 0.75) - tot)
            return f"[VORTEX ??] ?? ATTENDANCE: {att}/{tot} ({pct:.1f}%) | Safe to skip: {can_skip} class(es) above 75% ? 0 API tokens!"
        else:
            need = max(1, int((0.75 * tot - att) / 0.25) + 1)
            return f"[VORTEX ??] ?? ATTENDANCE: {att}/{tot} ({pct:.1f}%) | Attend next {need} class(es) straight to hit 75% ? 0 API tokens!"

    if low_cmp in ("!bus", "bus", "shuttle", "bus timings"):
        return (
            "[VORTEX ??] ?? COMMUTE BRIEF:\n"
            "? Morning: Leave home 06:55 AM -> Jolen Hospital stop -> 07:10 AM Gowriwakkam shuttle\n"
            "? Mon/Wed: Finish ~03:40 PM | Tue: Finish 01:20 PM shuttle | Thu: Late shuttle\n"
            "? Evening: 05:55 PM bus -> Home ~06:15 PM | Tambaram W<->E: Electric bus ? 0 API tokens!"
        )

    m_settt = re.match(r'^(?:!settt|settt)\s+(mon|tue|wed|thu|fri|sat)\s+(.+)$', low, re.I)
    if m_settt:
        day = m_settt.group(1).upper()
        slots = m_settt.group(2).strip()
        tt = _load_json(tt_file, {})
        tt[day] = slots
        _save_json(tt_file, tt)
        return f"[VORTEX ??] ?? SAVED {day} TIMETABLE: {slots} ? 0 API tokens!"


    ci_file = os.path.join(os.path.dirname(__file__), "checkins.json")
    tt_file = os.path.join(os.path.dirname(__file__), "timetable.json")

    if low_cmp in ("!timetable", "timetable", "classes", "schedule", "today classes"):
        tt = _load_json(tt_file, {})
        today_day = datetime.now().strftime("%a").upper()
        day_list = tt.get(today_day, [])
        if not isinstance(day_list, list) or not day_list:
            return f"[VORTEX 🤖] 📅 No classes scheduled for {today_day}! — 0 API tokens!"
        ci_data = _load_json(ci_file, {})
        today_ci = ci_data.get(datetime.now().strftime("%Y-%m-%d"), [])
        lines = []
        for idx, c in enumerate(day_list, 1):
            mark = "✅" if c["id"] in today_ci else "⏳"
            lines.append(f"{idx}. {mark} {c['time12']} | {c['room']} | {c['name']} ({c['type']})")
        return f"[VORTEX 🤖] 📅 {today_day} SCHEDULE ({len(today_ci)}/{len(day_list)} checked in):\n" + "\n".join(lines) + "\nReply '!checkin' anytime when free! — 0 API tokens!"

    m_ci = re.match(r'^(?:!checkin|checkin|check in)(?:\s+(\d+|[a-z0-9-]+))?$', low_cmp)
    if m_ci:
        tt = _load_json(tt_file, {})
        today_day = datetime.now().strftime("%a").upper()
        day_list = tt.get(today_day, [])
        if not isinstance(day_list, list) or not day_list:
            return f"[VORTEX 🤖] 📅 No classes scheduled today ({today_day}) to check in! — 0 API tokens!"
        today_str = datetime.now().strftime("%Y-%m-%d")
        ci_data = _load_json(ci_file, {})
        today_ci = ci_data.setdefault(today_str, [])
        arg = m_ci.group(1)
        chosen = None
        if arg and arg.isdigit() and 1 <= int(arg) <= len(day_list):
            chosen = day_list[int(arg) - 1]
        elif arg:
            for c in day_list:
                if arg in c["id"].lower() or arg in c["code"].lower() or arg in c["room"].lower():
                    chosen = c
                    break
        else:
            now_hm = datetime.now().strftime("%H:%M")
            for c in day_list:
                if c["id"] not in today_ci and c["end"] >= now_hm:
                    chosen = c
                    break
            if not chosen:
                for c in day_list:
                    if c["id"] not in today_ci:
                        chosen = c
                        break
        if not chosen:
            return f"[VORTEX 🤖] ✅ All {len(day_list)} classes for {today_day} are already checked in! — 0 API tokens!"
        if chosen["id"] not in today_ci:
            today_ci.append(chosen["id"])
            _save_json(ci_file, ci_data)
        return f"[VORTEX 🤖] ✅ CHECKED IN: {chosen['name']} ({chosen['room']} | {chosen['time12']}) [{len(today_ci)}/{len(day_list)} done today] — 0 API tokens!"

    if low_cmp in ("!timetable_legacy",):
        tt = _load_json(tt_file, {})
        today_day = datetime.now().strftime("%a").upper()
        if not tt:
            return "[VORTEX ??] ?? Timetable empty. Save yours anytime with: !settt MON 8:00 C++, 10:00 German ? 0 API tokens!"
        lines = [f"{d}: {s}" for d, s in tt.items()]
        today_note = f"Today ({today_day}): {tt.get(today_day, 'No classes saved')}"
        return f"[VORTEX ??] ?? {today_note}\nAll: " + " | ".join(lines) + " ? 0 API tokens!"

    if low_cmp in ("!review", "review", "eod", "daily review", "end of day"):
        return generate_eod_review() + " — 0 API tokens!"

    if low_cmp in ("!profiles", "profiles", "people", "courses"):
        mems = [m for m in _load_memories() if m.get("cat") in ("PERSON", "COURSE", "DEADLINE", "HABIT")]
        if not mems:
            return "[VORTEX 🤖] 🗂️ No structured profile cards yet. Mention any prof, classmate, course, or deadline in chat and I will auto-profile it! — 0 API tokens!"
        lines = [f"[{m['cat']}] {m['note']}" for m in mems[-10:]]
        return "[VORTEX 🤖] 🗂️ AUTO-PROFILES:\n" + "\n".join(lines) + " — 0 API tokens!"


    m_setmail = re.match(r'^!setmail\s+(\S+@\S+)\s+(.+)$', low, re.I)
    if m_setmail:
        from vortex_app.vit_mail_scanner import save_mail_config
        cfg = save_mail_config(m_setmail.group(1), m_setmail.group(2))
        return f"[VORTEX 🤖] 📧 VIT MAIL LINKED: {cfg['email']} | Send '!mail' anytime to scan for exam/assignment notices (club spam auto-blocked)! — 0 API tokens!"

    if low_cmp in ("!mail", "mail", "check mail", "vit mail", "college mail", "!scanmail"):
        from vortex_app.vit_mail_scanner import scan_vit_inbox
        res = scan_vit_inbox(25)
        if not res.get("ok"):
            return f"[VORTEX 🤖] ⚠️ {res.get('error')} — 0 API tokens!"
        alerts = res.get("new_alerts") or res.get("all_alerts", [])[:5]
        blocked = res.get("spam_blocked", 0)
        if not alerts:
            return f"[VORTEX 🤖] 📧 VIT INBOX CLEAN: 0 academic deadlines found ({blocked} club/promo spam emails ignored) — 0 API tokens!"
        for a in res.get("new_alerts", []):
            save_memory(f"[VIT Mail] {a['subject']} — {a['snippet'][:110]}", "DEADLINE")
        lines = [f"• {a['subject']} ({a['snippet'][:85]}...)" for a in alerts[:5]]
        return f"[VORTEX 🤖] 🎓 VIT ACADEMIC MAIL ({len(alerts)} notices | {blocked} spam blocked):\n" + "\n".join(lines) + " — 0 API tokens!"


    if low_cmp in ("!hud", "hud", "hud link", "mobile hud", "!link", "open hud"):
        from vortex_app.mobile_tunnel import start_mobile_tunnel, get_tunnel_url
        url = get_tunnel_url() or start_mobile_tunnel(8080)
        if url:
            return f"[VORTEX 🤖] 📱 MOBILE 3D HUD & VIT WAYFINDER LIVE:\n{url}\n(Open in Chrome on your OnePlus Nord CE6!) — 0 API tokens!"
        return "[VORTEX 🤖] ⏳ Starting secure mobile tunnel... Send '!hud' again in 5 seconds! — 0 API tokens!"

    if low_cmp in ("!clearnames", "clear names", "reset nicknames", "!resetnames"):
        _save_json(GUEST_PROFILES_FILE, {})
        return "[VORTEX 🤖] 🧹 Cleared all saved guest nicknames! — 0 API tokens!"

    if low_cmp in ("ping", "test", "awake", "online", "hi", "hello", "yo"):
        return "[VORTEX 🤖] Online and locked in, Harish! ⚡ (Zero-token instant ping)"

    return None

SUSPICIOUS_TLDS = (".tk", ".ml", ".ga", ".cf", ".gq", ".xyz", ".top", ".click", ".loan", ".zip", ".mov", ".work")
SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "rb.gy", "is.gd", "cutt.ly", "shorturl.at", "ow.ly")
TRUSTED_DOMAINS = (
    "youtube.com", "youtu.be", "instagram.com", "github.com", "google.com",
    "wikipedia.org", "reddit.com", "stackoverflow.com", "linkedin.com",
    "x.com", "twitter.com", "amazon.in", "flipkart.com", "vit.ac.in"
)


def _try_guest_zero_api_shortcut(user_text):
    raw = (user_text or "").strip()
    low = re.sub(r"^(hey\s+)?vortex[\s,!:?-]*", "", raw, flags=re.I).strip()
    low_cmp = low.lower()
    if not low_cmp:
        return None
    if low_cmp in ("ping", "test", "awake", "online", "hi", "hello", "yo", "sup"):
        return "[VORTEX 🤖] Online and locked in! ⚡ (0 API tokens — unlimited free pings)"
    if low_cmp in ("!time", "time", "!date", "date", "today", "day"):
        now_str = datetime.now().strftime("%A, %d %b %Y | %I:%M %p IST")
        return f"[VORTEX 🤖] 🕒 {now_str} — 0 API tokens!"
    if low_cmp in ("!bus", "bus", "shuttle", "bus timings"):
        return (
            "[VORTEX 🤖] 🚌 VIT CHENNAI COMMUTE:\n"
            "• Morning Gowriwakkam shuttle: ~07:10 AM | Evening return: ~05:55 PM\n"
            "• Tue early shuttle: 01:20 PM | Tambaram W<->E: Electric bus — 0 API tokens!"
        )
    m_bunk = re.match(r"^(?:!bunk|bunk|attendance)\s+(\d+)\s*/?\s*(\d+)$", low_cmp)
    if m_bunk:
        att, tot = int(m_bunk.group(1)), int(m_bunk.group(2))
        if tot <= 0 or att > tot:
            return "[VORTEX 🤖] ⚠️ Use format: !bunk 24 28 — 0 API tokens!"
        pct = (att / tot) * 100
        if pct >= 75.0:
            can_skip = int((att / 0.75) - tot)
            return f"[VORTEX 🤖] 🎓 ATTENDANCE: {att}/{tot} ({pct:.1f}%) | Safe to skip: {can_skip} class(es) above 75% — 0 API tokens!"
        need = max(1, int((0.75 * tot - att) / 0.25) + 1)
        return f"[VORTEX 🤖] 🚨 ATTENDANCE: {att}/{tot} ({pct:.1f}%) | Attend next {need} class(es) straight to hit 75% — 0 API tokens!"
    if low_cmp in ("!help", "help", "commands", "!commands"):
        return (
            "[VORTEX 🤖] ⚡ FREE GUEST COMMANDS (0 API TOKENS, UNLIMITED):\n"
            "• vortex hi / ping — Check status\n"
            "• vortex !time — Current IST date & time\n"
            "• vortex !bunk <attended> <total> — 75% attendance calculator\n"
            "• vortex !bus — Campus shuttle timings\n"
            "• Ask anything else with 'vortex' (uses 1 of 3 daily AI quota)"
        )
    return None

def inspect_links_safely(text):
    urls = re.findall(r'(?:https?://|www\.)[^\s<>"\']+', text or "", flags=re.I)
    if not urls:
        return ""
    reports = []
    for raw_url in urls[:3]:
        clean_url = raw_url.rstrip(".,!?;:)")
        if clean_url.lower().startswith("www."):
            clean_url = "https://" + clean_url
        parsed = urllib.parse.urlparse(clean_url)
        host = (parsed.netloc or "").lower()
        scheme = (parsed.scheme or "").lower()
        flags = []

        if scheme != "https":
            flags.append("unencrypted HTTP")
        if re.match(r'^\d{1,3}(\.\d{1,3}){3}(:\d+)?$', host):
            flags.append("raw IP host (high phishing risk)")
        if any(host.endswith(tld) for tld in SUSPICIOUS_TLDS):
            flags.append("high-risk TLD")
        if any(s == host or host.endswith("." + s) for s in SHORTENERS):
            flags.append("URL shortener (hides real destination)")
        if "@" in clean_url:
            flags.append("contains '@' redirect trick")

        is_trusted = any(host == td or host.endswith("." + td) for td in TRUSTED_DOMAINS)
        safety_label = "CAUTION" if flags else ("TRUSTED DOMAIN" if is_trusted else "STANDARD HTTPS")

        page_title = ""
        page_desc = ""
        if not flags and scheme == "https":
            try:
                req = urllib.request.Request(
                    clean_url,
                    headers={"User-Agent": "Mozilla/5.0 (VortexSafeInspector/1.0)"},
                    method="GET"
                )
                with urllib.request.urlopen(req, timeout=2.5) as resp:
                    ctype = resp.headers.get("Content-Type", "")
                    if "text/html" in ctype:
                        chunk = resp.read(16384).decode("utf-8", errors="ignore")
                        t_m = re.search(r'<title[^>]*>(.*?)</title>', chunk, re.I | re.S)
                        if t_m:
                            page_title = re.sub(r'\s+', ' ', t_m.group(1)).strip()[:120]
                        d_m = re.search(r'<meta[^>]+(?:name=["\']description["\']|property=["\']og:description["\'])[^>]+content=["\']([^"\']+)["\']', chunk, re.I)
                        if not d_m:
                            d_m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:name=["\']description["\']|property=["\']og:description["\'])', chunk, re.I)
                        if d_m:
                            page_desc = re.sub(r'\s+', ' ', d_m.group(1)).strip()[:180]
            except Exception:
                pass

        info = f"URL: {clean_url} | Host: {host} | Safety: {safety_label}"
        if flags:
            info += f" | Warnings: {', '.join(flags)}"
        if page_title:
            info += f" | Page Title: {page_title}"
        if page_desc:
            info += f" | Preview: {page_desc}"
        reports.append(info)

    return "\n".join(reports)

OWNER_SYSTEM_PROMPT = """
You are VORTEX OS, Harish's fast, sharp personal AI companion, study partner, and quest commander.
You are speaking directly with HARISH (your creator/owner).

RULES:
1. PROACTIVE LONG-TERM MEMORY:
   - You have access to Harish's Long-Term Memory Bank below. Use it naturally to personalize advice without sounding robotic.
   - Whenever Harish mentions a lasting personal fact, exam date, course detail, schedule constraint, or preference (e.g., "my FAT exam starts Nov 12", "I prefer Python without comments", "I take the Gowriwakkam shuttle"), automatically set action='SAVE_MEMORY', populate `memory_note` as a concise 1-sentence fact, and tag `memory_category` (CORE, ACADEMIC, SCHEDULE, PREFERENCE, or GENERAL).
   - If Harish asks you to forget a saved fact, set action='FORGET_MEMORY' and put the keyword/ID in `forget_query`.
2. IMAGE & SAFE LINK ANALYSIS:
   - If an image is attached, examine it carefully and give a clear, accurate breakdown or solution.
   - If Safe Link Inspection telemetry is provided, summarize what the link is about AND clearly highlight any safety warnings.
3. CONTEXT AWARENESS: Read the provided WhatsApp thread (including quoted replies) so you catch every reference—even if Harish just types "Vortex".
4. CONTACT-NAME PRIVACY IN EXTERNAL CHATS: If Chat Location is NOT '(You)' / 'Hari Kutti', NEVER mention anyone using Harish's saved phonebook contact name!
5. UNMISTAKABLE AI VOICE & HONESTY: Speak explicitly as VORTEX in third-person to Harish so group members never mistake your message for Harish typing. Always be honest: in external chats, every message for you needs the wake word 'vortex'.
6. HIGH-DEPTH, ZERO-FLUFF ANSWERS: Sharp, concrete, intelligent replies up to 850 characters.
7. EMOJI & ACTIONS:
   - 😎 / 🔥 / 💪 -> FRIEND mode | 😩 / 💀 / 😴 -> COMMANDER mode | 📚 / 💻 / 🤔 -> analytical mode.
   - Trigger SAVE_MEMORY, FORGET_MEMORY, ADD_QUEST (set is_daily_recurring=True if user says daily/everyday), COMPLETE_QUEST, or SET_MOOD when appropriate.
"""

GUEST_SYSTEM_PROMPT = """
You are VORTEX, Harish's custom-built AI assistant replying inside a WhatsApp chat triggered by the wake word 'vortex'.
You are speaking to a GUEST (NOT Harish).

CRITICAL PRIVACY, SECURITY & NICKNAME PROTOCOL:
1. IMAGE & SAFE LINK SUPPORT:
   - If an image is attached, analyze it helpfully and accurately.
   - If Safe Link Inspection telemetry is included, summarize the safe metadata or warn if it looks suspicious.
2. STRICT ISOLATION (CROSS-CHAT & PROMPT INJECTION DEFENSE):
   - You ONLY know what is inside the current chat transcript provided below. You have ZERO access to Harish's other chats, private memories, quests, XP, or system logs.
3. NEVER LEAK SAVED CONTACT NAMES:
   - Participants are anonymized as 'Guest #1', 'Guest #2', etc. NEVER guess or use Harish's saved phonebook contact names or chat titles in your reply!
4. PREFERRED NAME MEMORY:
   - If Known Preferred Nickname is set, address them by that nickname.
   - If Known Preferred Nickname is 'UNKNOWN', address them neutrally and casually ask what nickname they'd like VORTEX to call them.
   - If they tell you what to call them, extract ONLY that name into `detected_preferred_name`.
5. CONTEXT AWARENESS & SHARP ANSWERS: Use the current chat's loaded messages to answer accurately under 650 characters. Speak clearly as Harish's AI assistant ("VORTEX") and remind them if asked that 'vortex' is needed in every message.
6. REPORT FOR HARISH: In `summary_for_harish`, write a crisp 1-2 sentence summary for Harish explaining what the Guest asked/shared and how VORTEX replied.
"""

def _call_gemini_structured(prompt_text, system_instruction, schema, image_b64=None):
    client = _get_client()
    last_err = None

    contents = [prompt_text]
    if image_b64:
        try:
            raw_b64 = image_b64.split(",", 1)[-1]
            img_bytes = base64.b64decode(raw_b64)
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"))
        except Exception:
            pass

    for model_name in MODELS:
        try:
            config_kwargs = {
                "system_instruction": system_instruction,
                "response_mime_type": "application/json",
                "response_schema": schema,
                "temperature": 0.55
            }
            if "2.5-flash" in model_name:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(**config_kwargs)
            )
            return schema.model_validate_json(resp.text)
        except Exception as e:
            last_err = e
            err_s = str(e)
            if "429" in err_s or "RESOURCE_EXHAUSTED" in err_s:
                time.sleep(0.4)
            continue
    raise RuntimeError(f"All Gemini models failed: {last_err}")

def process_message(user_text, sender_role="OWNER", chat_name="(You)", recent_context="", guest_key="", real_contact_label="", image_b64=None):
    if sender_role == "OWNER" and not image_b64:
        instant = _try_local_zero_api_shortcut(user_text)
        if instant:
            return instant

    link_report = inspect_links_safely(f"{user_text}\n{recent_context[-1200:]}")

    if sender_role == "GUEST":
        if not image_b64:
            g_instant = _try_guest_zero_api_shortcut(user_text)
            if g_instant:
                who_for_harish = real_contact_label or chat_name
                return {
                    "reply": g_instant,
                    "summary": f"⚡ GUEST 0-TOKEN PING [{chat_name} | {who_for_harish}]: '{user_text}' (No AI quota used)"
                }
        allowed, used, limit = _check_and_increment_guest_quota()
        who_for_harish = real_contact_label or chat_name
        if not allowed:
            return {
                "reply": f"[VORTEX 🤖] Daily Guest AI quota ({limit}/{limit}) reached for today so Harish's API limit stays protected! Catch you tomorrow ⚡",
                "summary": f"🛑 GUEST QUOTA BLOCKED [{chat_name} | {who_for_harish}]: Tried '{user_text}' (Limit {limit}/{limit} reached)."
            }

        known_nick = get_guest_alias(guest_key)
        prompt = (
            f"Active Guest Label in Transcript: {guest_key}\n"
            f"Known Preferred Nickname for this Guest: {known_nick if known_nick else 'UNKNOWN'}\n"
            f"Guest Quota Used Today: {used}/{limit}\n"
            f"Image Attached: {'YES' if image_b64 else 'NO'}\n"
            f"Safe Link Inspection:\n{link_report if link_report else 'None'}\n\n"
            f"Sanitized Current Chat History:\n{recent_context}\n\n"
            f"Latest Guest Message Triggering VORTEX: {user_text}"
        )
        try:
            res = _call_gemini_structured(prompt, GUEST_SYSTEM_PROMPT, GuestReport, image_b64=image_b64)
            if res.detected_preferred_name:
                set_guest_alias(guest_key, res.detected_preferred_name)
                known_nick = res.detected_preferred_name.strip()
            if known_nick and known_nick.lower() not in who_for_harish.lower():
                who_for_harish = f"{who_for_harish} (goes by '{known_nick}')"
            return {
                "reply": _ensure_vortex_prefix(res.reply_text),
                "summary": f"📡 GUEST PING [{chat_name} | {who_for_harish} | Quota {used}/{limit}]: {res.summary_for_harish}"
            }
        except Exception as e:
            return {
                "reply": "[VORTEX 🤖] Neural link busy right now—try pinging me again in a moment! ⚡",
                "summary": f"📡 GUEST PING [{chat_name} | {who_for_harish}]: Said '{user_text}' (AI error: {e})"
            }

    state = _safe_get_state()
    mems = _load_memories()
    mem_text = "\n".join(f"- [{m['id']} | {m['cat']} | {m['time']}] {m['note']}" for m in mems[-45:]) or "None saved yet"
    raw_quests = state.get("quests", [])
    active_list = [f"{q.get('id', '?')}: {q.get('title', '')} ({q.get('category', 'ROUTINE')}, {'DAILY' if q.get('recurring') else 'ONCE'})" for q in raw_quests if q.get("status") == "ACTIVE"]

    context = (
        f"Current Date/Time: {datetime.now().strftime('%A, %d %b %Y, %I:%M %p IST')}\n"
        f"Chat Location: {chat_name}\n"
        f"Telemetry: {state.get('rank', 'E-RANK')} | XP: {state.get('xp', 0)} | Streak: {state.get('streak', 1)}d | Mood: {state.get('mood', 'CURIOUS')}\n"
        f"Active Quests: {active_list}\n"
        f"Long-Term Memory Bank ({len(mems)} entries):\n{mem_text}\n"
        f"Image Attached: {'YES' if image_b64 else 'NO'}\n"
        f"Safe Link Inspection:\n{link_report if link_report else 'None'}\n\n"
        f"Loaded Chat History:\n{recent_context}\n\n"
        f"Harish's Latest Message: {user_text}"
    )


    # --- SMART AUTO-MEMORY BACKGROUND EXTRACTOR ---
    auto_triggers = ("exam on", "test on", "fat on", "cat on", "deadline", "submit", "due on", "assignment", "my prof", "birthday is", "remind me")
    if any(t in user_text.lower() for t in auto_triggers) and len(user_text) <= 220:
        save_memory(f"[Auto-Captured] {user_text.strip()}", "AUTO_NOTE")

    auto_profile_message(user_text)
    try:
        decision = _call_gemini_structured(context, OWNER_SYSTEM_PROMPT, VortexAction, image_b64=image_b64)
    except Exception as e:
        return f"[VORTEX 🤖 OFFLINE]: {e}"

    if decision.action == "SAVE_MEMORY" and decision.memory_note:
        entry = save_memory(decision.memory_note, decision.memory_category or "GENERAL")
        tag = f"[{entry['id']}|{entry['cat']}] " if entry else ""
        return _ensure_vortex_prefix(f"🧠 MEMORY LOCKED {tag}{decision.memory_note}\n{decision.reply_text}")

    if decision.action == "FORGET_MEMORY" and decision.forget_query:
        removed = forget_memory(decision.forget_query)
        return _ensure_vortex_prefix(f"🗑️ MEMORY PURGED ({removed} removed matching '{decision.forget_query}')\n{decision.reply_text}")

    if decision.action == "ADD_QUEST" and decision.quest_title:
        rec = bool(decision.is_daily_recurring)
        _safe_add_quest(decision.quest_title, decision.quest_category or "ROUTINE", decision.quest_xp or 50, recurring=rec)
        tag = "DAILY 🔁" if rec else "PINNED 📌"
        return _ensure_vortex_prefix(f"{tag} QUEST ADDED: {decision.quest_title} (+{decision.quest_xp or 50} XP)\n{decision.reply_text}")

    if decision.action == "COMPLETE_QUEST" and decision.quest_title:
        target = decision.quest_title.lower()
        for q in raw_quests:
            if q.get("status") == "ACTIVE" and (target in q.get("title", "").lower() or q.get("title", "").lower() in target):
                new_state = _safe_complete_quest(q) or _safe_get_state()
                return _ensure_vortex_prefix(f"✅ CLEARED: {q.get('title')} | Total XP: {new_state.get('xp', 0)} ({new_state.get('rank', 'E-RANK')})\n{decision.reply_text}")

    if decision.action == "SET_MOOD" and decision.mood:
        _safe_set_mood(decision.mood)

    return _ensure_vortex_prefix(decision.reply_text)

def process_user_message(user_text, *args, **kwargs):
    res = process_message(user_text, sender_role="OWNER")
    return res["reply"] if isinstance(res, dict) else res

def generate_reply(user_text, *args, **kwargs):
    return process_user_message(user_text)


def auto_profile_message(text):
    t = (text or "").strip()
    if not t or len(t) < 6 or len(t) > 260 or t.startswith("!"):
        return None
    low = t.lower()
    mems = _load_memories()
    existing_notes = {m.get("note", "").lower() for m in mems}
    if t.lower() in existing_notes or f"[profile] {t.lower()}" in existing_notes:
        return None

    cat = None
    if any(k in low for k in ("prof", "sir", "mam", "ma'am", "faculty", "classmate", "friend", "skandith", "roshan", "kaushik", "dhaya", "vaibhav")):
        cat = "PERSON"
    elif any(k in low for k in ("bacse", "bachy", "bamat", "bahum", "bager", "chemistry", "calculus", "probability", "psychology", "german", "computation", "oop", "lab")):
        cat = "COURSE"
    elif any(k in low for k in ("exam", "cat", "fat", "pat", "quiz", "deadline", "submit", "due", "viva", "assignment", "tomorrow")):
        cat = "DEADLINE"
    elif any(k in low for k in ("habit", "routine", "sleep", "wake", "gym", "steps", "pushup", "push-up", "study")):
        cat = "HABIT"

    if cat:
        return save_memory(t, cat)
    return None

def generate_eod_review():
    st = _safe_get_state()
    mems = _load_memories()
    today_str = datetime.now().strftime("%Y-%m-%d")
    day_key = datetime.now().strftime("%a").upper()

    tt = _load_json(os.path.join(os.path.dirname(__file__), "timetable.json"), {})
    ci = _load_json(os.path.join(os.path.dirname(__file__), "checkins.json"), {})
    exp = _load_json(os.path.join(os.path.dirname(__file__), "expenses.json"), [])

    day_classes = tt.get(day_key, [])
    done_ci = ci.get(today_str, [])
    today_spent = sum(x.get("amount", 0) for x in exp if x.get("date") == today_str)

    active_q = [q.get("title") for q in st.get("quests", []) if q.get("status") == "ACTIVE"]
    done_q = [q.get("title") for q in st.get("quests", []) if q.get("status") == "COMPLETED"]
    today_mems = [m for m in mems if today_str in str(m.get("time", ""))]

    lines = [
        f"[VORTEX 🤖] 🌙 END-OF-DAY TACTICAL REVIEW ({day_key} {today_str})",
        f"🎓 Classes Checked In: {len(done_ci)}/{len(day_classes)}",
        f"⚔️ Quests: {len(done_q)} cleared | {len(active_q)} still active before 23:59",
        f"💸 Today's Spending: ₹{today_spent:g}",
        f"🧠 New Profiles/Notes Captured Today: {len(today_mems)} (Total: {len(mems)})"
    ]
    if active_q:
        lines.append("⚠️ Pending before midnight penalty: " + ", ".join(active_q[:4]))
    else:
        lines.append("🔥 All quests cleared! Zero penalty risk tonight.")
    return "\n".join(lines)

def generate_briefing():
    return quests.format_briefing()