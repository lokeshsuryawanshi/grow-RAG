const $ = (id) => document.getElementById(id);
const messages = $("messages"), welcome = $("welcome"), input = $("input"), send = $("send"), chat = $("chat");

const SCHEME_NAMES = { "large-cap": "HDFC Large Cap Fund", "flexi-cap": "HDFC Flexi Cap Fund", "elss": "HDFC ELSS Tax Saver Fund", "mid-cap": "HDFC Mid Cap Fund" };
const FOLLOWUPS = [["Exit load", "exit load"], ["Minimum SIP", "minimum SIP"], ["Expense ratio", "expense ratio"], ["Riskometer", "riskometer"], ["Benchmark", "benchmark"]];
let lastScheme = null, lastQuestion = "", busy = false;

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
const scrollDown = () => { chat.scrollTop = chat.scrollHeight; };

function addUser(text) {
  const d = el("div", "msg user"); d.append(el("div", "bubble", text)); messages.append(d); scrollDown();
}

function link(href, label) {
  const a = el("a", "", label); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; return a;
}

function chips(items, onClick, cls = "") {
  const w = el("div", "chips " + cls);
  items.forEach(([label, value]) => {
    const b = el("button", "chip", label); b.type = "button"; b.addEventListener("click", () => onClick(value)); w.append(b);
  });
  return w;
}

async function ask(q, shown) {
  q = q.trim(); if (!q || busy) return;
  busy = true; send.disabled = true;
  welcome.style.display = "none";
  addUser(shown || q); input.value = ""; lastQuestion = q;

  const wrap = el("div", "msg bot"), bubble = el("div", "bubble");
  const sk = el("div", "skeleton"); sk.append(el("i"), el("i"), el("i"));
  bubble.append(sk); wrap.append(bubble); messages.append(wrap); scrollDown();

  const text = el("div", "text");
  let meta = null, gotText = false;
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
        if (ev.event === "meta") { meta = ev; renderMeta(wrap, bubble, text, ev); }
        else if (ev.event === "delta") { gotText = true; text.textContent += ev.text; scrollDown(); }
        else if (ev.event === "done") { finish(bubble, meta); }
      }
    }
    if (!meta) throw new Error("empty");
  } catch (e) {
    bubble.replaceChildren(el("div", "text", "Sorry, something went wrong. Please try again."));
    wrap.className = "msg bot no_result";
  } finally {
    clearTimeout(to); busy = false; send.disabled = false; input.focus(); scrollDown();
  }
}

function renderMeta(wrap, bubble, text, m) {
  wrap.className = "msg bot " + m.type;
  bubble.replaceChildren(text);
  if (m.scheme) lastScheme = m.scheme;
  if (m.type === "comparison" && m.rows) {
    const t = el("table", "cmp"), head = el("tr");
    ["Scheme", "Value", "Source"].forEach((h) => head.append(el("th", "", h)));
    t.append(head);
    m.rows.forEach((r) => {
      const tr = el("tr");
      tr.append(el("td", "", r.scheme), el("td", "", r.short));
      const td = el("td"); td.append(link(r.url, "HDFC page ↗")); tr.append(td); t.append(tr);
    });
    bubble.append(t);
  }
  if (m.citation && m.type !== "comparison") {
    const c = el("div", "cite"); c.append("Source: ", link(m.citation.url, m.citation.label + " ↗")); bubble.append(c);
  }
  if (m.last_updated) bubble.append(el("div", "updated", "Last updated from sources: " + m.last_updated));
  if (m.snippet) {
    const d = el("details", "snip"); d.append(el("summary", "", "See the exact passage"), el("blockquote", "", m.snippet)); bubble.append(d);
  }
  if (m.type === "clarify" && m.choices) {
    bubble.append(chips(m.choices.map((c) => [c.label, c.label]), (name) => ask(`${lastQuestion} (${name})`, name)));
  }
}

function finish(bubble, m) {
  if (!m) return;
  if (m.type === "answer" && m.source === "facts" && m.scheme) {
    const name = SCHEME_NAMES[m.scheme];
    bubble.append(chips(FOLLOWUPS.slice(0, 5).map(([l, k]) => [l + "?", `${k} of ${name}`]), (q) => ask(q), "follow"));
  }
  if (["answer", "comparison", "no_result"].includes(m.type)) {
    const fb = el("div", "fb"); fb.append("Was this helpful?");
    [["👍", true], ["👎", false]].forEach(([icon, v]) => {
      const b = el("button", "", icon); b.type = "button"; b.setAttribute("aria-label", v ? "Helpful" : "Not helpful");
      b.addEventListener("click", () => {
        fetch("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ helpful: v, type: m.type }) });
        fb.replaceChildren("Thanks for the feedback.");
      });
      fb.append(b);
    });
    bubble.append(fb);
  }
}

$("form").addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
$("newchat").addEventListener("click", () => { messages.replaceChildren(); welcome.style.display = ""; lastScheme = null; input.focus(); });

fetch("/api/examples").then((r) => r.json()).then((list) => {
  list.forEach((q) => {
    const b = el("button", "example", q); b.type = "button"; b.addEventListener("click", () => ask(q)); $("examples").append(b);
  });
});
