const $ = (id) => document.getElementById(id);
const messages = $("messages"), welcome = $("welcome"), input = $("input"), send = $("send");

function scroll() { $("chat").scrollTop = $("chat").scrollHeight; }

function addUser(text) {
  const d = document.createElement("div");
  d.className = "msg user";
  const b = document.createElement("div");
  b.className = "bubble"; b.textContent = text;
  d.append(b); messages.append(d); scroll();
}

function addBot(r) {
  const d = document.createElement("div");
  d.className = `msg bot ${r.type}`;
  const b = document.createElement("div");
  b.className = "bubble";
  const p = document.createElement("div"); p.textContent = r.answer; b.append(p);
  if (r.citation) {
    const c = document.createElement("div"); c.className = "cite";
    c.append("Source: ");
    const a = document.createElement("a");
    a.href = r.citation.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    a.textContent = r.citation.label; c.append(a); b.append(c);
  }
  if (r.last_updated) {
    const u = document.createElement("div"); u.className = "updated";
    u.textContent = `Last updated from sources: ${r.last_updated}`; b.append(u);
  }
  d.append(b); messages.append(d); scroll();
}

async function ask(q) {
  q = q.trim(); if (!q) return;
  welcome.style.display = "none";
  addUser(q); input.value = ""; send.disabled = true;
  const t = document.createElement("div"); t.className = "msg bot";
  t.innerHTML = '<div class="bubble typing">Looking that up…</div>'; messages.append(t); scroll();
  try {
    const ctl = new AbortController(); const to = setTimeout(() => ctl.abort(), 45000);
    const res = await fetch("/api/chat", { signal: ctl.signal, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: q }) });
    clearTimeout(to);
    if (!res.ok) throw new Error(res.status);
    t.remove(); addBot(await res.json());
  } catch {
    t.remove();
    addBot({ type: "no_result", answer: "Something went wrong. Please try again.", citation: null, last_updated: null });
  } finally { send.disabled = false; input.focus(); }
}

$("form").addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
$("newchat").addEventListener("click", () => { messages.innerHTML = ""; welcome.style.display = ""; input.focus(); });

fetch("/api/examples").then((r) => r.json()).then((list) => {
  list.forEach((q) => {
    const b = document.createElement("button");
    b.className = "example"; b.type = "button"; b.textContent = q;
    b.addEventListener("click", () => ask(q));
    $("examples").append(b);
  });
});
