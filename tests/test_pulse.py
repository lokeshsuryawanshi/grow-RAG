"""Milestone 5: review intelligence, pulse and explainer limits, and the approval-gated MCP actions."""
from __future__ import annotations

import asyncio
import csv
import json
import os
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from pulse import actions, fee, llm, pipeline, quotes, reviews as rv, sinks, themes as th, writer
from pulse.reviews import Review


def R(text, rating=1, date_="2026-12-01", id_=None, helpful=0):
    return Review(id=id_ or str(abs(hash(text)) % 10**8), date=date_, rating=rating, text=text, helpful=helpful)


# ------------------------------------------------------------------ reviews and quotes

def test_personal_data_is_masked_before_anything_else():
    t = rv.clean_text("call me on 9876543210 or mail a.b@example.com, PAN ABCDE1234F   please")
    assert "9876543210" not in t and "example.com" not in t and "ABCDE1234F" not in t
    assert t.count(rv.MASK) == 3 and "  " not in t


def test_hinglish_and_script_filters():
    assert rv.is_hinglish("bahut achha app hai isme paisa invest karna chahiye")
    assert not rv.is_hinglish("The main issue is that the app is slow for me during the day")
    assert not rv.is_english_like("यह ऐप बहुत अच्छा है और आसान भी")
    kept = rv.usable([R("nice app", id_="a"), R("withdrawals take many days to reach my bank", id_="b")])
    assert [r.id for r in kept] == ["b"]


def test_quotes_are_verbatim_and_never_include_masked_or_shouting_text():
    pool = [R("THIS APP IS A TOTAL SCAM AND I HATE IT SO MUCH", id_="1"), R("call 9876543210 about my stuck withdrawal request please", id_="2"),
            R("Whenever I sell stocks, the per-order charges and other deductions are not clearly displayed.", id_="3")]
    cleaned = [Review(id=r.id, date=r.date, rating=r.rating, text=rv.clean_text(r.text)) for r in pool]   # the masking step runs first
    got = quotes.pick(cleaned, [0, 1, 2], n=3)
    assert [q["id"] for q in got] == ["3"]
    assert quotes.is_verbatim(got[0]["text"], pool)


def test_long_review_gives_a_whole_sentence_excerpt_that_is_still_verbatim():
    text = ("I have used this app for two years and it was fine until recently. " * 2
            + "Whenever I sell stocks, the per-order charges and other deductions are not clearly displayed. And then more words follow here " * 2)
    r = R(text, id_="x")
    q = quotes.quote_from(r, prefer=fee._rx(fee._FEE_WORD))
    assert q and q in text and "charges" in q


# ------------------------------------------------------------------ themes

def test_kmeans_is_deterministic_and_respects_the_five_theme_cap():
    rng = np.random.default_rng(0)
    centres = rng.normal(size=(6, 16))
    X = np.vstack([c + 0.05 * rng.normal(size=(30, 16)) for c in centres]).astype("float32")
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    a, _, info = th.fit(X, k_range=(4, 5, 6, 7))
    b, _, _ = th.fit(X, k_range=(4, 5, 6, 7))
    assert (a == b).all() and info["k"] <= th.MAX_THEMES == 5 and len(set(a)) <= 5


# ------------------------------------------------------------------ fee detection

def test_confusion_is_not_the_same_as_too_expensive():
    pool = [R("brokerage is too high compared to other apps", 1, id_="a"), R("brokerage charges too high and very costly", 2, id_="b"),
            R("hidden charges were deducted when I sold and nothing was clearly shown", 1, id_="c"),
            R("MTF interest charged and I was not told about it", 1, id_="d"), R("great app love it", 5, id_="e")]
    d = fee.detect(pool)
    assert d["id"] == "trade_charges" and d["confused_mentions"] == 1 and d["low_rated_mentions"] == 3
    assert d["quotes"] and all(quotes.is_verbatim(q["text"], pool) for q in d["quotes"])


def test_specific_fee_families_win_over_the_general_one():
    assert fee.family_of("exit load was charged when I redeemed").id == "exit_load"
    assert fee.family_of("auto square off charges of 50 rupees taken").id == "auto_square_off"
    assert fee.family_of("too much brokerage").id == "trade_charges"
    assert fee.family_of("the app is slow") is None


# ------------------------------------------------------------------ writer limits and grounding

PASSAGES = [{"id": 0, "source_id": "a", "title": "A", "url": "https://a.example", "publisher": "Groww", "checked": "2026-12-23",
             "text": "Brokerage: ₹20 or 0.1% of trade value per order. DP charges: ₹16.5 plus ₹3.5. GST: 18% on all charges."},
            {"id": 1, "source_id": "b", "title": "B", "url": "https://b.example", "publisher": "SEBI", "checked": "2026-12-23",
             "text": "The MII charges recovered from the end client should be True to Label."}]


def test_every_number_in_the_explainer_must_be_in_the_sources():
    assert writer.ungrounded_numbers(["Brokerage is ₹20 or 0.1%.", "DP charge is ₹16.50 plus ₹3.50."], PASSAGES) == []
    assert writer.ungrounded_numbers(["Brokerage is ₹25."], PASSAGES) == ["₹25"]
    with pytest.raises(ValueError):
        writer._check_bullets(["Brokerage is ₹25 per order for every trade you place.", "GST is 18% on all charges.", "DP charges are ₹16.5 per sell."], PASSAGES)


def test_bullet_limits_and_advice_wording_are_enforced():
    ok = ["Brokerage is ₹20 or 0.1% of trade value.", "GST of 18% applies to all charges.", "DP charges are ₹16.5 plus ₹3.5 on sells."]
    writer._check_bullets(ok, PASSAGES)
    with pytest.raises(ValueError):
        writer._check_bullets(ok + ["You should avoid selling small amounts of shares ever."], PASSAGES)
    with pytest.raises(ValueError):
        writer._check_bullets(ok[:2], PASSAGES)                       # fewer than 3
    with pytest.raises(ValueError):
        writer._check_bullets(ok * 3, PASSAGES)                       # more than 6


def test_citation_artifacts_are_stripped_from_bullets():
    assert writer._clean_bullet("- Brokerage is ₹20 (Groww Help, passage 3).") == "Brokerage is ₹20."
    assert writer._clean_bullet("1) GST is 18% [2]") == "GST is 18%"


def test_links_come_from_the_sources_the_bullets_rest_on():
    bullets = ["Brokerage is ₹20 or 0.1% of trade value per order.", "A charge must be True to Label for the end client."]
    links = writer._choose_links(bullets, PASSAGES)
    assert [l["id"] for l in links] == ["a", "b"] and len({l["url"] for l in links}) == 2


# ------------------------------------------------------------------ the whole workflow, offline (templates only)

@pytest.fixture
def mini_csv(tmp_path):
    topics = [
        "The app is very slow and keeps crashing during trading hours, order number {i}",
        "Hidden charges were deducted on every sell order and nothing is clearly shown, trade {i}",
        "Customer support never replies and my complaint number {i} is still unresolved",
        "Unable to finish KYC verification, my bank account link fails again and again, attempt {i}",
        "Withdrawal to my bank is delayed for many days, ticket {i} is still open",
    ]
    end = date(2026, 12, 22)
    rows, n = [], 0
    for t in topics:
        for i in range(14):
            n += 1
            rows.append({"review_id": f"r{n}", "date": (end - timedelta(days=(n * 5) % 70)).isoformat(), "rating": 1 + n % 2,
                         "text": t.format(i=i), "helpful_votes": 0, "app_version": ""})
    p = tmp_path / "reviews.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    return p


def test_workflow_meets_every_limit_without_a_model(mini_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(th, "CACHE", tmp_path / "vecs.npz")
    out = pipeline.run(mini_csv, today=date(2026, 12, 23), use_llm=False, write=False)
    assert 1 <= len(out["themes"]) <= 5 and len(out["top_themes"]) == 3
    assert out["pulse"]["words"] <= 250 and writer.count_words(out["pulse"]["text"]) <= 250
    e = out["explainer"]
    assert 1 <= len(e["bullets"]) <= 6 and len(e["links"]) == 2 and len({l["url"] for l in e["links"]}) == 2
    assert e["last_checked"] and all(l["url"].startswith("https://") for l in e["links"])
    assert out["fee_issue"]["id"] == "trade_charges"
    assert {"pulse", "fee_summary"} <= set(out["meta"]["used_templates_for"])      # no model, so templates were used, and it says so
    rec = out["record"]
    assert set(rec) == {"date", "top_themes", "weekly_pulse", "identified_fee_issue", "explanation_bullets", "source_links"}
    assert rec["date"] == "2026-12-23" and len(rec["source_links"]) == 2
    assert out["email"]["subject"].startswith("Weekly Product Pulse + Customer Clarification") and out["email"]["subject"].endswith("2026-12-23")
    assert out["pulse"]["text"] in out["email"]["body"] and e["bullets"][0] in out["email"]["body"]


# ------------------------------------------------------------------ approval gate and the two actions

@pytest.fixture
def result():
    rec = {"date": "2026-12-23", "top_themes": ["A (30%)"], "weekly_pulse": "Pulse text", "identified_fee_issue": "Fee: summary",
           "explanation_bullets": ["b1", "b2", "b3"], "source_links": ["https://a.example", "https://b.example"]}
    return {"record": rec, "email": {"subject": "Weekly Product Pulse + Customer Clarification \u2014 2026-12-23", "body": "Hello\n"}}


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("PULSE_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("PULSE_TRANSPORT", "direct")
    for k in ("PULSE_SINK", "PULSE_WEBHOOK_URL", "PULSE_APPROVER_KEY", "PULSE_EMAIL_TO"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "out"


def test_the_tools_refuse_to_run_without_an_approval_token(isolated, result):
    a = actions.prepare(result)["actions"]
    with pytest.raises(PermissionError):
        sinks.append_to_notes(**a[0]["arguments"])
    with pytest.raises(PermissionError):
        sinks.create_email_draft(**a[1]["arguments"], approval="forged")
    assert not isolated.exists()


def test_a_token_is_only_good_for_the_exact_arguments_it_was_issued_for(result):
    a = actions.prepare(result)["actions"][0]["arguments"]
    tok = sinks.token_for("append_to_notes", a, actions._SECRET)
    sinks.authorize("append_to_notes", a, tok)
    with pytest.raises(PermissionError):
        sinks.authorize("append_to_notes", {**a, "entry_id": "other"}, tok)
    with pytest.raises(PermissionError):
        sinks.authorize("create_email_draft", a, tok)


def test_prepare_executes_nothing(isolated, result):
    p = actions.prepare(result)
    assert [x["tool"] for x in p["actions"]] == ["append_to_notes", "create_email_draft"] and p["digest"]
    assert not isolated.exists()


def test_a_stale_digest_is_refused_and_logged(isolated, result):
    with pytest.raises(ValueError):
        asyncio.run(actions.approve(result, "0" * 64))
    assert "refused_stale" in (isolated / "approvals.jsonl").read_text()
    assert not (isolated / "weekly_pulse_log.md").exists()


def test_reject_does_nothing_but_leave_an_audit_line(isolated, result):
    out = actions.reject(result, actions.digest(result))
    assert out["approved"] is False and not (isolated / "weekly_pulse_log.md").exists()
    assert json.loads((isolated / "approvals.jsonl").read_text().splitlines()[-1])["decision"] == "rejected"


def test_approval_appends_the_entry_and_creates_an_unsent_draft_once(isolated, result):
    dg = actions.digest(result)
    out = asyncio.run(actions.approve(result, dg))
    assert [r["status"] for r in out["results"]] == ["appended", "draft_created"] and out["results"][1]["sent"] is False
    log = (isolated / "weekly_pulse_log.md").read_text(encoding="utf-8")
    assert "Pulse text" in log and '"source_links"' in log and log.count("<!-- entry:") == 1
    eml = next((isolated / "drafts").glob("*.eml")).read_bytes().decode()
    assert "X-Unsent: 1" in eml and "Subject:" in eml
    again = asyncio.run(actions.approve(result, dg))                       # a double click must not duplicate anything
    assert [r["status"] for r in again["results"]] == ["already_logged", "draft_exists"]
    assert (isolated / "weekly_pulse_log.md").read_text(encoding="utf-8").count("<!-- entry:") == 1


def test_nothing_in_the_package_can_send_email():
    import pathlib, re
    code = "\n".join(p.read_text() for p in pathlib.Path("pulse").glob("*.py"))
    assert not re.search(r"smtplib|\.sendmail\(|send_message\(|users\(\)\.messages\(\)\.send|messages/send", code)


def test_the_real_mcp_server_runs_the_tools_over_stdio(isolated, result, monkeypatch):
    monkeypatch.setenv("PULSE_TRANSPORT", "mcp")
    out = asyncio.run(actions.approve(result, actions.digest(result)))
    assert out["transport"] == "mcp-stdio", out.get("note")
    assert [r["status"] for r in out["results"]] == ["appended", "draft_created"]
    assert (isolated / "weekly_pulse_log.md").exists()


def test_a_real_destination_needs_the_approver_key(isolated, result, monkeypatch):
    hits = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            hits.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200); self.end_headers(); self.wfile.write(b"{}")

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("PULSE_SINK", "webhook")
    monkeypatch.setenv("PULSE_WEBHOOK_URL", f"http://127.0.0.1:{srv.server_port}/hook")
    monkeypatch.setenv("PULSE_APPROVER_KEY", "s3cret")
    dg = actions.digest(result)
    assert actions.prepare(result)["requires_approver_key"] is True
    with pytest.raises(PermissionError):
        asyncio.run(actions.approve(result, dg, "wrong"))
    assert hits == []
    out = asyncio.run(actions.approve(result, dg, "s3cret"))
    srv.shutdown()
    assert [h["action"] for h in hits] == ["append_to_notes", "create_email_draft"]
    assert [r["status"] for r in out["results"]] == ["sent_to_webhook", "draft_requested"]


# ------------------------------------------------------------------ HTTP API

@pytest.fixture
def client(result, monkeypatch):
    from fastapi.testclient import TestClient

    from app.server import app

    monkeypatch.setattr(pipeline, "latest", lambda: result)
    return TestClient(app)


def test_api_prepare_then_reject_then_stale_approve(client, result, isolated):
    p = client.get("/api/pulse/prepare").json()
    assert p["digest"] == actions.digest(result) and len(p["actions"]) == 2 and not isolated.exists()
    assert client.post("/api/pulse/decision", json={"digest": p["digest"], "approve": False}).json()["approved"] is False
    r = client.post("/api/pulse/decision", json={"digest": "bad", "approve": True})
    assert r.status_code == 409
    r = client.post("/api/pulse/decision", json={"digest": p["digest"], "approve": True}).json()
    assert r["approved"] and [x["status"] for x in r["results"]] == ["appended", "draft_created"]


def test_api_latest_serves_the_last_run(client, result):
    assert client.get("/api/pulse/latest").json()["record"]["date"] == "2026-12-23"


# ------------------------------------------------------------------ submission files

def test_the_reviews_sample_is_small_deterministic_and_masked(mini_csv, tmp_path, monkeypatch):
    from pulse import deliverables

    monkeypatch.setattr(deliverables, "OUT", tmp_path / "d")
    n1 = deliverables.reviews_sample(mini_csv, n=20)
    first = (tmp_path / "d" / "reviews_sample.csv").read_text(encoding="utf-8")
    n2 = deliverables.reviews_sample(mini_csv, n=20)
    assert n1 == n2 == 20 and first == (tmp_path / "d" / "reviews_sample.csv").read_text(encoding="utf-8")
    assert "reviewer" not in first.splitlines()[0] and "name" not in first.splitlines()[0]
