"use strict";
const $ = (id) => document.getElementById(id);
const body = document.body;
const thread = $("thread"), input = $("input"), send = $("send"), dock = $("dock");
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

const SCHEMES = [
  { slug: "large-cap", cat: "Large Cap", name: "HDFC Large Cap Fund" },
  { slug: "flexi-cap", cat: "Flexi Cap", name: "HDFC Flexi Cap Fund" },
  { slug: "elss", cat: "ELSS Tax Saver", name: "HDFC ELSS Tax Saver Fund" },
  { slug: "mid-cap", cat: "Mid Cap", name: "HDFC Mid Cap Fund" },
];
const NAME = Object.fromEntries(SCHEMES.map((s) => [s.slug, s.name]));
const QUICK = [["Exit load", "exit load"], ["Min SIP", "minimum SIP"], ["Expense ratio", "expense ratio"], ["Riskometer", "riskometer"]];
const FOLLOW = [["Exit load", "exit load"], ["Minimum SIP", "minimum SIP"], ["Expense ratio", "expense ratio"], ["Riskometer", "riskometer"], ["Benchmark", "benchmark"]];
const FACT_LABEL = {
  expense_ratio: "Expense ratio, Direct plan", exit_load: "Exit load", min_sip: "Minimum SIP", lock_in: "Lock-in period",
  riskometer: "Riskometer", benchmark: "Benchmark", entry_load: "Entry load", fund_manager: "Fund manager",
};
const SUGGEST = ["What is the exit load of HDFC Mid Cap Fund?", "What is the expense ratio of HDFC Large Cap Fund?", "What does the riskometer mean?"];
const PLACEHOLDERS = [
  "What is the exit load of HDFC Mid Cap Fund?", "Lock-in period of ELSS Tax Saver?", "Compare the expense ratio of Large Cap and Mid Cap",
  "What does the SEBI riskometer mean?", "How do I download my capital-gains statement?",
];
const THINKING = ["Checking the official documents…", "Matching your question to the right scheme…", "Finding the source…"];
const KICKER = {
  comparison: "Comparison", clarify: "One quick question", refusal: "Facts only", performance: "Facts only",
  pii_rejected: "Privacy", no_result: "Not found", smalltalk: "Fund FAQ assistant", off_topic: "Outside my scope",
};
const TITLE = {
  refusal: "I can't advise on that", performance: "I don't discuss returns", pii_rejected: "Please keep personal details private",
  no_result: "I couldn't find that in my documents", clarify: "Which scheme do you mean?",
};
const SOFT = new Set(["refusal", "performance", "clarify", "smalltalk", "off_topic"]);
const CHIPS = { refusal: "Things I can answer", performance: "Things I can answer", no_result: "Try one of these", smalltalk: "Try asking", off_topic: "Try asking" };

let lastScheme = null, lastQuestion = "", busy = false;

/* ---------- helpers ---------- */
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const svg = (path, size = 18, extra = "") =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" ${extra}>${path}</svg>`;
const ICON = {
  doc: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
  arrow: '<path d="M7 17L17 7M8 7h9v9"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  up: '<path d="M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 2 2v4h6a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.8 20H7"/>',
  down: '<path d="M17 13V4h3v9zM17 13l-4 8a2 2 0 0 1-2-2v-4H5a2 2 0 0 1-2-2.3l1.2-7A2 2 0 0 1 6.2 4H17"/>',
  retry: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/>',
};
const withIcon = (btn, icon, label, size = 16) => { btn.innerHTML = svg(ICON[icon], size) + (label ? `<span>${label}</span>` : ""); return btn; };
const nearBottom = () => innerHeight + scrollY >= document.documentElement.scrollHeight - 220;
const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return ""; } };

function mkBtn(cls, label, onClick, aria) {
  const b = el("button", cls, label); b.type = "button"; if (aria) b.setAttribute("aria-label", aria); b.addEventListener("click", onClick); return b;
}

/* ---------- theme ---------- */
function setTheme(t, persist) {
  document.documentElement.dataset.theme = t;
  $("theme").setAttribute("aria-label", t === "dark" ? "Switch to light theme" : "Switch to dark theme");
  document.querySelector('meta[name="theme-color"]').content = t === "dark" ? "#0B1220" : "#F6F8FA";
  if (persist) { try { localStorage.setItem("theme-v2", t); } catch {} }
}
setTheme(document.documentElement.dataset.theme, false);
$("theme").addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true));

/* ---------- hero: examples, scheme cards, rotating placeholder ---------- */
function renderExamples(list) {
  const ol = $("examples"); ol.replaceChildren();
  list.forEach((q) => { const li = el("li"); li.append(mkBtn("", q, () => ask(q))); ol.append(li); });
}
renderExamples(["What is the exit load of HDFC Mid Cap Fund?", "What is the lock-in period of HDFC ELSS Tax Saver Fund?", "Compare the expense ratio of Large Cap and Mid Cap"]);
fetch("/api/examples").then((r) => r.json()).then(renderExamples).catch(() => {});

SCHEMES.forEach((s) => {
  const c = el("article", "sc");
  const head = el("div"); head.append(el("h3", "", s.cat), el("small", "", s.name + " · Direct"));
  const qs = el("div", "qs");
  const quick = s.slug === "elss" ? [...QUICK.slice(0, 3), ["Lock-in", "lock-in period"]] : QUICK;
  quick.forEach(([label, key]) => qs.append(mkBtn("q", label, () => ask(`${key} of ${s.name}`, `${label} · ${s.cat}`), `${label} of ${s.name}`)));
  c.append(head, qs); $("schemeGrid").append(c);
});

let ph = 0;
const hint = $("usehint"), FOLLOWUP_PH = "Ask a follow-up question…";
const hasSuggestion = () => body.dataset.state === "hero" && !input.value;
const syncHint = () => { hint.hidden = !hasSuggestion(); };
input.placeholder = PLACEHOLDERS[0];
setInterval(() => {
  if (!hasSuggestion()) return;
  ph = (ph + 1) % PLACEHOLDERS.length; input.placeholder = PLACEHOLDERS[ph];
  input.classList.remove("swap"); void input.offsetWidth; input.classList.add("swap");
}, 4200);

/* Tab (or tapping "Use") fills the suggestion that is showing; a second Tab moves on as usual. */
function useSuggestion() {
  if (!hasSuggestion()) return;
  input.value = PLACEHOLDERS[ph];
  input.focus(); input.setSelectionRange(input.value.length, input.value.length); syncHint();
}
input.addEventListener("keydown", (e) => {
  if (e.key === "Tab" && !e.shiftKey && !e.altKey && !e.ctrlKey && !e.metaKey && hasSuggestion()) { e.preventDefault(); useSuggestion(); }
});
input.addEventListener("input", syncHint);
hint.addEventListener("click", useSuggestion);
if (matchMedia("(pointer: fine)").matches) input.focus({ preventScroll: true });

if (!reduced && !matchMedia("(pointer: coarse)").matches) {  // soft parallax on the background glow
  const orbs = document.querySelectorAll(".orb"); let raf = 0;
  addEventListener("pointermove", (e) => {
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      const x = e.clientX / innerWidth - 0.5, y = e.clientY / innerHeight - 0.5;
      orbs[0].style.translate = `${x * 40}px ${y * 30}px`; orbs[1].style.translate = `${x * -50}px ${y * -36}px`;
    });
  }, { passive: true });
}

/* ---------- state ---------- */
function enterChat() {
  if (body.dataset.state === "chat") return;
  const first = dock.getBoundingClientRect();
  body.dataset.state = "chat"; $("newchat").hidden = false; scrollTo(0, 0);
  input.placeholder = FOLLOWUP_PH; syncHint();
  const last = dock.getBoundingClientRect();
  if (!reduced && dock.animate) {  // glide the input from the hero down to the bottom bar
    dock.animate([{ transform: `translateY(${first.top - last.top}px)` }, { transform: "none" }], { duration: 700, easing: "cubic-bezier(.2,.8,.2,1)" });
  }
}
function reset() {
  thread.replaceChildren(); lastScheme = null; lastQuestion = "";
  body.dataset.state = "hero"; $("newchat").hidden = true; input.value = ""; input.placeholder = PLACEHOLDERS[ph]; syncHint();
  scrollTo(0, 0); input.focus({ preventScroll: true });
}
$("newchat").addEventListener("click", reset);
addEventListener("keydown", (e) => {
  if (e.key === "/" && document.activeElement !== input && !e.metaKey && !e.ctrlKey && !$("sourcesDlg").open) { e.preventDefault(); input.focus(); }
});

/* ---------- rendering an answer ---------- */
const HL = /(?:₹|Rs\.?)\s?[\d,]+(?:\.\d+)?|\b\d+(?:\.\d+)?\s?%|\b\d+(?:\.\d+)?\s?(?:years?|months?|days?|working days)\b|\bNil\b|\bVery High\b|\bModerately High\b|\bLow to Moderate\b/g;
function highlight(node) {  // marks amounts, percentages, periods and risk levels, without using innerHTML
  const txt = node.textContent; const frag = document.createDocumentFragment(); let i = 0, m;
  HL.lastIndex = 0;
  while ((m = HL.exec(txt))) {
    if (m.index > i) frag.append(txt.slice(i, m.index));
    frag.append(el("mark", "", m[0])); i = m.index + m[0].length;
  }
  if (i === 0) return;
  frag.append(txt.slice(i)); node.replaceChildren(frag);
}

function sourceLink(c, updated, learn) {
  const a = el("a", "source"); a.href = c.url; a.target = "_blank"; a.rel = "noopener noreferrer";
  const ic = el("span", "ic"); ic.innerHTML = svg(ICON.doc, 20);
  const tx = el("span", "tx"), t = el("span", "t", (learn ? "Learn more: " : "") + c.label);
  const d = el("span", "d", [host(c.url), updated ? "Last updated from sources: " + updated : ""].filter(Boolean).join(" · "));
  tx.append(t, d);
  const go = el("span", "go"); go.innerHTML = svg(ICON.arrow, 20);
  a.append(ic, tx, go); return a;
}

function unit(fact, v) {
  if (fact === "expense_ratio" && /^[\d.]+$/.test(v)) return v + "%";
  if (fact === "min_sip" && /^[\d,]+$/.test(v)) return "₹" + v;
  return v;
}

function renderMeta(card, answerEl, m) {
  if (m.scheme) lastScheme = m.scheme;
  card.className = "card" + (SOFT.has(m.type) ? " soft" : "") + (m.type === "pii_rejected" ? " warn" : "");
  const k = el("div", "kicker"); k.append(el("span", "dot"));
  const kt = m.type === "answer" ? (m.scheme ? NAME[m.scheme] : "Mutual fund basics") + (m.source === "facts" ? " · Fact" : " · From the documents") : KICKER[m.type] || "";
  k.append(kt); card.replaceChildren(k);
  const title = m.title || TITLE[m.type];
  if (title) card.append(el("h3", "title", title));
  if (m.type === "comparison") {
    if (FACT_LABEL[m.fact]) card.append(el("h3", "title", FACT_LABEL[m.fact]));
    const list = el("div", "cmp");
    (m.rows || []).forEach((r) => {
      const v = unit(m.fact, r.short), row = el("div", "row");
      const val = el("span", "v" + (v.length > 14 ? " long" : ""), v);
      const s = el("a", "s", "Source ↗"); s.href = r.url; s.target = "_blank"; s.rel = "noopener noreferrer";
      row.append(el("span", "n", r.scheme), val, s); list.append(row);
    });
    card.append(list);
    if (m.last_updated) card.append(el("p", "upd", "Last updated from sources: " + m.last_updated));
    answerEl.hidden = true; card.append(answerEl);
    return;
  }
  if (m.type === "clarify") {
    answerEl.className = "body"; answerEl.hidden = true; card.append(answerEl);
    card.append(el("p", "body", "Pick one and I'll answer straight away."));
    const ch = el("div", "choices");
    (m.choices || []).forEach((c) => {
      const b = el("button", "choice"); b.type = "button"; b.append(c.label.replace(/^HDFC /, ""), el("small", "", c.label));
      b.addEventListener("click", () => ask(`${lastQuestion} (${c.label})`, c.label));
      ch.append(b);
    });
    card.append(ch);
  } else {
    answerEl.className = m.type === "answer" ? "answer streaming" : "body streaming"; card.append(answerEl);
  }
  if (m.citation && m.type !== "clarify") {
    card.append(sourceLink(m.citation, m.last_updated, ["refusal", "performance", "no_result"].includes(m.type)));
  } else if (m.citation && m.type === "clarify") {
    card.append(sourceLink(m.citation, null, true));
  }
  if (m.snippet) {
    const d = el("details", "snip"); d.append(el("summary", "", "See the exact passage"), el("blockquote", "", m.snippet)); card.append(d);
  }
}

function suggestions(card, label, list) {
  const n = el("div", "next"); n.append(el("h4", "label", label));
  const qs = el("div", "qs");
  (list && list.length ? list : SUGGEST).forEach((q) => qs.append(mkBtn("q", q, () => ask(q))));
  n.append(qs); card.append(n);
}

function finish(card, answerEl, m) {
  answerEl.classList.remove("streaming");
  if (!m) return;
  if (m.type === "answer") highlight(answerEl);
  const acts = el("div", "acts");
  if (["answer", "comparison", "no_result"].includes(m.type)) {
    const copy = withIcon(mkBtn("act", "", () => {
      const text = m.type === "comparison"
        ? (m.rows || []).map((r) => `${r.scheme}: ${unit(m.fact, r.short)} (${r.url})`).join("\n")
        : `${answerEl.textContent}${m.citation ? "\nSource: " + m.citation.url : ""}${m.last_updated ? "\nLast updated from sources: " + m.last_updated : ""}`;
      navigator.clipboard?.writeText(text).then(() => { withIcon(copy, "check", "Copied"); setTimeout(() => withIcon(copy, "copy", "Copy"), 1800); });
    }), "copy", "Copy");
    acts.append(copy);
    const fb = el("div", "fb"); fb.append("Helpful?");
    [["up", true, "Helpful"], ["down", false, "Not helpful"]].forEach(([ic, v, label]) => {
      const b = withIcon(mkBtn("act sq", "", () => {
        fetch("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ helpful: v, type: m.type }) }).catch(() => {});
        fb.replaceChildren("Thanks for the feedback.");
      }, label), ic, "", 16);
      fb.append(b);
    });
    acts.append(fb);
    card.append(acts);
  }
  if (m.type === "answer" && m.source === "facts" && m.scheme) {
    const n = el("div", "next"); n.append(el("h4", "label", "Ask next"));
    const qs = el("div", "qs");
    FOLLOW.filter(([l, k]) => !lastQuestion.toLowerCase().includes(k)).slice(0, 4)
      .forEach(([l, k]) => qs.append(mkBtn("q", l, () => ask(`${k} of ${NAME[m.scheme]}`, `${l}?`))));
    n.append(qs); card.append(n);
  }
  if (CHIPS[m.type] && !(m.suggestions && !m.suggestions.length && m.type === "smalltalk")) suggestions(card, CHIPS[m.type], m.suggestions);
}

/* ---------- ask ---------- */
async function ask(q, shown) {
  q = q.trim(); if (!q || busy) return;
  busy = true; send.disabled = true;
  enterChat();
  const u = el("div", "u", shown || q); thread.append(u);
  input.value = ""; lastQuestion = q.toLowerCase();

  const card = el("article", "card");
  const think = el("div", "think");
  const st = el("div", "st", THINKING[0]);
  think.append(st, el("div", "bar"), el("div", "bar"), el("div", "bar"));
  card.append(think); thread.append(card);
  let ti = 0; const tick = setInterval(() => { ti = (ti + 1) % THINKING.length; st.textContent = THINKING[ti]; }, 1500);
  thread.setAttribute("aria-busy", "true");
  requestAnimationFrame(() => card.scrollIntoView({ block: "end", behavior: reduced ? "auto" : "smooth" }));

  const answerEl = el("div", "answer");
  let meta = null;
  const ctl = new AbortController(); const to = setTimeout(() => ctl.abort(), 45000);
  try {
    const res = await fetch("/api/chat/stream", {
      method: "POST", signal: ctl.signal, headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: q, last_scheme: lastScheme }),
    });
    if (!res.ok || !res.body) throw new Error(res.status);
    const reader = res.body.getReader(), dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const line = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
        if (!line.startsWith("data:")) continue;
        const ev = JSON.parse(line.slice(5));
        if (ev.event === "meta") { clearInterval(tick); meta = ev; renderMeta(card, answerEl, ev); }
        else if (ev.event === "delta") { answerEl.textContent += ev.text; if (nearBottom()) scrollTo({ top: document.documentElement.scrollHeight }); }
        else if (ev.event === "done") { finish(card, answerEl, meta); }
      }
    }
    if (!meta) throw new Error("empty");
  } catch (e) {
    clearInterval(tick);
    card.className = "card warn";
    const k = el("div", "kicker"); k.append(el("span", "dot"), "Connection problem");
    card.replaceChildren(k, el("h3", "title", "That didn't go through"), el("p", "body", "Something went wrong on my side. Your question wasn't saved. Please try again."));
    const acts = el("div", "acts"); acts.append(withIcon(mkBtn("act", "", () => ask(q, shown)), "retry", "Try again")); card.append(acts);
  } finally {
    clearTimeout(to); clearInterval(tick); busy = false; send.disabled = false; thread.removeAttribute("aria-busy");
    if (matchMedia("(pointer: fine)").matches) input.focus({ preventScroll: true });
    if (nearBottom()) card.scrollIntoView({ block: "end", behavior: reduced ? "auto" : "smooth" });
  }
}
$("form").addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });

/* ---------- sources sheet ---------- */
const dlg = $("sourcesDlg"); let loaded = false;
async function openSources() {
  dlg.showModal();
  if (loaded) return;
  try {
    const list = await (await fetch("/sources.json")).json();
    const ul = $("srcList"); ul.replaceChildren();
    list.forEach((s) => {
      const li = el("li"), a = el("a"); a.href = s.url; a.target = "_blank"; a.rel = "noopener noreferrer";
      const l = el("span"); l.append(el("span", "st", s.title));
      a.append(l, el("span", "sd", `${s.type} · ${s.as_of}`)); li.append(a); ul.append(li);
    });
    loaded = true;
  } catch { $("srcList").replaceChildren(el("li", "", "Couldn't load the list. Please try again.")); }
}
$("sourcesBtn").addEventListener("click", openSources);
$("sourcesBtn2").addEventListener("click", openSources);
$("srcClose").addEventListener("click", () => dlg.close());
dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
