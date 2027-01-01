import os
import re
import time
import ctypes
import threading
from datetime import datetime
from playwright.sync_api import sync_playwright
from vortex_app import ai_brain

_status = {
    "connected": False,
    "last_msg": "",
    "active_chat": "",
    "mode": "ALWAYS-ON SELF CHAT + ZERO-TOKEN SHORTCUTS"
}
_logs = []
_outgoing_queue = []
_lock = threading.Lock()
_processed_signatures = set()
_hydrated_chats = set()
_started = False

OWNER_CHATS = ("(you)", "hari kutti", "harish", "96772", "personal infos", "vortex os")
OWNER_NAMES = ("hari kutti", "harish", "you")
BOT_PREFIXES = ("[vortex", "📌", "✅", "⚠️", "🌅", "🧠", "📡", "🛑", "🔁")

DEEP_CONTEXT_KEYWORDS = (
    "summarize", "summarise", "summary", "earlier", "above", "full chat",
    "whole chat", "all messages", "before", "history", "recap", "context",
    "what did", "who said", "scroll", "previous"
)

def _needs_deep_context(text):
    low = (text or "").lower().strip()
    if low in ("vortex", "vortex?", "vortex!", "hey vortex"):
        return True
    return any(kw in low for kw in DEEP_CONTEXT_KEYWORDS)

def _prevent_windows_sleep():
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception:
        pass

def get_status():
    return _status

def get_wa_status():
    return _status

def send_message(text, target_chat=None):
    with _lock:
        _outgoing_queue.append((target_chat, text))

def send_whatsapp_message(text, target_chat=None):
    send_message(text, target_chat)

def _log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    _logs.append(line)
    if len(_logs) > 100:
        del _logs[:-100]
    print(line, flush=True)

def _get_active_chat_title(page):
    try:
        header = page.locator("#main header")
        if header.count() == 0:
            return ""
        spans = header.locator("span[dir='auto']")
        if spans.count() > 0:
            return spans.first.inner_text().strip()
        return header.inner_text().splitlines()[0].strip()
    except Exception:
        return ""

def _is_owner_chat(page, title):
    t = (title or "").lower()
    if any(k in t for k in OWNER_CHATS):
        return True
    try:
        sub = page.evaluate("""() => {
            const h = document.querySelector('#main header');
            return h ? h.innerText.toLowerCase() : '';
        }""")
        if "message yourself" in sub or "(you)" in sub:
            return True
    except Exception:
        pass
    return False

def _open_chat_by_name(page, chat_name):
    try:
        rows = page.locator("#pane-side div[role='listitem'], #pane-side div[role='row']")
        count = min(rows.count(), 25)
        target_low = chat_name.lower()
        for i in range(count):
            row = rows.nth(i)
            txt = row.inner_text()
            if target_low in txt.lower():
                row.click()
                time.sleep(0.35)
                return True
    except Exception:
        pass
    return False

def _park_on_owner_chat(page):
    current = _get_active_chat_title(page)
    if _is_owner_chat(page, current):
        return True
    for name in ("VORTEX OS", "(You)", "Hari Kutti", "Personal infos"):
        if _open_chat_by_name(page, name):
            return True
    return False

def _hydrate_chat_once(page, chat_title):
    if not chat_title or chat_title in _hydrated_chats:
        return
    _hydrated_chats.add(chat_title)
    try:
        page.evaluate("""async () => {
            const main = document.querySelector('#main');
            if (!main) return;
            const scrollers = Array.from(main.querySelectorAll('div')).filter(el => el.scrollHeight > el.clientHeight + 80);
            if (scrollers.length === 0) return;
            scrollers.sort((a, b) => b.scrollHeight - a.scrollHeight);
            const pane = scrollers[0];
            if (pane.scrollHeight <= pane.clientHeight + 120) return;
            pane.scrollTop = 0;
            await new Promise(r => setTimeout(r, 120));
            pane.scrollTop = pane.scrollHeight;
        }""")
    except Exception:
        pass

def _extract_all_messages(page, limit=30):
    try:
        return page.evaluate("""(limit) => {
            const main = document.querySelector('#main');
            if (!main) return [];
            const rows = Array.from(main.querySelectorAll('div[role="row"], div.message-in, div.message-out'));
            const seen = new Set();
            const items = [];

            rows.forEach((row, idx) => {
                const cp = row.querySelector('[data-pre-plain-text]') || (row.hasAttribute('data-pre-plain-text') ? row : null);
                const imgs = Array.from(row.querySelectorAll('img')).filter(im => {
                    const src = im.src || '';
                    const w = im.naturalWidth || im.width || 0;
                    const h = im.naturalHeight || im.height || 0;
                    return (src.startsWith('blob:') || src.startsWith('data:image')) && w >= 80 && h >= 80;
                });

                if (!cp && imgs.length === 0) return;
                const keyEl = cp || imgs[0];
                if (seen.has(keyEl)) return;
                seen.add(keyEl);

                const meta = cp ? (cp.getAttribute('data-pre-plain-text') || '') : '';
                let cur = keyEl;
                let isOut = false;
                for (let i = 0; i < 8 && cur && cur !== main; i++) {
                    if (cur.classList && cur.classList.contains('message-out')) {
                        isOut = true;
                        break;
                    }
                    if (cur.classList && cur.classList.contains('message-in')) {
                        isOut = false;
                        break;
                    }
                    cur = cur.parentElement;
                }
                if (!isOut) {
                    const rect = keyEl.getBoundingClientRect();
                    const mainRect = main.getBoundingClientRect();
                    if (rect.left - mainRect.left > mainRect.width * 0.32) {
                        isOut = true;
                    }
                }

                let quote = '';
                const qEl = row.querySelector('[aria-label*="Quoted"], [data-testid="quoted-message"]');
                if (qEl) {
                    quote = (qEl.innerText || '').replace(/\\n+/g, ' ').trim();
                }

                let text = '';
                if (cp) {
                    const textContainers = cp.querySelectorAll('span.selectable-text, span[dir="ltr"], span[dir="auto"]');
                    if (textContainers.length > 0) {
                        textContainers.forEach(tc => {
                            if (tc.closest('[data-testid="msg-meta"]')) return;
                            function walk(n) {
                                if (n.nodeType === 3) text += n.nodeValue;
                                else if (n.nodeType === 1) {
                                    if (n.tagName === 'IMG' && n.alt) text += n.alt;
                                    else n.childNodes.forEach(walk);
                                }
                            }
                            walk(tc);
                        });
                    } else {
                        text = cp.innerText || '';
                    }
                }
                if (!text && imgs.length > 0) {
                    text = '[Photo attached]';
                }

                items.push({
                    idx,
                    isOut,
                    meta: meta.trim(),
                    quote,
                    hasImage: imgs.length > 0,
                    imgSrc: imgs.length > 0 ? (imgs[imgs.length - 1].src || '') : '',
                    text: text.trim()
                });
            });

            return items.filter(m => m && (m.text.length > 0 || m.hasImage)).slice(-limit);
        }""", limit)
    except Exception:
        return []

def _capture_latest_image_b64(page):
    try:
        return page.evaluate("""async () => {
            const main = document.querySelector('#main');
            if (!main) return null;
            const imgs = Array.from(main.querySelectorAll('img')).filter(im => {
                const src = im.src || '';
                const w = im.naturalWidth || im.width || 0;
                const h = im.naturalHeight || im.height || 0;
                return (src.startsWith('blob:') || src.startsWith('data:image')) && w >= 80 && h >= 80;
            });
            if (imgs.length === 0) return null;
            const target = imgs[imgs.length - 1];
            const canvas = document.createElement('canvas');
            const maxDim = 960;
            let w = target.naturalWidth || target.width || 512;
            let h = target.naturalHeight || target.height || 512;
            if (w > maxDim || h > maxDim) {
                const scale = maxDim / Math.max(w, h);
                w = Math.round(w * scale);
                h = Math.round(h * scale);
            }
            canvas.width = w;
            canvas.height = h;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(target, 0, 0, w, h);
            return canvas.toDataURL('image/jpeg', 0.85);
        }""")
    except Exception:
        return None

def _classify_sender(msg_obj, fallback_contact=""):
    meta = (msg_obj.get("meta") or "")
    m = re.search(r'\]\s*([^:]+):', meta)
    sender_name = m.group(1).strip() if m else fallback_contact
    low_name = sender_name.lower()
    if any(owner in low_name for owner in OWNER_NAMES) or msg_obj.get("isOut"):
        return "OWNER", sender_name or "Harish"
    return "GUEST", sender_name or fallback_contact or "Guest"

def _build_sanitized_transcript(msgs, chat_name, max_chars=14000):
    guest_map = {}
    guest_counter = 1
    lines = []

    for m in msgs:
        r_role, raw_name = _classify_sender(m, fallback_contact=chat_name)
        ts_match = re.search(r'\[([^\]]+)\]', m.get("meta") or "")
        ts = f"[{ts_match.group(1)}] " if ts_match else ""
        q_part = f" [Replying to: '{m['quote'][:100]}']" if m.get("quote") else ""
        img_tag = " [Image]" if m.get("hasImage") and "[Photo attached]" not in m.get("text", "") else ""

        if r_role == "OWNER":
            who = "Harish (Owner)"
        else:
            key = f"{chat_name}::{raw_name}".lower()
            if key not in guest_map:
                saved_nick = ai_brain.get_guest_alias(key)
                if saved_nick:
                    guest_map[key] = f"Guest #{guest_counter} (Preferred Nickname: {saved_nick})"
                else:
                    guest_map[key] = f"Guest #{guest_counter} (No nickname set yet)"
                guest_counter += 1
            who = guest_map[key]

        lines.append(f"{ts}{who}{q_part}{img_tag}: {m['text']}")

    full = "\n".join(lines)
    if len(full) > max_chars:
        full = "...[earlier messages trimmed]...\n" + full[-max_chars:]
    return full

def _send_in_current_chat(page, text):
    try:
        clean_text = re.sub(r'\s*\n+\s*', ' | ', text.strip())
        box = page.locator("#main footer div[contenteditable='true']").last
        if box.count() > 0:
            box.click()
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            page.keyboard.insert_text(clean_text)
            time.sleep(0.05)
            page.keyboard.press("Enter")
            _log(f"Sent to [{_get_active_chat_title(page)}]: {clean_text[:65]}...")
            return True
        _log("WARNING: Could not locate WhatsApp message input box!")
    except Exception as e:
        _log(f"Send error: {e}")
    return False

def _scan_sidebar_for_wakeword(page):
    try:
        items = page.evaluate("""() => {
            const rows = Array.from(document.querySelectorAll('#pane-side div[role="listitem"], #pane-side div[role="row"]')).slice(0, 18);
            return rows.map((r, idx) => {
                const lines = r.innerText.split('\\n').map(s => s.trim()).filter(Boolean);
                const title = lines[0] || '';
                const preview = lines.slice(1).join(' | ');
                return { idx, title, preview };
            });
        }""")
        for item in items:
            title = item.get("title", "")
            preview = item.get("preview", "")
            if not title:
                continue
            is_vortex_room = ("vortex os" in title.lower())
            if _is_owner_chat(page, title) and not is_vortex_room:
                continue
            low_prev = preview.lower()
            if not is_vortex_room and "vortex" not in low_prev:
                continue
            if any(low_prev.startswith(p) or f": {p}" in low_prev for p in BOT_PREFIXES):
                continue
            sig = f"SIDEBAR::{title}::{preview}"
            if sig in _processed_signatures:
                continue
            _processed_signatures.add(sig)
            _log(f"Sidebar wake-word ('vortex') detected in: {title}")
            rows = page.locator("#pane-side div[role='listitem'], #pane-side div[role='row']")
            rows.nth(item["idx"]).click()
            time.sleep(0.4)
            return True
    except Exception:
        pass
    return False

def start_bridge():
    global _started
    if _started:
        return
    _started = True
    _prevent_windows_sleep()
    headless_mode = os.environ.get("VORTEX_WA_HEADLESS", "0") == "1"
    current_day = datetime.now().strftime("%Y-%m-%d")

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir="vortex_wa_profile",
            headless=headless_mode
        )
        page = browser.pages[0] if browser.pages else browser.new_page()
        page.goto("https://web.whatsapp.com")

        boot_seeded = False
        while True:
            try:
                _prevent_windows_sleep()

                today_str = datetime.now().strftime("%Y-%m-%d")
                if today_str != current_day:
                    current_day = today_str
                    _log("New day detected. Returning standby to (You)...")
                    _park_on_owner_chat(page)


                now_hm = datetime.now().strftime("%H:%M")
                brief_key = f"{today_str}::{now_hm}"
                if now_hm in ("06:15", "23:59") and brief_key not in _processed_signatures:
                    _processed_signatures.add(brief_key)
                    if now_hm == "06:15":
                        b_msg = "[VORTEX ??] ?? 06:15 AM MORNING BRIEF: Leave by 06:55 AM for the 07:10 AM Gowriwakkam shuttle. Hydrate & check '!timetable' or 'quests' before heading out!"
                    else:
                        b_msg = "[VORTEX ??] ?? 23:59 DAILY CHECK: How did today's steps (8k-11k target) and incline push-ups go? Reply 'status' to check quests before midnight reset!"
                    send_message(b_msg, target_chat="VORTEX OS")


                try:
                    tt_path = os.path.join(os.path.dirname(__file__), "timetable.json")
                    if os.path.exists(tt_path):
                        with open(tt_path, "r", encoding="utf-8") as tf:
                            tt_all = json.load(tf)
                        day_key = datetime.now().strftime("%a").upper()
                        now_dt = datetime.now()
                        for cls in tt_all.get(day_key, []):
                            sh, sm = map(int, cls["start"].split(":"))
                            cls_dt = now_dt.replace(hour=sh, minute=sm, second=0, microsecond=0)
                            diff_mins = int((cls_dt - now_dt).total_seconds() // 60)
                            rem_key = f"PRECLASS::{today_str}::{cls['id']}"
                            if 14 <= diff_mins <= 15 and rem_key not in _processed_signatures:
                                _processed_signatures.add(rem_key)
                                r_msg = (
                                    f"[VORTEX 🤖] ⏰ 15-MIN CLASS ALERT: {cls['name']} ({cls['type']})\n"
                                    f"📍 Room: {cls['room']} ({cls['wing']})\n"
                                    f"🪜 Route: {cls['stair']}\n"
                                    f"✅ Reply '!checkin' anytime when free to log attendance!"
                                )
                                send_message(r_msg, target_chat="VORTEX OS")
                except Exception:
                    pass


                try:
                    if datetime.now().strftime("%H:%M") == "22:30":
                        eod_key = f"EOD::{today_str}"
                        if eod_key not in _processed_signatures:
                            _processed_signatures.add(eod_key)
                            send_message(ai_brain.generate_eod_review(), target_chat="VORTEX OS")
                except Exception:
                    pass


                try:
                    if datetime.now().minute == 0:
                        m_key = f"VITMAIL::{today_str}::{datetime.now().hour}"
                        if m_key not in _processed_signatures:
                            _processed_signatures.add(m_key)
                            from vortex_app.vit_mail_scanner import scan_vit_inbox
                            m_res = scan_vit_inbox(15)
                            if m_res.get("ok") and m_res.get("new_alerts"):
                                for a in m_res["new_alerts"]:
                                    ai_brain.save_memory(f"[VIT Mail] {a['subject']} — {a['snippet'][:110]}", "DEADLINE")
                                summary_lines = [f"• {a['subject']}" for a in m_res["new_alerts"][:4]]
                                send_message(f"[VORTEX 🤖] 🎓 NEW VIT ACADEMIC EMAILS ({m_res.get('spam_blocked', 0)} spam filtered):\n" + "\n".join(summary_lines), target_chat="VORTEX OS")
                except Exception:
                    pass

                if page.locator("#pane-side").count() > 0:
                    if not _status["connected"]:
                        _status["connected"] = True
                        _log("WhatsApp Web connected. Always-on self chat + Zero-Token shortcuts active.")
                        if not _get_active_chat_title(page):
                            _park_on_owner_chat(page)

                if not _status["connected"]:
                    time.sleep(1.5)
                    continue

                if not boot_seeded:
                    boot_seeded = True
                    active_init = _get_active_chat_title(page)
                    for m in _extract_all_messages(page, limit=120):
                        _processed_signatures.add(f"MSG::{active_init}::{m['meta']}::{m['text']}::{m.get('imgSrc', '')}")

                with _lock:
                    while _outgoing_queue:
                        target_chat, msg_to_send = _outgoing_queue.pop(0)
                        prev_chat = _get_active_chat_title(page)
                        if target_chat:
                            _open_chat_by_name(page, target_chat)
                        else:
                            _park_on_owner_chat(page)
                        if _send_in_current_chat(page, msg_to_send):
                            curr = _get_active_chat_title(page)
                            _processed_signatures.add(f"MSG::{curr}::::{msg_to_send}::")
                            time.sleep(0.25)
                        if prev_chat and not _is_owner_chat(page, prev_chat) and not target_chat:
                            _open_chat_by_name(page, prev_chat)

                _scan_sidebar_for_wakeword(page)

                active_chat = _get_active_chat_title(page)
                _status["active_chat"] = active_chat
                is_owner_room = _is_owner_chat(page, active_chat)

                quick_msgs = _extract_all_messages(page, limit=15)
                if quick_msgs:
                    latest = quick_msgs[-1]
                    raw_text = latest["text"]
                    low_text = raw_text.lower()
                    img_src = latest.get("imgSrc", "")
                    msg_sig = f"MSG::{active_chat}::{latest['meta']}::{raw_text}::{img_src}"

                    is_bot_msg = any(low_text.startswith(p) for p in BOT_PREFIXES)
                    if msg_sig not in _processed_signatures and not is_bot_msg:
                        _processed_signatures.add(msg_sig)

                        deep = _needs_deep_context(raw_text)
                        msg_limit = 120 if deep else 30
                        char_cap = 15000 if deep else 4500

                        has_recent_image = latest.get("hasImage") or (
                            len(quick_msgs) >= 2
                            and quick_msgs[-2].get("hasImage")
                            and any(w in low_text for w in ("image", "photo", "pic", "this", "what", "solve", "explain", "read", "vortex"))
                        )

                        if is_owner_room:
                            if deep:
                                _hydrate_chat_once(page, active_chat)
                            msgs = _extract_all_messages(page, limit=msg_limit)
                            context_blob = _build_sanitized_transcript(msgs, active_chat, max_chars=char_cap)
                            img_b64 = _capture_latest_image_b64(page) if has_recent_image else None
                            mode_tag = f"{'VISION+' if img_b64 else ''}{'DEEP-120' if deep else 'FAST-30'}"
                            _status["last_msg"] = f"[Harish | {mode_tag}] {raw_text}"
                            _log(f"[Harish in {active_chat} | {mode_tag} ({len(msgs)} msgs)]: {raw_text}")
                            reply = ai_brain.process_message(
                                raw_text,
                                sender_role="OWNER",
                                chat_name=active_chat,
                                recent_context=context_blob,
                                image_b64=img_b64
                            )
                            _send_in_current_chat(page, reply)
                            _processed_signatures.add(f"MSG::{active_chat}::::{reply}::")
                        else:
                            if "vortex" in low_text:
                                if deep:
                                    _hydrate_chat_once(page, active_chat)
                                msgs = _extract_all_messages(page, limit=msg_limit)
                                context_blob = _build_sanitized_transcript(msgs, active_chat, max_chars=char_cap)
                                img_b64 = _capture_latest_image_b64(page) if has_recent_image else None
                                sender_role, real_contact = _classify_sender(latest, fallback_contact=active_chat)
                                guest_key = f"{active_chat}::{real_contact}".lower()

                                mode_tag = f"{'VISION+' if img_b64 else ''}{'DEEP-120' if deep else 'FAST-30'}"
                                role_tag = "Harish" if sender_role == "OWNER" else f"Guest ({real_contact})"
                                _status["last_msg"] = f"[{role_tag} in {active_chat} | {mode_tag}] {raw_text}"
                                _log(f"[Wake-Word | {role_tag} in {active_chat} | {mode_tag} ({len(msgs)} msgs)] {raw_text}")

                                result = ai_brain.process_message(
                                    raw_text,
                                    sender_role=sender_role,
                                    chat_name=active_chat,
                                    recent_context=context_blob,
                                    guest_key=guest_key,
                                    real_contact_label=real_contact,
                                    image_b64=img_b64
                                )

                                if isinstance(result, dict):
                                    _send_in_current_chat(page, result["reply"])
                                    _processed_signatures.add(f"MSG::{active_chat}::::{result['reply']}::")
                                    time.sleep(0.3)
                                    _park_on_owner_chat(page)
                                    _send_in_current_chat(page, result["summary"])
                                    owner_title = _get_active_chat_title(page)
                                    _processed_signatures.add(f"MSG::{owner_title}::::{result['summary']}::")
                                    time.sleep(0.3)
                                    _open_chat_by_name(page, active_chat)
                                else:
                                    _send_in_current_chat(page, result)
                                    _processed_signatures.add(f"MSG::{active_chat}::::{result}::")

            except Exception as e:
                _log(f"Bridge loop note: {e}")

            time.sleep(0.6)

def start_whatsapp_bridge():
    start_bridge()

class WhatsAppBridge:
    def __init__(self, *args, **kwargs):
        self.status = _status

    @property
    def logs(self):
        return _logs

    @property
    def connected(self):
        return _status.get("connected", False)

    @property
    def last_msg(self):
        return _status.get("last_msg", "")

    @property
    def active_chat(self):
        return _status.get("active_chat", "")

    def start(self):
        threading.Thread(target=start_bridge, daemon=True).start()

    def run(self):
        start_bridge()

    def start_bridge(self):
        threading.Thread(target=start_bridge, daemon=True).start()

    def send_message(self, text, target_chat=None):
        send_message(text, target_chat)

    def send(self, text, target_chat=None):
        send_message(text, target_chat)

    def get_status(self):
        return _status

    def status_dict(self):
        return _status
