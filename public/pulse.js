/* Weekly Pulse page. All text from the data (reviews included) is inserted with textContent, never as HTML. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") el.className = v; else if (k === "text") el.textContent = v; else el.setAttribute(k, v);
    }
    for (const kid of kids) if (kid != null) el.append(kid);
    return el;
  }
  const stars = (n) => "★".repeat(n) + "☆".repeat(5 - n);
  const fmt = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

  // theme toggle (same behaviour as the main page)
  const themeBtn = $("theme");
  const setLabel = () => themeBtn.setAttribute("aria-label", document.documentElement.dataset.theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
  setLabel();
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("theme-v2", next); } catch (e) {}
    setLabel();
  });

  function showError(msg) { const e = $("error"); e.textContent = msg; e.hidden = false; }

  function sparkline(weekly, id) {
    const vals = weekly.map((w) => w[String(id)] || 0), max = Math.max(...vals, 1);
    const W = 120, H = 34, step = W / Math.max(vals.length - 1, 1);
    const pts = vals.map((v, i) => `${(i * step).toFixed(1)},${(H - 4 - (v / max) * (H - 8)).toFixed(1)}`).join(" ");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "spark"); svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `Weekly low-rated reviews in this theme, last ${vals.length} weeks: ${vals.join(", ")}`);
    const pl = document.createElementNS("http://www.w3.org/2000/svg", "polyline"); pl.setAttribute("points", pts); svg.append(pl);
    return svg;
  }

  function quoteCard(q, label) {
    return h("blockquote", {}, h("p", { text: `“${q.text}”`, style: "margin:0" }),
      h("footer", { text: `${label ? label + " · " : ""}${stars(q.rating)} · ${fmt(q.date)}` }));
  }

  function render(d) {
    const m = d.meta, c = m.counts, top = new Set(d.top_themes);
    $("title").textContent = `Week ending ${fmt(m.window.end)}: what ${c.issue_reviews} low-rated reviews say`;
    $("lede").textContent = `Built from ${c.loaded.toLocaleString("en-IN")} public ${m.product} app reviews (${fmt(m.window.start)} to ${fmt(m.window.end)}). `
      + `The analysis groups the ${c.issue_reviews} low-rated English reviews into themes, finds a charge that keeps confusing users, and drafts a pulse and a support explainer. `
      + `Nothing leaves this page until you approve it.`;

    $("stats").textContent = `${c.loaded.toLocaleString("en-IN")} reviews collected · ${c.analysed.toLocaleString("en-IN")} English with 5+ words · ${c.issue_reviews} rated 1 to 3 stars and grouped into ${d.themes.length} themes. `
      + `${c.hinglish_excluded} Hinglish reviews were left out of the grouping because the model reads English only.`;
    const list = $("themeList"); list.replaceChildren();
    for (const t of d.themes) {
      const trendTxt = t.trend === "up" ? "rising" : t.trend === "down" ? "easing" : "steady";
      list.append(h("li", { class: "theme" + (top.has(t.id) ? " top" : "") },
        h("span", { class: "rank", text: String(t.rank) }),
        h("div", {},
          h("div", { class: "tname", text: t.label }),
          h("div", { class: "tdesc", text: t.description }),
          h("div", { class: "bar", "aria-hidden": "true" }, h("i", { style: `width:${t.share_pct * 2.2}%` })),
          h("div", { class: "tmeta" }, h("span", { text: `${t.share_pct}% of low-rated reviews (${t.size})` }), h("span", { text: `avg ${t.avg_rating.toFixed(1)} stars` }),
            h("span", { class: "badge " + t.trend, text: `${trendTxt}: ${t.recent_share_pct}% last 2 weeks vs ${t.earlier_share_pct}% before` }),
            top.has(t.id) ? h("span", { class: "badge", text: "top 3" }) : null)),
        sparkline(d.weekly, t.id)));
    }
    const q = $("quotes"); q.replaceChildren(...d.quotes.map((x) => quoteCard(x, x.theme)));

    const f = d.fee_issue;
    $("feeName").textContent = f.name;
    $("feeSummary").textContent = f.summary;
    $("feeStats").textContent = `Mentioned in ${f.mentions} of ${c.fee_scan.toLocaleString("en-IN")} reviews scanned. ${f.low_rated_mentions} were rated 1 to 3 stars, and ${f.confused_mentions} of those describe hidden, unexpected or unclear deductions (${f.recent_confused} in the last 2 weeks).`;
    $("feeQuotes").replaceChildren(...f.quotes.map((x) => quoteCard(x)));
    const tb = $("feeTable").querySelector("tbody"); tb.replaceChildren();
    for (const r of f.ranking) tb.append(h("tr", {}, h("td", { text: r.name }), h("td", { text: String(r.mentions) }), h("td", { text: String(r.low_rated) }), h("td", { text: String(r.confused) })));

    $("pulse").textContent = d.pulse.text;
    $("words").textContent = `${d.pulse.words} / 250 words`;
    const e = d.explainer;
    $("explTitle").textContent = e.title;
    $("bullets").replaceChildren(...e.bullets.map((b) => h("li", { text: b })));
    $("links").replaceChildren(...e.links.map((l) => h("li", {}, h("a", { href: l.url, target: "_blank", rel: "noopener noreferrer", text: l.label }), h("span", { text: `${l.publisher}` }))));
    $("checked").textContent = `Last checked: ${e.last_checked}`;
    $("copy").addEventListener("click", async () => {
      const text = `${e.title}\n` + e.bullets.map((b) => `- ${b}`).join("\n") + `\n\nSources:\n` + e.links.map((l) => l.url).join("\n") + `\nLast checked: ${e.last_checked}`;
      try { await navigator.clipboard.writeText(text); $("copy").textContent = "Copied"; } catch (err) { $("copy").textContent = "Copy failed"; }
      setTimeout(() => ($("copy").textContent = "Copy snippet"), 1800);
    });
    for (const id of ["themes", "fee", "outputs"]) $(id).hidden = false;
  }

  let digest = null;
  function renderApproval(p) {
    digest = p.digest;
    const box = $("actions"); box.replaceChildren();
    for (const a of p.actions) {
      box.append(h("div", { class: "action" },
        h("div", { class: "at", text: a.title }), h("code", { text: `MCP tool: ${a.tool}` }),
        h("details", {}, h("summary", { text: "Preview exactly what will be written" }), h("pre", { text: a.preview }))));
    }
    $("keyRow").hidden = !p.requires_approver_key;
    $("approval").hidden = false;
  }

  const reviewed = $("reviewed"), approveBtn = $("approve"), rejectBtn = $("reject"), result = $("result");
  reviewed.addEventListener("change", () => (approveBtn.disabled = !reviewed.checked));

  function resRow(ok, title, detail) {
    return h("div", { class: "res" + (ok ? "" : " bad") }, h("span", { class: "tick" + (ok ? "" : " no"), text: ok ? "✓" : "!" }),
      h("div", {}, h("div", { text: title }), detail ? h("small", { text: detail }) : null));
  }

  const STATUS = {
    appended: "Appended to the notes document", already_logged: "This entry was already in the notes document, so it was not added twice",
    draft_created: "Email draft created (not sent)", draft_exists: "This draft already exists (not sent)",
    sent_to_webhook: "Sent to the notes destination", draft_requested: "Draft requested at the email destination (not sent)",
  };

  async function decide(approve) {
    approveBtn.disabled = rejectBtn.disabled = true; result.replaceChildren();
    try {
      const r = await fetch("/api/pulse/decision", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ digest, approve, approver_key: $("approverKey").value || null }) });
      const j = await r.json();
      if (!r.ok) { result.append(resRow(false, j.detail || "Something went wrong.")); approveBtn.disabled = !reviewed.checked; rejectBtn.disabled = false; return; }
      $("gateLead").textContent = j.approved ? "Approved. The two actions below ran once; the email is a draft and was not sent." : "Rejected. Nothing was saved and no draft was created.";
      if (!j.approved) { result.append(resRow(true, j.message)); return; }
      for (const x of j.results) result.append(resRow(true, STATUS[x.status] || x.status, x.target));
      result.append(h("p", { class: "sub", text: j.transport === "mcp-stdio" ? "Ran through MCP over stdio (a separate MCP server process)."
        : `Not run through MCP on this host. ${j.note || "The same approval-guarded functions were called directly."}` }));
      reviewed.disabled = true;
    } catch (err) {
      result.append(resRow(false, "Could not reach the server. Nothing was saved."));
      approveBtn.disabled = !reviewed.checked; rejectBtn.disabled = false;
    }
  }
  approveBtn.addEventListener("click", () => decide(true));
  rejectBtn.addEventListener("click", () => decide(false));

  (async function init() {
    try {
      const [l, p] = await Promise.all([fetch("/api/pulse/latest"), fetch("/api/pulse/prepare")]);
      if (!l.ok) throw new Error((await l.json()).detail || "Could not load the pulse.");
      render(await l.json());
      if (p.ok) renderApproval(await p.json());
    } catch (err) {
      $("title").textContent = "The weekly pulse is not available";
      showError(String(err.message || err));
    }
  })();
})();
