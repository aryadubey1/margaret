"use strict";
const $ = id => document.getElementById(id), body = document.body;
const FEELING = { upset: "She has turned away from you.", wary: "She's watching you, not sure yet.", softening: "She's looking at you now.", trusting: "She seems at ease with you." };
let sid = null, busy = false, recorder = null, stream = null, chunks = [], playing = null, visit = 0;
const player = new Audio();

async function api(path, data, form) {
  const r = await fetch("/api/" + path, { method: "POST", headers: form ? {} : { "Content-Type": "application/json" }, body: form || JSON.stringify(data || {}) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Something went wrong. Please try again.");
  return j;
}
const view = v => { body.dataset.view = v; };
const status = t => { $("status").textContent = t || ""; };
function mood(m) { if (m) { body.dataset.mood = m; document.querySelector(".feeling").textContent = FEELING[m]; } }
function add(cls, text) { const p = document.createElement("p"); p.className = cls; p.textContent = text; $("log").append(p); $("log").scrollTop = $("log").scrollHeight; }
function setMic() {
  const on = !!recorder;
  $("mic").disabled = busy && !on;
  $("mic").setAttribute("aria-pressed", on);
  $("miclabel").textContent = on ? "Listening. Press when you've finished" : busy ? "One moment" : "Press to speak";
}
function hush() { playing = null; player.pause(); delete body.dataset.speaking; }

// Fetch every sentence at once, play them in order. The first is usually ready while the rest are still being made.
async function speak(parts) {
  hush();
  const me = playing = {}, url = t => `/api/${sid}/say?text=${encodeURIComponent(t)}`;
  const clips = parts.map(t => fetch(url(t)).then(r => r.ok ? r.blob() : null).catch(() => null));
  for (const c of clips) {
    const blob = await c;
    if (playing !== me) return;
    if (!blob) { status("Her voice isn't ready, so please read her words for now."); break; }
    const src = URL.createObjectURL(blob);
    player.src = src;
    await new Promise(done => {
      player.onended = player.onerror = player.onpause = done;
      player.onplaying = () => { body.dataset.speaking = ""; window.dispatchEvent(new CustomEvent("clip", { detail: blob })); };
      player.play().catch(done);
    });
    URL.revokeObjectURL(src);
    delete body.dataset.speaking;
  }
  if (playing === me) playing = null;
}

async function say(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true; setMic(); hush(); status(""); add("you", text);
  const v = visit;
  try {
    const r = await api(sid + "/turn", { text });
    if (v !== visit) return;
    mood(r.mood);
    if (r.character === "trainer") { add("out", "The role-play was paused."); $("pausetext").textContent = r.reply; $("carryon").hidden = !r.can_resume; $("pause").showModal(); }
    else add("her", r.reply);
    speak(r.speech);
  } catch (e) { status(e.message); }
  busy = false; setMic();
}

async function listen() {
  if (recorder) { recorder.stop(); return; }
  if (busy) return;
  hush();
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch { status("I can't use the microphone. Allow it in your browser, or type instead."); return; }
  chunks = []; recorder = new MediaRecorder(stream); status("");
  const limit = setTimeout(() => recorder && recorder.stop(), 40000);
  recorder.ondataavailable = e => chunks.push(e.data);
  recorder.onstop = async () => {
    clearTimeout(limit);
    const blob = new Blob(chunks, { type: recorder.mimeType });
    stream.getTracks().forEach(t => t.stop()); recorder = null; busy = true; setMic();
    const v = visit, form = new FormData(); form.append("audio", blob, "voice");
    let text = "";
    try { text = (await api(sid + "/hear", null, form)).text; if (!text) status("I didn't catch that. Please try again, a little closer to the microphone."); }
    catch (e) { status(e.message); }
    busy = false; setMic();
    if (text && v === visit) say(text);
  };
  recorder.start(); setMic();
}

async function begin() {
  try {
    const r = await api("start"); visit++; sid = r.session; busy = false; $("log").textContent = ""; status("");
    view("talk"); mood(r.mood); add("her", r.reply); setMic(); $("mic").focus(); speak(r.speech);
  } catch (e) { alertInline(e.message); }
}
function alertInline(t) { let p = document.querySelector(".intro .err"); if (!p) { p = document.createElement("p"); p.className = "err"; $("begin").after(p); } p.textContent = t; }

const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; };
function quote(before, q, after) { const p = el("p"); p.append(before, el("q", "", q), after); return p; }
async function finish() {
  hush(); if (recorder) { recorder.onstop = null; recorder.stop(); stream.getTracks().forEach(t => t.stop()); recorder = null; }
  busy = true; setMic(); status("Putting your feedback together.");
  try {
    const r = await api(sid + "/finish"), box = $("report"); visit++; box.textContent = "";
    box.append(el("h2", "", "How the visit went"), el("p", "sum", r.summary));
    for (const [name, a] of Object.entries(r.areas)) {
      const d = el("div", "area"), h = el("h3", "", name[0].toUpperCase() + name.slice(1)); h.append(el("span", "level " + a.level.split(" ")[0], a.level)); d.append(h);
      if (a.good) d.append(quote("When you said ", a.good.quote, `, ${a.good.why}.`));
      if (a.watch) d.append(quote("She felt it when you said ", a.watch.quote, "."));
      if (a.tip) d.append(el("p", "", a.tip));
      box.append(d);
    }
    if (r.notes) { const d = el("div", "area"); d.append(el("h3", "", "From the trainer's notes"), el("p", "", r.notes.went_well), el("p", "", r.notes.work_on), quote("Next time, try: ", r.notes.try_saying, "")); box.append(d); }
    if (r.timeline.length) {
      const d = el("div", "area"), ul = el("ul", "time"); d.append(el("h3", "", "Turn by turn"));
      for (const t of r.timeline) { const li = el("li", t.moved, t.said); li.append(el("span", "", { away: "she pulled away", closer: "she warmed to you", same: "no change" }[t.moved])); ul.append(li); }
      d.append(ul); box.append(d);
    }
    view("report"); mood("softening"); document.querySelector(".feeling").textContent = ""; const p = document.querySelector(".report"); p.scrollTop = 0; p.focus({ preventScroll: true });
  } catch (e) { status(e.message); }
  busy = false; setMic();
}

$("begin").onclick = $("again").onclick = begin;
$("mic").onclick = listen;
$("typed").onsubmit = e => { e.preventDefault(); const t = $("text").value; if (!busy && t.trim()) { $("text").value = ""; say(t); } };
$("break").onclick = () => { if (!busy) say("I need a break"); };
$("end").onclick = finish;
$("pause").addEventListener("cancel", e => e.preventDefault());
$("stopnow").onclick = () => { $("pause").close(); finish(); };
$("carryon").onclick = async () => { $("pause").close(); try { const r = await api(sid + "/resume"); add("her", r.reply); speak(r.speech); } catch (e) { status(e.message); } };
