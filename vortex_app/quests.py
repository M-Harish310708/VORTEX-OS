import json
import os
import uuid
from datetime import datetime

DB_FILE = "vortex_quests.json"

RANKS = [
    (0, "E-RANK"),
    (300, "D-RANK"),
    (800, "C-RANK"),
    (1600, "B-RANK"),
    (3000, "A-RANK"),
    (5000, "S-RANK")
]

DEFAULT_STATE = {
    "xp": 0,
    "streak": 1,
    "last_active_date": datetime.now().strftime("%Y-%m-%d"),
    "last_daily_reset": datetime.now().strftime("%Y-%m-%d"),
    "penalty_time": "23:59",
    "penalty_xp": 40,
    "penalty_str": 1,
    "penalty_reset_streak": True,
    "mood": "FOCUSED",
    "stats": {
        "STR": 10,
        "INT": 10,
        "DIS": 10
    },
    "quests": []
}

def init_store():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_STATE, f, indent=2)

def _load():
    init_store()
    with open(DB_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in DEFAULT_STATE.items():
        if k not in data:
            data[k] = json.loads(json.dumps(v))
    for q in data.get("quests", []):
        if "recurring" not in q:
            q["recurring"] = False
    return data

from vortex_app import gist_sync

def _save(state):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    gist_sync.push_state_async()

def get_rank(xp):
    current = "E-RANK"
    next_xp = 300
    for i, (threshold, name) in enumerate(RANKS):
        if xp >= threshold:
            current = name
            next_xp = RANKS[i + 1][0] if i + 1 < len(RANKS) else threshold
    return current, next_xp

def get_multiplier(streak):
    return min(2.0, round(1.0 + (streak - 1) * 0.1, 1))

def reset_daily_quests(force=False):
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    state = _load()
    if not force:
        if state.get("last_daily_reset") == today:
            return 0
        if now.hour < 5 or (now.hour == 5 and now.minute < 30):
            return 0
    reset_count = 0
    for q in state.get("quests", []):
        if q.get("recurring") and q.get("status") != "ACTIVE":
            q["status"] = "ACTIVE"
            reset_count += 1
    state["last_daily_reset"] = today
    _save(state)
    return reset_count

def check_and_run_daily_reset():
    return reset_daily_quests(force=False)

def get_state():
    reset_daily_quests(force=False)
    state = _load()
    rank, next_xp = get_rank(state["xp"])
    state["rank"] = rank
    state["next_rank_xp"] = next_xp
    state["multiplier"] = get_multiplier(state["streak"])
    return state

def load_state():
    return get_state()

def get_data():
    return get_state()

def load_data():
    return get_state()

def get_all():
    return get_state()

def format_briefing(*args, **kwargs):
    reset_n = reset_daily_quests(force=False)
    state = get_state()
    active = [f"{'🔁 ' if q.get('recurring') else ''}{q.get('title', '')}" for q in state.get("quests", []) if q.get("status") == "ACTIVE"]
    reset_note = f" ({reset_n} daily quests auto-reset at 05:30)" if reset_n else ""
    return f"[VORTEX 🤖] 🌅 05:45 BRIEFING{reset_note} | {state.get('rank', 'E-RANK')} ({state.get('xp', 0)} XP, {state.get('streak', 1)}x streak). Active: {', '.join(active) if active else 'None queued'}."

def get_briefing(*args, **kwargs):
    return format_briefing(*args, **kwargs)

def generate_briefing(*args, **kwargs):
    return format_briefing(*args, **kwargs)

def add_quest(title, category="ROUTINE", xp=50, recurring=False):
    state = _load()
    q = {
        "id": str(uuid.uuid4())[:8],
        "title": title.strip(),
        "category": category.upper(),
        "xp": max(5, int(xp)),
        "recurring": bool(recurring),
        "status": "ACTIVE",
        "created_at": datetime.now().strftime("%H:%M")
    }
    state["quests"].append(q)
    _save(state)
    return get_state()

def create_quest(title, category="ROUTINE", xp=50, recurring=False):
    return add_quest(title, category, xp, recurring)

def edit_quest(quest_id, title=None, xp=None, category=None, recurring=None):
    state = _load()
    for q in state["quests"]:
        if q["id"] == quest_id:
            if title is not None and str(title).strip():
                q["title"] = str(title).strip()
            if xp is not None:
                q["xp"] = max(5, int(xp))
            if category is not None and str(category).strip():
                q["category"] = str(category).upper()
            if recurring is not None:
                q["recurring"] = bool(recurring)
            break
    _save(state)
    return get_state()

def update_quest(quest_id, title=None, xp=None, category=None, recurring=None):
    return edit_quest(quest_id, title, xp, category, recurring)

def update_penalty_settings(penalty_time=None, penalty_xp=None, penalty_str=None, penalty_reset_streak=None):
    state = _load()
    if penalty_time and len(str(penalty_time).strip()) == 5 and ":" in str(penalty_time):
        state["penalty_time"] = str(penalty_time).strip()
    if penalty_xp is not None:
        state["penalty_xp"] = max(0, int(penalty_xp))
    if penalty_str is not None:
        state["penalty_str"] = max(0, int(penalty_str))
    if penalty_reset_streak is not None:
        state["penalty_reset_streak"] = bool(penalty_reset_streak)
    _save(state)
    return get_state()

def complete_quest(quest_id):
    state = _load()
    today = datetime.now().strftime("%Y-%m-%d")
    if state["last_active_date"] != today:
        state["streak"] += 1
        state["last_active_date"] = today

    mult = get_multiplier(state["streak"])
    for q in state["quests"]:
        if q["id"] == quest_id and q["status"] == "ACTIVE":
            q["status"] = "COMPLETED"
            gained = int(q["xp"] * mult)
            state["xp"] += gained
            cat = q["category"]
            if cat == "FITNESS":
                state["stats"]["STR"] += 2
            elif cat == "STUDY":
                state["stats"]["INT"] += 2
            else:
                state["stats"]["DIS"] += 2
            break

    _save(state)
    return get_state()

def delete_quest(quest_id):
    state = _load()
    state["quests"] = [q for q in state["quests"] if q["id"] != quest_id]
    _save(state)
    return get_state()

def remove_quest(quest_id):
    return delete_quest(quest_id)

def set_mood(mood):
    state = _load()
    state["mood"] = mood.upper()
    _save(state)
    return get_state()

def update_mood(mood):
    return set_mood(mood)

def run_evening_penalty_check():
    state = _load()
    incomplete_fitness = [
        q for q in state["quests"]
        if q["category"] == "FITNESS" and q["status"] == "ACTIVE"
    ]
    if not incomplete_fitness:
        return None

    per_quest_xp = int(state.get("penalty_xp", 40))
    str_drop = int(state.get("penalty_str", 1))
    reset_streak = bool(state.get("penalty_reset_streak", True))
    ptime = state.get("penalty_time", "23:59")

    total_penalty_xp = per_quest_xp * len(incomplete_fitness)
    state["xp"] = max(0, state["xp"] - total_penalty_xp)
    if str_drop > 0:
        state["stats"]["STR"] = max(1, state["stats"]["STR"] - str_drop)
    if reset_streak:
        state["streak"] = 1
    _save(state)
    titles = ", ".join(q["title"] for q in incomplete_fitness)
    streak_note = ", streak reset" if reset_streak else ""
    return f"⚠️ PENALTY ({ptime}): Unfinished fitness quests ({titles}). -{total_penalty_xp} XP, -{str_drop} STR{streak_note}."

def check_fitness_penalty():
    return run_evening_penalty_check()

def run_penalty_check():
    return run_evening_penalty_check()

def reset_all():
    fresh = json.loads(json.dumps(DEFAULT_STATE))
    today = datetime.now().strftime("%Y-%m-%d")
    fresh["last_active_date"] = today
    fresh["last_daily_reset"] = today
    _save(fresh)
    return get_state()

def reset_all_progress():
    return reset_all()

def reset_progress():
    return reset_all()

def reset_state():
    return reset_all()

def __getattr__(name):
    if "briefing" in name:
        return format_briefing
    if "reset_daily" in name:
        return reset_daily_quests
    if "reset_all" in name or "reset_progress" in name:
        return reset_all
    if "penalty" in name:
        return run_evening_penalty_check
    if "state" in name or "data" in name or "quests" in name:
        return get_state
    raise AttributeError(f"module 'vortex_app.quests' has no attribute '{name}'")
