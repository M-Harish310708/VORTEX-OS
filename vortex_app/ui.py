HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VORTEX OS // HOLOGRAPHIC HUD</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
  <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700;900&family=JetBrains+Mono:wght@400;600;700&display=swap');

    :root {
      --bg-core: #070b12;
      --panel-bg: rgba(13, 19, 31, 0.84);
      --accent-1: #f59e0b;
      --accent-2: #38bdf8;
      --border-glow: rgba(245, 158, 11, 0.38);
      --text-main: #f8fafc;
      --text-muted: #94a3b8;
    }

    body.theme-system {
      --bg-core: #030712;
      --panel-bg: rgba(8, 22, 42, 0.88);
      --accent-1: #06b6d4;
      --accent-2: #3b82f6;
      --border-glow: rgba(6, 182, 212, 0.52);
      --text-main: #e0f2fe;
      --text-muted: #7dd3fc;
    }

    body.theme-carbon {
      --bg-core: #09090b;
      --panel-bg: rgba(24, 24, 27, 0.86);
      --accent-1: #10b981;
      --accent-2: #f59e0b;
      --border-glow: rgba(16, 185, 129, 0.35);
      --text-main: #fafafa;
      --text-muted: #a1a1aa;
    }

    body {
      background-color: var(--bg-core);
      color: var(--text-main);
      font-family: 'JetBrains Mono', monospace;
      overflow-x: hidden;
      background-image:
        radial-gradient(circle at 18% 15%, rgba(56, 189, 248, 0.08), transparent 36%),
        radial-gradient(circle at 84% 80%, rgba(245, 158, 11, 0.08), transparent 40%),
        linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px);
      background-size: 100% 100%, 100% 100%, 38px 38px, 38px 38px;
    }

    .font-hud { font-family: 'Orbitron', sans-serif; }

    .holo-armor {
      background: var(--panel-bg);
      backdrop-filter: blur(14px);
      border: 1px solid var(--border-glow);
      clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px);
      box-shadow: 0 0 28px rgba(0, 0, 0, 0.55), inset 0 0 18px rgba(56, 189, 248, 0.06);
      transition: transform 0.16s ease-out, box-shadow 0.2s ease;
    }

    .holo-armor:hover {
      box-shadow: 0 0 34px rgba(56, 189, 248, 0.14), inset 0 0 22px rgba(245, 158, 11, 0.08);
    }

    .scanline {
      position: fixed;
      inset: 0;
      pointer-events: none;
      background: linear-gradient(to bottom, transparent 50%, rgba(56, 189, 248, 0.02) 51%);
      background-size: 100% 4px;
      z-index: 50;
    }

    @keyframes spinSlow { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
    @keyframes spinRev  { 0% { transform: rotate(360deg); } 100% { transform: rotate(0deg); } }
    .ring-cw  { transform-origin: 100px 100px; animation: spinSlow 24s linear infinite; }
    .ring-ccw { transform-origin: 100px 100px; animation: spinRev 16s linear infinite; }
  </style>
</head>
<body>
  <div class="scanline"></div>
  <div id="root"></div>

  <script type="text/babel">
    const { useState, useEffect } = React;

    const THEMES = [
      { id: "stark", label: "STARK TELEMETRY", cls: "" },
      { id: "system", label: "SYSTEM INTERFACE", cls: "theme-system" },
      { id: "carbon", label: "GLASS & CARBON", cls: "theme-carbon" }
    ];

    const XP_PRESETS = [25, 50, 100, 150, 250];
    const MEM_CATS = ["CORE", "ACADEMIC", "SCHEDULE", "PREFERENCE", "GENERAL"];

    function TiltCard({ children, className = "" }) {
      const [tf, setTf] = useState("perspective(1200px) rotateX(0deg) rotateY(0deg)");
      const onMove = (e) => {
        const r = e.currentTarget.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        setTf(`perspective(1200px) rotateX(${(-y * 5).toFixed(2)}deg) rotateY(${(x * 5).toFixed(2)}deg)`);
      };
      const onLeave = () => setTf("perspective(1200px) rotateX(0deg) rotateY(0deg)");
      return (
        <div onMouseMove={onMove} onMouseLeave={onLeave} style={{ transform: tf }} className={`holo-armor ${className}`}>
          {children}
        </div>
      );
    }

    function getCountdownToTime(hhmm) {
      const parts = (hhmm || "23:59").split(":");
      const hh = Number(parts[0]) || 23;
      const mm = Number(parts[1]) || 59;
      const now = new Date();
      const target = new Date(now);
      target.setHours(hh, mm, 0, 0);
      if (now >= target) target.setDate(target.getDate() + 1);
      const diff = Math.max(0, Math.floor((target - now) / 1000));
      const h = String(Math.floor(diff / 3600)).padStart(2, "0");
      const m = String(Math.floor((diff % 3600) / 60)).padStart(2, "0");
      const s = String(diff % 60).padStart(2, "0");
      return `${h}:${m}:${s}`;
    }

    function App() {
      const [themeIdx, setThemeIdx] = useState(() => Number(localStorage.getItem("vortex_theme_idx") || 0));
      const [tab, setTab] = useState("quests");
      const [studyData, setStudyData] = useState({ today_minutes: 0, week_minutes: 0, month_minutes: 0, weekly: [], monthly: [], subjects: [], recent: [] });
      const [studyMins, setStudyMins] = useState("60");
      const [studySubj, setStudySubj] = useState("BACSE104 (C/C++)");
      const [studyNote, setStudyNote] = useState("");
      const [studyGraphMode, setStudyGraphMode] = useState("weekly");
      const loadStudy = async () => {
        try {
          const r = await fetch("/api/study");
          if (r.ok) setStudyData(await r.json());
        } catch {}
      };
      useEffect(() => {
        loadStudy();
        const siv = setInterval(loadStudy, 15000);
        return () => clearInterval(siv);
      }, []);
      const addStudySession = async (e) => {
        e.preventDefault();
        const m = Math.max(1, Number(studyMins) || 0);
        const r = await fetch("/api/study/add", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ minutes: m, subject: studySubj, note: studyNote })
        });
        if (r.ok) setStudyData(await r.json());
        setStudyNote("");
      };
      const delStudySession = async (id) => {
        const r = await fetch("/api/study/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id })
        });
        if (r.ok) setStudyData(await r.json());
      };

      const [wfData, setWfData] = useState({ timetable: {}, checkins: [], today_day: "MON" });
      const [wfDay, setWfDay] = useState("TODAY");
      const [wfOrigin, setWfOrigin] = useState("BUS_BAY");
      const [wfBlockView, setWfBlockView] = useState(null);
      const [gpsCoords, setGpsCoords] = useState(null);

      const loadWayfinder = async () => {
        try {
          const r = await fetch("/api/wayfinder");
          const d = await r.json();
          setWfData(d);
        } catch (e) {}
      };

      useEffect(() => {
        loadWayfinder();
        const iv = setInterval(loadWayfinder, 15000);
        return () => clearInterval(iv);
      }, []);

      const toggleCheckIn = async (cid) => {
        try {
          const r = await fetch("/api/checkin", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id: cid })
          });
          const d = await r.json();
          if (d.ok) setWfData(prev => ({ ...prev, checkins: d.checkins }));
        } catch (e) {}
      };

      const editClassRoom = async (day, cid, oldRoom) => {
        const nr = prompt("Enter updated Room (e.g., AB1-301 or AB3-104):", oldRoom);
        if (!nr || !nr.trim()) return;
        await fetch("/api/timetable/update", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ day, id: cid, room: nr.trim() })
        });
        loadWayfinder();
      };

      const locateGps = () => {
        if (!navigator.geolocation) return alert("GPS not supported in this browser.");
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            const { latitude, longitude } = pos.coords;
            setGpsCoords(`${latitude.toFixed(5)}, ${longitude.toFixed(5)}`);
            if (latitude < 12.8415) setWfOrigin("BUS_BAY");
            else if (longitude < 80.1538) setWfOrigin("AB1");
            else if (latitude > 12.8435) setWfOrigin("AB3");
            else setWfOrigin("NORTH_SQ");
          },
          () => alert("Allow location permission or tap a campus pin manually.")
        );
      };
      const [state, setState] = useState({
        rank: "E-RANK",
        xp: 0,
        next_rank_xp: 300,
        streak: 1,
        multiplier: 1.0,
        penalty_time: "23:59",
        penalty_xp: 40,
        penalty_str: 1,
        penalty_reset_streak: true,
        mood: "FOCUSED",
        stats: { STR: 10, INT: 10, DIS: 10 },
        quests: [],
        wa_logs: []
      });
      const [countdown, setCountdown] = useState(getCountdownToTime("23:59"));
      const [wa, setWa] = useState({ connected: false, last_msg: "", active_chat: "" });
      const [title, setTitle] = useState("");
      const [category, setCategory] = useState("FITNESS");
      const [xp, setXp] = useState(50);
      const [recurring, setRecurring] = useState(true);

      const [editingId, setEditingId] = useState(null);
      const [editTitle, setEditTitle] = useState("");
      const [editXp, setEditXp] = useState(50);
      const [editCat, setEditCat] = useState("FITNESS");
      const [editRec, setEditRec] = useState(false);

      const [memories, setMemories] = useState([]);
      const [newMemNote, setNewMemNote] = useState("");
      const [newMemCat, setNewMemCat] = useState("GENERAL");
      const [memFilter, setMemFilter] = useState("ALL");
      const [editMemId, setEditMemId] = useState(null);
      const [editMemNote, setEditMemNote] = useState("");
      const [editMemCat, setEditMemCat] = useState("GENERAL");

      const [pTime, setPTime] = useState("23:59");
      const [pXp, setPXp] = useState(40);
      const [pStr, setPStr] = useState(1);
      const [pStreakReset, setPStreakReset] = useState(true);
      const [penaltySavedMsg, setPenaltySavedMsg] = useState("");

      const [chatInput, setChatInput] = useState("");
      const [sendingChat, setSendingChat] = useState(false);
      const [messages, setMessages] = useState([
        { sender: "VORTEX", text: "Holographic telemetry online. Memory Bank & Quest protocols armed." }
      ]);

      useEffect(() => {
        const th = THEMES[themeIdx] || THEMES[0];
        document.body.className = th.cls;
        localStorage.setItem("vortex_theme_idx", String(themeIdx));
      }, [themeIdx]);

      useEffect(() => {
        const timer = setInterval(() => {
          setCountdown(getCountdownToTime(state.penalty_time || "23:59"));
        }, 1000);
        return () => clearInterval(timer);
      }, [state.penalty_time]);

      const fetchMemories = async () => {
        try {
          const mr = await fetch("/api/memory");
          if (mr.ok) {
            const md = await mr.json();
            if (Array.isArray(md.memories)) setMemories(md.memories);
          }
        } catch (e) {}
      };

      const fetchState = async () => {
        for (const ep of ["/api/state", "/api/data", "/api/quests", "/state"]) {
          try {
            const r = await fetch(ep);
            if (r.ok) {
              const d = await r.json();
              if (d && typeof d === "object") {
                setState((prev) => ({
                  ...prev,
                  ...d,
                  stats: d.stats || prev.stats,
                  quests: Array.isArray(d.quests) ? d.quests : prev.quests,
                  wa_logs: Array.isArray(d.wa_logs) ? d.wa_logs : prev.wa_logs
                }));
                if (d.penalty_time) setPTime(d.penalty_time);
                if (d.penalty_xp !== undefined) setPXp(d.penalty_xp);
                if (d.penalty_str !== undefined) setPStr(d.penalty_str);
                if (d.penalty_reset_streak !== undefined) setPStreakReset(Boolean(d.penalty_reset_streak));
                break;
              }
            }
          } catch (e) {}
        }
        try {
          const wr = await fetch("/api/wa/status");
          if (wr.ok) setWa(await wr.json());
        } catch (e) {}
        fetchMemories();
      };

      useEffect(() => {
        fetchState();
        const t = setInterval(fetchState, 4000);
        return () => clearInterval(t);
      }, []);

      const postJson = async (urls, payload) => {
        const list = Array.isArray(urls) ? urls : [urls];
        for (const u of list) {
          try {
            const r = await fetch(u, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(payload || {})
            });
            if (r.ok) return await r.json();
          } catch (e) {}
        }
        return { ok: false };
      };

      const addQuest = async (e) => {
        e.preventDefault();
        if (!title.trim()) return;
        await postJson(["/api/quest/add", "/api/add_quest"], {
          title: title.trim(),
          category,
          xp: Math.max(5, Number(xp) || 50),
          recurring: Boolean(recurring)
        });
        setTitle("");
      };

      const startEdit = (q) => {
        setEditingId(q.id);
        setEditTitle(q.title);
        setEditXp(q.xp);
        setEditCat(q.category);
        setEditRec(Boolean(q.recurring));
      };

      const saveEdit = async (id) => {
        await postJson(["/api/quest/edit", "/api/edit_quest"], {
          id,
          title: editTitle,
          xp: Math.max(5, Number(editXp) || 50),
          category: editCat,
          recurring: Boolean(editRec)
        });
        setEditingId(null);
      };

      const addMemoryItem = async (e) => {
        e.preventDefault();
        if (!newMemNote.trim()) return;
        const d = await postJson(["/api/memory/add"], { note: newMemNote.trim(), category: newMemCat });
        if (d && Array.isArray(d.memories)) setMemories(d.memories);
        setNewMemNote("");
      };

      const startMemEdit = (m) => {
        setEditMemId(m.id);
        setEditMemNote(m.note);
        setEditMemCat(m.cat || "GENERAL");
      };

      const saveMemEdit = async (id) => {
        const d = await postJson(["/api/memory/edit"], { id, note: editMemNote, category: editMemCat });
        if (d && Array.isArray(d.memories)) setMemories(d.memories);
        setEditMemId(null);
      };

      const deleteMemItem = async (id) => {
        const d = await postJson(["/api/memory/delete"], { id });
        if (d && Array.isArray(d.memories)) setMemories(d.memories);
      };

      const savePenaltyConfig = async (e) => {
        e.preventDefault();
        await postJson(["/api/penalty/config", "/api/penalty_settings"], {
          penalty_time: pTime,
          penalty_xp: Math.max(0, Number(pXp) || 0),
          penalty_str: Math.max(0, Number(pStr) || 0),
          penalty_reset_streak: Boolean(pStreakReset)
        });
        setPenaltySavedMsg("SAVED ✓");
        setTimeout(() => setPenaltySavedMsg(""), 2500);
      };

      const completeQuest = async (id) => {
        await postJson(["/api/quest/complete", "/api/complete_quest"], { id });
      };

      const deleteQuest = async (id) => {
        await postJson(["/api/quest/delete", "/api/delete_quest"], { id });
      };

      const setMood = async (m) => {
        await postJson(["/api/mood", "/api/set_mood"], { mood: m });
      };

      const resetAll = async () => {
        if (!confirm("Reset all VORTEX XP, stats, and quests?")) return;
        await postJson(["/api/reset", "/api/reset_all"], {});
      };

      const sendChat = async (e) => {
        e.preventDefault();
        if (!chatInput.trim() || sendingChat) return;
        const msg = chatInput.trim();
        setMessages((m) => [...m, { sender: "HARISH", text: msg }]);
        setChatInput("");
        setSendingChat(true);
        const res = await postJson(["/api/chat"], { message: msg });
        setSendingChat(false);
        if (res && res.reply) {
          setMessages((m) => [...m, { sender: "VORTEX", text: res.reply }]);
          fetchMemories();
        }
      };

      const pct = Math.min(100, Math.round(((state.xp || 0) / Math.max(1, state.next_rank_xp || 300)) * 100));
      const strokeOffset = 502 - (502 * pct) / 100;
      const activeCount = (state.quests || []).filter((q) => q.status === "ACTIVE").length;
      const filteredMemories = memFilter === "ALL" ? memories : memories.filter((m) => (m.cat || "GENERAL") === memFilter);

      return (
        <div className="max-w-6xl mx-auto p-4 md:p-6 space-y-6 relative z-10">
          <TiltCard className="p-4 md:p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="relative w-12 h-12 flex items-center justify-center rounded-full border border-amber-400/50 bg-slate-900/90">
                <img src="/logo.png" onError={(e) => { e.target.style.display = "none"; }} className="w-9 h-9 object-contain" />
                <span className="font-hud text-amber-400 font-black text-sm">V//X</span>
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="font-hud text-xl md:text-2xl font-black tracking-[0.2em] text-amber-400">VORTEX OS</h1>
                  <span className="text-[10px] px-2 py-0.5 border border-sky-400/40 text-sky-300 bg-sky-500/10">MK-VI HUD</span>
                </div>
                <p className="text-xs text-slate-400 mt-0.5">
                  PENALTY IN <span className="text-rose-400 font-bold">{countdown}</span> ({state.penalty_time || "23:59"}) • -{state.penalty_xp ?? 40} XP / -{state.penalty_str ?? 1} STR
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={() => setThemeIdx((themeIdx + 1) % THEMES.length)}
                className="px-3 py-1.5 text-xs font-bold border border-amber-400/60 bg-amber-500/15 text-amber-300 hover:bg-amber-500/25 transition"
              >
                THEME: {THEMES[themeIdx].label}
              </button>
              {["quests", "study", "memory", "ai", "wayfinder", "system"].map((t) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`px-3 py-1.5 text-xs uppercase font-bold tracking-wider border transition ${
                    tab === t
                      ? "bg-sky-500/20 border-sky-400 text-sky-300 shadow-[0_0_12px_rgba(56,189,248,0.3)]"
                      : "border-slate-700/80 text-slate-400 hover:text-white"
                  }`}
                >
                  {t === "memory" ? `MEMORY (${memories.length})` : t}
                </button>
              ))}
            </div>
          </TiltCard>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <TiltCard className="lg:col-span-4 p-5 flex flex-col items-center justify-center">
              <div className="relative w-48 h-48 flex items-center justify-center">
                <svg viewBox="0 0 200 200" className="w-full h-full">
                  <circle cx="100" cy="100" r="88" fill="none" stroke="rgba(56,189,248,0.18)" strokeWidth="2" strokeDasharray="6 6" className="ring-cw" />
                  <circle cx="100" cy="100" r="80" fill="none" stroke="rgba(148,163,184,0.15)" strokeWidth="8" />
                  <circle
                    cx="100" cy="100" r="80" fill="none"
                    stroke="url(#arcGrad)" strokeWidth="8" strokeLinecap="round"
                    strokeDasharray="502" strokeDashoffset={strokeOffset}
                    transform="rotate(-90 100 100)"
                  />
                  <circle cx="100" cy="100" r="64" fill="none" stroke="rgba(245,158,11,0.3)" strokeWidth="1.5" strokeDasharray="14 8" className="ring-ccw" />
                  <defs>
                    <linearGradient id="arcGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#f59e0b" />
                      <stop offset="100%" stopColor="#38bdf8" />
                    </linearGradient>
                  </defs>
                </svg>
                <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                  <span className="text-[10px] tracking-widest text-sky-400">CLASSIFICATION</span>
                  <span className="font-hud text-xl font-black text-amber-400">{state.rank}</span>
                  <span className="text-xs text-slate-300 mt-1">{state.xp} / {state.next_rank_xp} XP</span>
                  <span className="text-[11px] text-emerald-400 mt-0.5">{state.streak}D STREAK ({state.multiplier}x)</span>
                </div>
              </div>
            </TiltCard>

            <div className="lg:col-span-8 flex flex-col justify-between gap-4">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                {[
                  { key: "STR", label: "STR // PHYSICAL", color: "from-amber-500 to-rose-500" },
                  { key: "INT", label: "INT // NEURAL", color: "from-sky-400 to-indigo-500" },
                  { key: "DIS", label: "DIS // ROUTINE", color: "from-emerald-400 to-teal-500" }
                ].map((s) => {
                  const val = (state.stats && state.stats[s.key]) || 10;
                  return (
                    <TiltCard key={s.key} className="p-4">
                      <div className="flex justify-between items-center text-xs mb-2">
                        <span className="text-slate-400 font-bold">{s.label}</span>
                        <span className="font-hud text-amber-400 font-bold">LV.{val}</span>
                      </div>
                      <div className="w-full h-2.5 bg-slate-900/90 border border-slate-700/70 overflow-hidden">
                        <div className={`h-full bg-gradient-to-r ${s.color}`} style={{ width: `${Math.min(100, val * 2.5)}%` }} />
                      </div>
                    </TiltCard>
                  );
                })}
              </div>

              <TiltCard className="p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-400">TELEMETRY MOOD:</span>
                  {["FOCUSED", "GRIND", "RECOVER", "CHAOS"].map((m) => (
                    <button
                      key={m}
                      onClick={() => setMood(m)}
                      className={`px-2.5 py-1 border text-[11px] font-bold transition ${
                        state.mood === m
                          ? "border-amber-400 bg-amber-500/20 text-amber-300"
                          : "border-slate-700 text-slate-400 hover:text-white"
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                <div className="text-xs text-sky-300">
                  ACTIVE DIRECTIVES: <strong>{activeCount}</strong> • MEMORIES: <strong>{memories.length}</strong>
                </div>
              </TiltCard>
            </div>
          </div>

          {tab === "quests" && (
            <div className="space-y-4">
              <TiltCard className="p-4 space-y-3">
                <form onSubmit={addQuest} className="flex flex-wrap items-center gap-2.5">
                  <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Enter new quest directive..."
                    className="flex-1 min-w-[200px] bg-slate-950/90 border border-slate-700 px-3 py-2 text-sm text-white focus:border-sky-400 outline-none"
                  />
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="bg-slate-950/90 border border-slate-700 px-3 py-2 text-sm text-sky-300 outline-none"
                  >
                    <option value="FITNESS">FITNESS (STR)</option>
                    <option value="STUDY">STUDY (INT)</option>
                    <option value="ROUTINE">ROUTINE (DIS)</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => setRecurring(!recurring)}
                    className={`px-3 py-2 text-xs font-bold border transition ${
                      recurring
                        ? "border-amber-400 bg-amber-500/20 text-amber-300"
                        : "border-slate-700 bg-slate-950/90 text-slate-400"
                    }`}
                  >
                    {recurring ? "🔁 DAILY (05:30 RESET)" : "📌 ONE-TIME"}
                  </button>
                  <div className="flex items-center gap-1 bg-slate-950/90 border border-slate-700 px-2 py-1">
                    <span className="text-[10px] text-slate-400">XP</span>
                    <input
                      type="number"
                      min="5"
                      step="5"
                      value={xp}
                      onChange={(e) => setXp(e.target.value)}
                      className="w-16 bg-transparent text-sm text-amber-300 font-bold outline-none"
                    />
                  </div>
                  <button className="bg-amber-500 hover:bg-amber-400 text-slate-950 font-hud font-bold px-5 py-2 text-xs tracking-wider">
                    + DEPLOY
                  </button>
                </form>

                <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                  <span>QUICK XP TIERS:</span>
                  {XP_PRESETS.map((val) => (
                    <button
                      key={val}
                      type="button"
                      onClick={() => setXp(val)}
                      className={`px-2 py-0.5 border transition ${
                        Number(xp) === val
                          ? "border-amber-400 bg-amber-500/20 text-amber-300 font-bold"
                          : "border-slate-700 hover:border-slate-500 text-slate-300"
                      }`}
                    >
                      +{val} XP
                    </button>
                  ))}
                </div>
              </TiltCard>

              <div className="space-y-2.5">
                {(state.quests || []).length === 0 && (
                  <TiltCard className="p-6 text-center text-xs text-slate-400">
                    No active quest directives queued. Deploy one above or message VORTEX on WhatsApp.
                  </TiltCard>
                )}
                {(state.quests || []).map((q) => (
                  <TiltCard key={q.id} className="p-3.5">
                    {editingId === q.id ? (
                      <div className="flex flex-wrap items-center gap-2">
                        <input
                          value={editTitle}
                          onChange={(e) => setEditTitle(e.target.value)}
                          className="flex-1 min-w-[180px] bg-slate-950 border border-sky-400 px-2.5 py-1 text-sm text-white outline-none"
                        />
                        <select
                          value={editCat}
                          onChange={(e) => setEditCat(e.target.value)}
                          className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-sky-300"
                        >
                          <option value="FITNESS">FITNESS</option>
                          <option value="STUDY">STUDY</option>
                          <option value="ROUTINE">ROUTINE</option>
                        </select>
                        <button
                          type="button"
                          onClick={() => setEditRec(!editRec)}
                          className={`px-2 py-1 text-xs border ${editRec ? "border-amber-400 text-amber-300" : "border-slate-700 text-slate-400"}`}
                        >
                          {editRec ? "🔁 DAILY" : "📌 ONCE"}
                        </button>
                        <input
                          type="number"
                          min="5"
                          step="5"
                          value={editXp}
                          onChange={(e) => setEditXp(e.target.value)}
                          className="w-20 bg-slate-950 border border-amber-400 px-2 py-1 text-xs text-amber-300 font-bold"
                        />
                        <button
                          onClick={() => saveEdit(q.id)}
                          className="px-3 py-1 text-xs font-bold bg-sky-500 text-slate-950"
                        >
                          SAVE
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          className="px-2 py-1 text-xs border border-slate-600 text-slate-300"
                        >
                          CANCEL
                        </button>
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className={`text-[10px] font-bold px-2 py-0.5 border ${
                            q.category === "FITNESS" ? "border-rose-500/50 bg-rose-500/15 text-rose-300" :
                            q.category === "STUDY" ? "border-sky-500/50 bg-sky-500/15 text-sky-300" :
                            "border-emerald-500/50 bg-emerald-500/15 text-emerald-300"
                          }`}>
                            {q.category}
                          </span>
                          <span className={`text-[10px] font-bold px-2 py-0.5 border ${
                            q.recurring
                              ? "border-amber-400/50 bg-amber-500/15 text-amber-300"
                              : "border-slate-600 bg-slate-800/70 text-slate-300"
                          }`}>
                            {q.recurring ? "🔁 DAILY" : "📌 ONCE"}
                          </span>
                          <span className={`text-sm font-semibold ${q.status === "COMPLETED" ? "line-through text-slate-500" : "text-white"}`}>
                            {q.title}
                          </span>
                          <span className="text-xs text-amber-400 font-bold">+{q.xp} XP</span>
                          {q.status === "ACTIVE" && q.category === "FITNESS" && (
                            <span className="text-[11px] text-rose-400 font-mono">⏱ {countdown}</span>
                          )}
                        </div>

                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => startEdit(q)}
                            className="px-2.5 py-1 text-xs font-bold bg-sky-500/15 border border-sky-400/50 text-sky-300 hover:bg-sky-500/25"
                          >
                            EDIT
                          </button>
                          {q.status === "ACTIVE" ? (
                            <button
                              onClick={() => completeQuest(q.id)}
                              className="px-3 py-1 text-xs font-bold bg-emerald-500/20 border border-emerald-400/60 text-emerald-300 hover:bg-emerald-500/30"
                            >
                              CLEAR
                            </button>
                          ) : (
                            <span className="text-[11px] text-emerald-400 font-bold px-2">CLEARED ✓</span>
                          )}
                          <button
                            onClick={() => deleteQuest(q.id)}
                            className="px-2.5 py-1 text-xs font-bold bg-rose-500/15 border border-rose-500/50 text-rose-300 hover:bg-rose-500/25"
                          >
                            DEL
                          </button>
                        </div>
                      </div>
                    )}
                  </TiltCard>
                ))}
              </div>
            </div>
          )}

          {tab === "memory" && (
            <div className="space-y-4">
              <TiltCard className="p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-hud text-sm font-bold text-amber-400">NEURAL MEMORY BANK // {memories.length} STORED ENTRIES</h2>
                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    {["ALL", ...MEM_CATS].map((c) => (
                      <button
                        key={c}
                        onClick={() => setMemFilter(c)}
                        className={`px-2 py-0.5 border font-bold transition ${
                          memFilter === c
                            ? "border-sky-400 bg-sky-500/20 text-sky-300"
                            : "border-slate-700 text-slate-400 hover:text-white"
                        }`}
                      >
                        {c}
                      </button>
                    ))}
                  </div>
                </div>

                <form onSubmit={addMemoryItem} className="flex flex-wrap items-center gap-2.5">
                  <select
                    value={newMemCat}
                    onChange={(e) => setNewMemCat(e.target.value)}
                    className="bg-slate-950/90 border border-slate-700 px-3 py-2 text-xs text-sky-300 font-bold outline-none"
                  >
                    {MEM_CATS.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <input
                    value={newMemNote}
                    onChange={(e) => setNewMemNote(e.target.value)}
                    placeholder="Lock a new persistent fact into VORTEX memory..."
                    className="flex-1 min-w-[220px] bg-slate-950/90 border border-slate-700 px-3 py-2 text-sm text-white focus:border-amber-400 outline-none"
                  />
                  <button className="bg-amber-500 hover:bg-amber-400 text-slate-950 font-hud font-bold px-5 py-2 text-xs tracking-wider">
                    + LOCK MEMORY
                  </button>
                </form>
              </TiltCard>

              <div className="space-y-2.5">
                {filteredMemories.length === 0 && (
                  <TiltCard className="p-6 text-center text-xs text-slate-400">
                    No memory entries in this category yet. Add one above or tell VORTEX "remember ..." on WhatsApp.
                  </TiltCard>
                )}
                {filteredMemories.map((m) => (
                  <TiltCard key={m.id} className="p-3.5">
                    {editMemId === m.id ? (
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-hud text-amber-400 font-bold">{m.id}</span>
                        <select
                          value={editMemCat}
                          onChange={(e) => setEditMemCat(e.target.value)}
                          className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-sky-300"
                        >
                          {MEM_CATS.map((c) => <option key={c} value={c}>{c}</option>)}
                        </select>
                        <input
                          value={editMemNote}
                          onChange={(e) => setEditMemNote(e.target.value)}
                          className="flex-1 min-w-[200px] bg-slate-950 border border-amber-400 px-2.5 py-1 text-sm text-white outline-none"
                        />
                        <button
                          onClick={() => saveMemEdit(m.id)}
                          className="px-3 py-1 text-xs font-bold bg-sky-500 text-slate-950"
                        >
                          SAVE
                        </button>
                        <button
                          onClick={() => setEditMemId(null)}
                          className="px-2 py-1 text-xs border border-slate-600 text-slate-300"
                        >
                          CANCEL
                        </button>
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <span className="font-hud text-xs font-bold text-amber-400">{m.id}</span>
                          <span className="text-[10px] font-bold px-2 py-0.5 border border-sky-500/50 bg-sky-500/15 text-sky-300">
                            {m.cat || "GENERAL"}
                          </span>
                          <span className="text-sm text-white">{m.note}</span>
                          <span className="text-[10px] text-slate-500">{m.time}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => startMemEdit(m)}
                            className="px-2.5 py-1 text-xs font-bold bg-sky-500/15 border border-sky-400/50 text-sky-300 hover:bg-sky-500/25"
                          >
                            EDIT
                          </button>
                          <button
                            onClick={() => deleteMemItem(m.id)}
                            className="px-2.5 py-1 text-xs font-bold bg-rose-500/15 border border-rose-500/50 text-rose-300 hover:bg-rose-500/25"
                          >
                            DEL
                          </button>
                        </div>
                      </div>
                    )}
                  </TiltCard>
                ))}
              </div>
            </div>
          )}

          {tab === "ai" && (
            <TiltCard className="p-4 space-y-4">
              <div className="flex justify-between items-center text-xs text-slate-400">
                <span>DIRECT NEURAL UPLINK // ZERO-TOKEN SHORTCUTS ENABLED</span>
                <span className="text-amber-400 font-bold">MOOD: {state.mood}</span>
              </div>
              <div className="h-72 overflow-y-auto space-y-2.5 bg-slate-950/90 p-3.5 border border-slate-800">
                {messages.map((m, i) => (
                  <div key={i} className={`text-sm leading-relaxed ${m.sender === "HARISH" ? "text-amber-300" : "text-sky-300"}`}>
                    <strong className="font-hud text-xs">[{m.sender}]:</strong> {m.text}
                  </div>
                ))}
              </div>
              <form onSubmit={sendChat} className="flex gap-2">
                <input
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  placeholder="Query VORTEX (e.g., 'memories', 'remember ...', 'status', or ask anything)..."
                  className="flex-1 bg-slate-950/90 border border-slate-700 px-3 py-2 text-sm text-white focus:border-sky-400 outline-none"
                />
                <button className="bg-sky-500 hover:bg-sky-400 text-slate-950 font-hud font-bold px-5 py-2 text-xs">
                  {sendingChat ? "..." : "TRANSMIT"}
                </button>
              </form>
            </TiltCard>
          )}

          {tab === "study" && (() => {
            const fmtHM = (m) => `${Math.floor((m||0)/60)}h ${(m||0)%60}m`;
            const chartList = studyGraphMode === "weekly" ? (studyData.weekly || []) : (studyData.monthly || []);
            const maxHrs = Math.max(2, ...chartList.map(x => x.hours || 0));
            return (
              <div className="space-y-4">
                <div className="grid grid-cols-3 gap-3">
                  <div className="p-3 rounded-xl border border-cyan-500/30 bg-slate-900/70">
                    <div className="text-[10px] tracking-widest opacity-70 uppercase">Today Logged</div>
                    <div className="text-xl font-bold text-cyan-300 mt-0.5">{fmtHM(studyData.today_minutes)}</div>
                  </div>
                  <div className="p-3 rounded-xl border border-emerald-500/30 bg-slate-900/70">
                    <div className="text-[10px] tracking-widest opacity-70 uppercase">7-Day Total</div>
                    <div className="text-xl font-bold text-emerald-300 mt-0.5">{fmtHM(studyData.week_minutes)}</div>
                  </div>
                  <div className="p-3 rounded-xl border border-purple-500/30 bg-slate-900/70">
                    <div className="text-[10px] tracking-widest opacity-70 uppercase">30-Day Total</div>
                    <div className="text-xl font-bold text-purple-300 mt-0.5">{fmtHM(studyData.month_minutes)}</div>
                  </div>
                </div>

                <form onSubmit={addStudySession} className="p-3.5 rounded-xl border border-cyan-500/30 bg-slate-900/70 flex flex-wrap gap-2 items-center">
                  <select value={studySubj} onChange={e => setStudySubj(e.target.value)} className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-cyan-100">
                    <option value="BACSE104 (C/C++)">BACSE104 (C/C++)</option>
                    <option value="BACSE103 (Comp Struct)">BACSE103 (Comp Struct)</option>
                    <option value="BACHY105 (Chemistry)">BACHY105 (Chemistry)</option>
                    <option value="BAMAT207 (Prob & Stats)">BAMAT207 (Prob & Stats)</option>
                    <option value="BAGER101 (German)">BAGER101 (German)</option>
                    <option value="BAHUM101 (India Studies)">BAHUM101 (India Studies)</option>
                    <option value="BAHUM112 (Psychology)">BAHUM112 (Psychology)</option>
                    <option value="VORTEX / Coding">VORTEX / Coding</option>
                  </select>
                  <input type="number" min="5" max="720" value={studyMins} onChange={e => setStudyMins(e.target.value)} placeholder="Mins" className="w-24 px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-cyan-100" />
                  <input type="text" value={studyNote} onChange={e => setStudyNote(e.target.value)} placeholder="Topic / Chapter (optional)" className="flex-1 min-w-[140px] px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-cyan-100" />
                  <button type="submit" className="px-4 py-2 rounded-lg bg-cyan-500/20 border border-cyan-400/50 text-cyan-200 text-xs font-bold hover:bg-cyan-500/30">+ LOG SESSION</button>
                </form>

                <div className="p-4 rounded-xl border border-cyan-500/30 bg-slate-900/70">
                  <div className="flex items-center justify-between mb-3">
                    <div className="text-xs font-bold tracking-wider text-cyan-300 uppercase">
                      Study Telemetry Graph ({studyGraphMode === "weekly" ? "Last 7 Days" : "Last 30 Days"})
                    </div>
                    <div className="flex gap-1.5">
                      <button type="button" onClick={() => setStudyGraphMode("weekly")} className={`px-2.5 py-1 rounded text-[11px] font-bold border ${studyGraphMode === "weekly" ? "border-cyan-400 bg-cyan-500/20 text-cyan-200" : "border-slate-700 text-slate-400"}`}>WEEKLY</button>
                      <button type="button" onClick={() => setStudyGraphMode("monthly")} className={`px-2.5 py-1 rounded text-[11px] font-bold border ${studyGraphMode === "monthly" ? "border-cyan-400 bg-cyan-500/20 text-cyan-200" : "border-slate-700 text-slate-400"}`}>MONTHLY</button>
                    </div>
                  </div>
                  <div className="h-36 flex items-end gap-1.5 pt-4 border-b border-slate-800">
                    {chartList.map((d, idx) => {
                      const pct = Math.min(100, Math.round(((d.hours || 0) / maxHrs) * 100));
                      return (
                        <div key={idx} className="flex-1 flex flex-col items-center h-full justify-end" title={`${d.date}: ${d.hours}h (${d.minutes}m)`}>
                          {studyGraphMode === "weekly" && d.hours > 0 && <span className="text-[10px] text-cyan-200 mb-1">{d.hours}h</span>}
                          <div style={{ height: `${Math.max(4, pct)}%` }} className={`w-full rounded-t transition-all ${d.minutes > 0 ? "bg-gradient-to-t from-cyan-600 to-emerald-400" : "bg-slate-800/70"}`}></div>
                        </div>
                      );
                    })}
                  </div>
                  <div className="flex justify-between text-[10px] text-slate-400 mt-1.5">
                    {studyGraphMode === "weekly"
                      ? chartList.map((d, i) => <span key={i} className="flex-1 text-center">{d.label}</span>)
                      : <><span>{chartList[0] ? chartList[0].label : "30d ago"}</span><span>15d ago</span><span>Today</span></>
                    }
                  </div>
                </div>

                {(studyData.subjects || []).length > 0 && (
                  <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-900/50">
                    <div className="text-xs font-bold tracking-wider text-slate-300 uppercase mb-2">Subject Breakdown (All-Time)</div>
                    <div className="flex flex-wrap gap-2">
                      {studyData.subjects.map((s, i) => (
                        <span key={i} className="px-2.5 py-1 rounded-lg bg-slate-950 border border-cyan-500/30 text-xs text-cyan-200">
                          {s.subject}: <strong>{s.hours}h</strong>
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-900/50 space-y-2">
                  <div className="text-xs font-bold tracking-wider text-slate-300 uppercase">Recent Study Sessions</div>
                  {(studyData.recent || []).length === 0 && (
                    <div className="text-xs text-slate-400">No study sessions logged yet. Add one above or send "!study 1.5h BACSE104" on WhatsApp!</div>
                  )}
                  {(studyData.recent || []).map((e) => (
                    <div key={e.id} className="flex items-center justify-between text-xs p-2 rounded-lg bg-slate-950/80 border border-slate-800">
                      <div>
                        <span className="font-bold text-cyan-300">{e.subject}</span>
                        <span className="ml-2 text-emerald-300 font-semibold">{fmtHM(e.minutes)}</span>
                        {e.note && <span className="ml-2 text-slate-400">— {e.note}</span>}
                        <span className="ml-2 text-[10px] text-slate-500">({e.date} {e.time})</span>
                      </div>
                      <button type="button" onClick={() => delStudySession(e.id)} className="px-2 py-0.5 rounded text-[10px] border border-rose-500/40 text-rose-300 hover:bg-rose-500/20">DEL</button>
                    </div>
                  ))}
                </div>
              </div>
            );
          })()}

          {tab === "wayfinder" && (() => {
            const activeDayKey = wfDay === "TODAY" ? (wfData.today_day || "MON") : wfDay;
            const classes = (wfData.timetable && wfData.timetable[activeDayKey]) || [];
            const now = new Date();
            const nowMins = now.getHours() * 60 + now.getMinutes();
            const toMins = (s) => { const [h, m] = s.split(":").map(Number); return h * 60 + m; };

            let targetCls = classes.find(c => !wfData.checkins.includes(c.id) && toMins(c.end) >= nowMins)
              || classes.find(c => toMins(c.end) >= nowMins)
              || classes[0]
              || { room: "AB1-301", block: "AB1", floor: 3, wing: "West Wing", stair: "West Main Staircase / Lift A", name: "Standby", time12: "--" };

            const NODES = {
              BUS_BAY: { x: 85, y: 265, label: "MAIN GATE / SHUTTLE BAY" },
              NORTH_SQ: { x: 250, y: 205, label: "NORTH SQUARE" },
              MG_AUDI: { x: 165, y: 155, label: "MG AUDITORIUM" },
              AB1: { x: 385, y: 170, label: "AB1 (ACADEMIC BLOCK 1)" },
              AB3: { x: 440, y: 75, label: "AB3 (PSYCHOLOGY / HUMANITIES)" },
              AB4: { x: 265, y: 80, label: "AB4" }
            };

            const destNode = NODES[targetCls.block] || NODES.AB1;
            const origNode = NODES[wfOrigin] || NODES.BUS_BAY;
            const midNode = NODES.NORTH_SQ;
            const pathPoints = wfOrigin === targetCls.block
              ? `${origNode.x},${origNode.y} ${destNode.x},${destNode.y}`
              : `${origNode.x},${origNode.y} ${midNode.x},${midNode.y} ${destNode.x},${destNode.y}`;

            return (
              <div className="space-y-4">
                <TiltCard className="p-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-[10px] tracking-widest text-sky-400 uppercase">VIT CHENNAI // TACTICAL NAVIGATION & CHECK-IN</div>
                    <h2 className="font-hud text-base font-black text-amber-400">
                      NEXT TARGET: {targetCls.room} — {targetCls.name}
                    </h2>
                    <div className="text-xs text-slate-300 mt-0.5">
                      🪜 <span className="text-emerald-300 font-semibold">{targetCls.stair}</span> • {targetCls.wing} ({targetCls.time12})
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button onClick={locateGps} className="px-3 py-1.5 text-xs font-bold border border-emerald-400/50 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20">
                      📡 {gpsCoords ? "GPS LOCKED" : "SYNC PHONE GPS"}
                    </button>
                    {targetCls.id && (
                      <button
                        onClick={() => toggleCheckIn(targetCls.id)}
                        className={`px-3 py-1.5 text-xs font-bold border ${
                          wfData.checkins.includes(targetCls.id)
                            ? "border-emerald-400 bg-emerald-500/20 text-emerald-200"
                            : "border-amber-400 bg-amber-500/20 text-amber-300 animate-pulse"
                        }`}
                      >
                        {wfData.checkins.includes(targetCls.id) ? "✅ CHECKED IN" : "⚡ CHECK IN NOW"}
                      </button>
                    )}
                  </div>
                </TiltCard>

                <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                  <TiltCard className="lg:col-span-7 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-hud text-xs font-bold text-sky-300">
                        {wfBlockView ? `📐 ${wfBlockView} INTERIOR BLUEPRINT (STAIRCASES & FLOORS)` : "🗺️ 2D VIT CHENNAI CAMPUS RADAR (CLICK AB1 OR AB3 FOR INTERIOR)"}
                      </span>
                      {wfBlockView ? (
                        <button onClick={() => setWfBlockView(null)} className="px-2.5 py-1 text-[11px] font-bold border border-amber-400/60 text-amber-300 bg-amber-500/10">
                          ← BACK TO CAMPUS MAP
                        </button>
                      ) : (
                        <div className="flex flex-wrap gap-1 text-[10px]">
                          {["BUS_BAY", "NORTH_SQ", "AB1", "AB3"].map(loc => (
                            <button
                              key={loc}
                              onClick={() => setWfOrigin(loc)}
                              className={`px-2 py-0.5 border ${wfOrigin === loc ? "border-emerald-400 bg-emerald-500/20 text-emerald-300" : "border-slate-700 text-slate-400"}`}
                            >
                              YOU: {loc.replace("_", " ")}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>

                    {!wfBlockView ? (
                      <div className="relative bg-slate-950/90 border border-sky-500/30 rounded overflow-hidden">
                        <svg viewBox="0 0 540 310" className="w-full h-72 select-none">
                          <defs>
                            <pattern id="grid2d" width="30" height="30" patternUnits="userSpaceOnUse">
                              <path d="M 30 0 L 0 0 0 30" fill="none" stroke="rgba(56,189,248,0.08)" strokeWidth="1" />
                            </pattern>
                          </defs>
                          <rect width="540" height="310" fill="url(#grid2d)" />

                          <path d="M 40 280 L 250 205 L 385 170 L 460 170 M 250 205 L 265 80 L 440 75 L 385 170" fill="none" stroke="rgba(148,163,184,0.22)" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" />

                          <polyline
                            points={pathPoints}
                            fill="none"
                            stroke="#f59e0b"
                            strokeWidth="4"
                            strokeDasharray="8 6"
                          />

                          <g onClick={() => setWfOrigin("BUS_BAY")} className="cursor-pointer">
                            <rect x="30" y="245" width="110" height="38" rx="4" fill="rgba(15,23,42,0.9)" stroke="#38bdf8" strokeWidth="1.5" />
                            <text x="85" y="263" textAnchor="middle" fill="#7dd3fc" fontSize="9" fontWeight="bold">SHUTTLE BAY</text>
                            <text x="85" y="275" textAnchor="middle" fill="#94a3b8" fontSize="8">Vandalur Gate</text>
                          </g>

                          <g onClick={() => setWfOrigin("NORTH_SQ")} className="cursor-pointer">
                            <circle cx="250" cy="205" r="32" fill="rgba(16,185,129,0.12)" stroke="#34d399" strokeWidth="1.5" />
                            <text x="250" y="203" textAnchor="middle" fill="#6ee7b7" fontSize="9" fontWeight="bold">NORTH</text>
                            <text x="250" y="214" textAnchor="middle" fill="#6ee7b7" fontSize="9" fontWeight="bold">SQUARE</text>
                          </g>

                          <g onClick={() => setWfOrigin("MG_AUDI")} className="cursor-pointer">
                            <rect x="115" y="135" width="95" height="36" rx="4" fill="rgba(15,23,42,0.85)" stroke="#64748b" strokeWidth="1" />
                            <text x="162" y="156" textAnchor="middle" fill="#cbd5e1" fontSize="8.5" fontWeight="bold">MG AUDITORIUM</text>
                          </g>

                          <g>
                            <rect x="225" y="60" width="80" height="36" rx="4" fill="rgba(15,23,42,0.75)" stroke="#475569" strokeWidth="1" />
                            <text x="265" y="81" textAnchor="middle" fill="#64748b" fontSize="9" fontWeight="bold">AB4</text>
                          </g>

                          <g onClick={() => setWfBlockView("AB1")} className="cursor-pointer">
                            <rect
                              x="335" y="142" width="105" height="54" rx="6"
                              fill={targetCls.block === "AB1" ? "rgba(245,158,11,0.25)" : "rgba(14,165,233,0.15)"}
                              stroke={targetCls.block === "AB1" ? "#fbbf24" : "#38bdf8"}
                              strokeWidth={targetCls.block === "AB1" ? "3" : "1.5"}
                            />
                            <text x="387" y="166" textAnchor="middle" fill="#fbbf24" fontSize="11" fontWeight="bold">AB1 [TAP]</text>
                            <text x="387" y="180" textAnchor="middle" fill="#e2e8f0" fontSize="8">6 Floors • Labs & Theory</text>
                          </g>

                          <g onClick={() => setWfBlockView("AB3")} className="cursor-pointer">
                            <rect
                              x="395" y="48" width="95" height="50" rx="6"
                              fill={targetCls.block === "AB3" ? "rgba(245,158,11,0.25)" : "rgba(14,165,233,0.15)"}
                              stroke={targetCls.block === "AB3" ? "#fbbf24" : "#38bdf8"}
                              strokeWidth={targetCls.block === "AB3" ? "3" : "1.5"}
                            />
                            <text x="442" y="70" textAnchor="middle" fill="#fbbf24" fontSize="11" fontWeight="bold">AB3 [TAP]</text>
                            <text x="442" y="84" textAnchor="middle" fill="#e2e8f0" fontSize="8">Psychology (AB3-104)</text>
                          </g>

                          <g>
                            <circle cx={origNode.x} cy={origNode.y} r="7" fill="#10b981" stroke="#ffffff" strokeWidth="2" />
                            <text x={origNode.x} y={origNode.y - 11} textAnchor="middle" fill="#34d399" fontSize="9" fontWeight="bold">YOU</text>
                          </g>
                        </svg>
                      </div>
                    ) : (
                      <div className="bg-slate-950/90 border border-amber-500/40 rounded p-3">
                        {wfBlockView === "AB1" ? (
                          <svg viewBox="0 0 540 270" className="w-full h-64">
                            <rect x="20" y="20" width="500" height="230" rx="6" fill="rgba(15,23,42,0.9)" stroke="#38bdf8" strokeWidth="1.5" />
                            <rect x="35" y="40" width="75" height="190" rx="4" fill={targetCls.stair.includes("West") ? "rgba(245,158,11,0.25)" : "rgba(30,41,59,0.8)"} stroke={targetCls.stair.includes("West") ? "#fbbf24" : "#64748b"} strokeWidth="2" />
                            <text x="72" y="130" textAnchor="middle" fill="#fbbf24" fontSize="8.5" fontWeight="bold">WEST STAIRS</text>
                            <text x="72" y="143" textAnchor="middle" fill="#cbd5e1" fontSize="8">& LIFT A</text>

                            <rect x="430" y="40" width="75" height="190" rx="4" fill={targetCls.stair.includes("East") ? "rgba(245,158,11,0.25)" : "rgba(30,41,59,0.8)"} stroke={targetCls.stair.includes("East") ? "#fbbf24" : "#64748b"} strokeWidth="2" />
                            <text x="467" y="130" textAnchor="middle" fill="#fbbf24" fontSize="8.5" fontWeight="bold">EAST STAIRS</text>
                            <text x="467" y="143" textAnchor="middle" fill="#cbd5e1" fontSize="8">& LIFT B</text>

                            {[
                              { f: 6, label: "6TH FLOOR — AB1-613 (OOP Lab - East Wing)" },
                              { f: 5, label: "5TH FLOOR — AB1-501 (German), AB1-505 & 506A (Labs)" },
                              { f: 4, label: "4TH FLOOR — AB1-402 (Chem Theory), AB1-404B (German Lab)" },
                              { f: 3, label: "3RD FLOOR — AB1-301 (Comp), AB1-309 (Prob), AB1-310 (OOP)" },
                              { f: 1, label: "GROUND / 1ST — MAIN ENTRANCE & AB1-102L (Chem Lab)" }
                            ].map((row, idx) => {
                              const yPos = 35 + idx * 41;
                              const isTargetFloor = targetCls.block === "AB1" && Number(targetCls.floor) === row.f;
                              return (
                                <g key={row.f}>
                                  <rect x="122" y={yPos} width="296" height="33" rx="4" fill={isTargetFloor ? "rgba(245,158,11,0.28)" : "rgba(30,41,59,0.7)"} stroke={isTargetFloor ? "#fbbf24" : "#334155"} strokeWidth={isTargetFloor ? "2" : "1"} />
                                  <text x="270" y={yPos + 20} textAnchor="middle" fill={isTargetFloor ? "#fef08a" : "#cbd5e1"} fontSize="9" fontWeight="bold">
                                    {isTargetFloor ? `🎯 ${row.label}` : row.label}
                                  </text>
                                </g>
                              );
                            })}
                          </svg>
                        ) : (
                          <svg viewBox="0 0 540 210" className="w-full h-52">
                            <rect x="20" y="20" width="500" height="170" rx="6" fill="rgba(15,23,42,0.9)" stroke="#38bdf8" strokeWidth="1.5" />
                            <rect x="35" y="40" width="85" height="130" rx="4" fill="rgba(30,41,59,0.8)" stroke="#64748b" strokeWidth="1.5" />
                            <text x="77" y="108" textAnchor="middle" fill="#94a3b8" fontSize="9" fontWeight="bold">AB3 STAIRWELL</text>
                            <rect x="140" y="45" width="360" height="50" rx="4" fill="rgba(30,41,59,0.6)" stroke="#334155" />
                            <text x="320" y="74" textAnchor="middle" fill="#94a3b8" fontSize="9.5">UPPER FLOORS (AB3-201+)</text>
                            <rect x="140" y="110" width="360" height="60" rx="4" fill="rgba(245,158,11,0.25)" stroke="#fbbf24" strokeWidth="2" />
                            <text x="320" y="137" textAnchor="middle" fill="#fef08a" fontSize="10.5" fontWeight="bold">🎯 GROUND FLOOR — AB3-104 (PSYCHOLOGY)</text>
                            <text x="320" y="154" textAnchor="middle" fill="#6ee7b7" fontSize="8.5">Direct Ground Entry from North Square Courtyard (No Stairs Needed)</text>
                          </svg>
                        )}
                      </div>
                    )}
                  </TiltCard>

                  <TiltCard className="lg:col-span-5 p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="font-hud text-xs font-bold text-amber-400">📅 CLASS CHECK-IN DECK</span>
                      <div className="flex gap-1 text-[10px]">
                        {["TODAY", "MON", "TUE", "WED", "THU", "FRI"].map(d => (
                          <button
                            key={d}
                            onClick={() => setWfDay(d)}
                            className={`px-2 py-0.5 border font-bold ${wfDay === d ? "border-sky-400 bg-sky-500/20 text-sky-300" : "border-slate-700 text-slate-400"}`}
                          >
                            {d}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                      {classes.length === 0 ? (
                        <div className="text-xs text-slate-400 py-6 text-center">No classes scheduled for {activeDayKey}.</div>
                      ) : classes.map((c) => {
                        const checked = wfData.checkins.includes(c.id);
                        const isTarget = targetCls.id === c.id;
                        return (
                          <div
                            key={c.id}
                            onClick={() => setWfBlockView(c.block)}
                            className={`p-2.5 border rounded cursor-pointer transition flex items-center justify-between gap-2 ${
                              isTarget
                                ? "border-amber-400 bg-amber-500/15 shadow-[0_0_12px_rgba(245,158,11,0.25)]"
                                : checked
                                  ? "border-emerald-500/40 bg-emerald-950/20 opacity-80"
                                  : "border-slate-800 bg-slate-900/60 hover:border-sky-500/40"
                            }`}
                          >
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="text-[10px] font-bold text-sky-300">{c.time12}</span>
                                <span className="text-[10px] px-1.5 py-0.2 bg-amber-500/20 border border-amber-400/50 text-amber-300 font-bold">{c.room}</span>
                              </div>
                              <div className="text-xs font-bold text-white mt-0.5">{c.name} ({c.type})</div>
                              <div className="text-[10px] text-slate-400">{c.stair}</div>
                            </div>
                            <div className="flex flex-col gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
                              <button
                                onClick={() => toggleCheckIn(c.id)}
                                className={`px-2 py-1 text-[10px] font-bold border ${
                                  checked
                                    ? "border-emerald-400 bg-emerald-500/20 text-emerald-300"
                                    : "border-amber-400/70 text-amber-300 hover:bg-amber-500/20"
                                }`}
                              >
                                {checked ? "✅ DONE" : "CHECK IN"}
                              </button>
                              <button
                                onClick={() => editClassRoom(activeDayKey, c.id, c.room)}
                                className="px-2 py-0.5 text-[9px] border border-slate-700 text-slate-400 hover:text-white"
                              >
                                EDIT ROOM
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </TiltCard>
                </div>
              </div>
            );
          })()}

          {tab === "system" && (
            <div className="space-y-4">
              <TiltCard className="p-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-hud text-sm font-bold text-sky-300">END-OF-DAY TACTICAL REVIEW & AUTO-PROFILER</h3>
                  <p className="text-xs text-slate-400">Auto-sends at 22:30 IST to VORTEX OS, or trigger a live audit now.</p>
                </div>
                <button
                  onClick={async () => {
                    const r = await fetch("/api/eod_review", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ send_wa: true }) });
                    const d = await r.json();
                    if (d.review) alert(d.review);
                  }}
                  className="px-3 py-1.5 text-xs font-bold border border-sky-400 bg-sky-500/20 text-sky-200 hover:bg-sky-500/30"
                >
                  🌙 RUN & SEND EOD REVIEW
                </button>
              </TiltCard>
              <TiltCard className="p-5 space-y-4 text-xs">
                <div className="flex items-center justify-between">
                  <h3 className="font-hud text-sm font-bold text-amber-400">PENALTY PROTOCOL TUNING</h3>
                  {penaltySavedMsg && <span className="text-emerald-400 font-bold">{penaltySavedMsg}</span>}
                </div>
                <form onSubmit={savePenaltyConfig} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
                  <div>
                    <label className="block text-[10px] text-slate-400 mb-1">CHECK TIME (24H)</label>
                    <input
                      type="time"
                      value={pTime}
                      onChange={(e) => setPTime(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-rose-300 font-bold"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-slate-400 mb-1">XP PENALTY / QUEST</label>
                    <input
                      type="number"
                      min="0"
                      step="5"
                      value={pXp}
                      onChange={(e) => setPXp(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-amber-300 font-bold"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-slate-400 mb-1">STR STAT DROP</label>
                    <input
                      type="number"
                      min="0"
                      max="10"
                      value={pStr}
                      onChange={(e) => setPStr(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-sky-300 font-bold"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setPStreakReset(!pStreakReset)}
                      className={`flex-1 py-2 px-2 border text-[11px] font-bold ${
                        pStreakReset ? "border-rose-500/60 bg-rose-500/15 text-rose-300" : "border-slate-700 text-slate-400"
                      }`}
                    >
                      {pStreakReset ? "STREAK RESET: ON" : "STREAK RESET: OFF"}
                    </button>
                    <button className="bg-amber-500 hover:bg-amber-400 text-slate-950 font-hud font-bold px-4 py-2 text-xs">
                      APPLY
                    </button>
                  </div>
                </form>
              </TiltCard>

              <TiltCard className="p-5 space-y-4 text-xs">
                <div className="flex flex-wrap justify-between gap-4">
                  <div>WHATSAPP BRIDGE: <strong className={wa.connected ? "text-emerald-400" : "text-amber-400"}>{wa.connected ? "ONLINE" : "CONNECTING"}</strong></div>
                  <div>STANDBY CHAT: <strong className="text-sky-300">{wa.active_chat || "(You)"}</strong></div>
                  <div>COUNTDOWN: <strong className="text-rose-400">{countdown}</strong></div>
                </div>
                <div className="bg-slate-950/90 border border-slate-800 p-3 max-h-48 overflow-y-auto space-y-1 text-[11px] text-slate-400">
                  {(state.wa_logs || []).length === 0 && <div>Last input: {wa.last_msg || "Standby..."}</div>}
                  {(state.wa_logs || []).map((l, idx) => <div key={idx}>{l}</div>)}
                </div>
                <button onClick={resetAll} className="px-4 py-2 bg-rose-600/25 border border-rose-500 text-rose-300 font-bold hover:bg-rose-600/40">
                  PURGE & RESET ALL PROGRESS
                </button>
              </TiltCard>
            </div>
          )}
        </div>
      );
    }

    ReactDOM.createRoot(document.getElementById("root")).render(<App />);
  </script>
</body>
</html>"""

def render_ui():
    return HTML_PAGE
