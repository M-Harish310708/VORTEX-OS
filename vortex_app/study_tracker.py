import os
import json
import re
from datetime import datetime, timedelta
from vortex_app import gist_sync

STUDY_FILE = "vortex_study.json"

def _load_study():
    if os.path.exists(STUDY_FILE):
        try:
            with open(STUDY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []

def _save_study(entries):
    with open(STUDY_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)
    gist_sync.push_state_async()

def parse_minutes(raw_str):
    s = (raw_str or "").strip().lower()
    total_mins = 0
    h_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)", s)
    m_match = re.search(r"(\d+)\s*(?:m|min|mins|minute|minutes)", s)
    if h_match:
        total_mins += int(round(float(h_match.group(1)) * 60))
    if m_match:
        total_mins += int(m_match.group(1))
    if total_mins == 0:
        num = re.search(r"^(\d+(?:\.\d+)?)$", s)
        if num:
            val = float(num.group(1))
            total_mins = int(round(val * 60)) if val <= 12 else int(round(val))
    return max(0, total_mins)

def log_session(minutes, subject="General Study", note="", date_str=None):
    mins = int(minutes or 0)
    if mins <= 0:
        return None
    entries = _load_study()
    now = datetime.now()
    entry = {
        "id": f"S{int(now.timestamp()*1000) % 1000000:06d}",
        "date": date_str or now.strftime("%Y-%m-%d"),
        "time": now.strftime("%I:%M %p"),
        "minutes": mins,
        "subject": (subject or "General Study").strip()[:40],
        "note": (note or "").strip()[:120]
    }
    entries.append(entry)
    _save_study(entries)
    return entry

def delete_session(entry_id):
    entries = _load_study()
    new_entries = [e for e in entries if e.get("id") != entry_id]
    if len(new_entries) != len(entries):
        _save_study(new_entries)
        return True
    return False

def get_analytics():
    entries = _load_study()
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")

    by_date = {}
    by_subject = {}
    for e in entries:
        d = e.get("date", today_str)
        m = int(e.get("minutes", 0))
        sub = e.get("subject", "General Study")
        by_date[d] = by_date.get(d, 0) + m
        by_subject[sub] = by_subject.get(sub, 0) + m

    weekly = []
    for i in range(6, -1, -1):
        dt = now - timedelta(days=i)
        ds = dt.strftime("%Y-%m-%d")
        weekly.append({
            "date": ds,
            "label": dt.strftime("%a"),
            "minutes": by_date.get(ds, 0),
            "hours": round(by_date.get(ds, 0) / 60.0, 2)
        })

    monthly = []
    for i in range(29, -1, -1):
        dt = now - timedelta(days=i)
        ds = dt.strftime("%Y-%m-%d")
        monthly.append({
            "date": ds,
            "label": dt.strftime("%d %b"),
            "minutes": by_date.get(ds, 0),
            "hours": round(by_date.get(ds, 0) / 60.0, 2)
        })

    today_mins = by_date.get(today_str, 0)
    week_mins = sum(x["minutes"] for x in weekly)
    month_mins = sum(x["minutes"] for x in monthly)

    return {
        "today_minutes": today_mins,
        "week_minutes": week_mins,
        "month_minutes": month_mins,
        "weekly": weekly,
        "monthly": monthly,
        "subjects": [
            {"subject": k, "minutes": v, "hours": round(v / 60.0, 2)}
            for k, v in sorted(by_subject.items(), key=lambda x: -x[1])
        ],
        "recent": list(reversed(entries[-25:]))
    }
