import json
import time
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from goodnews import curate, main, render, sources, verify
from goodnews.config import load_config
from goodnews.models import Candidate, GoodNews

NOW = datetime(2026, 12, 6, 8, 0, tzinfo=timezone.utc)


def entry(title, link, days_ago=1, summary=""):
    ts = time.gmtime(NOW.timestamp() - days_ago * 86400)
    return {"title": title, "link": link, "summary": summary, "published_parsed": ts}


FEEDS = {
    "https://fda.example/rss": [
        entry("FDA approves first gene therapy for sickle cell disease in children",
              "https://fda.example/a", summary="The approval is based on a clinical trial showing efficacy."),
        entry("FDA warns about counterfeit drugs", "https://fda.example/b"),
        entry("Old approval news", "https://fda.example/old", days_ago=30),
    ],
    "https://news.example/rss": [
        entry("FDA approves first gene therapy for sickle cell disease in children!", "https://news.example/x"),
        entry("Malaria deaths decline in Africa after vaccine rollout", "https://news.example/y"),
    ],
}


def fake_parse(url, agent=None):
    return {"entries": FEEDS.get(url, []), "status": 200}


def cfg_with_feeds(tmp_path):
    p = tmp_path / "gn.yaml"
    p.write_text(
        "feeds:\n"
        "  - {name: FDA, tier: primary, url: 'https://fda.example/rss'}\n"
        "  - {name: News, tier: science_news, url: 'https://news.example/rss'}\n", encoding="utf-8")
    return str(p)


class _Feed(dict):
    entries = property(lambda self: self["entries"])


def parse_obj(url, agent=None):
    return _Feed(fake_parse(url, agent))


def test_fetch_and_prefilter_dedupes_and_drops_old(tmp_path):
    cfg = load_config(cfg_with_feeds(tmp_path))
    raw = sources.fetch(cfg, now=NOW, parse=parse_obj)
    assert all("old" not in c.link for c in raw)
    cands = sources.prefilter(raw, 50)
    titles = [c.title for c in cands]
    assert sum("sickle cell" in t for t in titles) == 1          # azonos hír egyszer
    assert cands[0].id == 1 and "sickle cell" in cands[0].title  # pozitív + elsődleges forrás elöl
    warn = next(c for c in cands if "warns" in c.title)
    assert warn.score < cands[0].score


def test_prefilter_skips_seen():
    c = Candidate(0, "S", "primary", "Same story", "", "https://a", "2026-12-01", 1)
    assert sources.prefilter([c], 10, seen={c.key: "2026-11-29"}) == []


def test_subject_has_hungarian_date():
    assert render.subject(date(2026, 12, 6)) == "A hét jó hírei – 2026. december 6."
    assert render.subject(date(2026, 1, 4), test=True).startswith("[TESZT] A hét jó hírei")


def test_parse_last_json_takes_final_object():
    text = 'Found {"x": 1} ... végül:\n{"status": "verified", "primary_source_url": "https://doi.org/1"}'
    assert verify.parse_last_json(text)["status"] == "verified"
    assert verify.parse_last_json("nincs json") is None


def _g():
    c = Candidate(1, "News", "science_news", "t", "s", "https://news.example/x", "2026-12-05")
    return GoodNews([c], "medicine", "Cím", "Összefoglaló", "Mert jó")


@pytest.mark.parametrize("res,ok", [
    ({"status": "verified", "primary_source_url": "https://nejm.org/a", "independent_source_url": "https://bbc.com/b"}, True),
    ({"status": "verified", "primary_source_url": "https://nejm.org/a", "independent_source_url": "https://www.nejm.org/c"}, False),
    ({"status": "verified", "primary_source_url": "", "independent_source_url": "https://bbc.com/b"}, False),
    ({"status": "partly", "primary_source_url": "https://nejm.org/a", "independent_source_url": "https://bbc.com/b",
      "caveat_hu": "Kis minta"}, False),
    ({"status": "false", "primary_source_url": "https://nejm.org/a", "independent_source_url": "https://bbc.com/b"}, False),
    (None, False),
])
def test_apply_requires_primary_and_independent(res, ok):
    cfg = load_config("nonexistent.yaml")
    assert verify.apply(_g(), res, cfg) is ok


def test_apply_accepts_partly_when_enabled():
    cfg = load_config("nonexistent.yaml")
    cfg["accept_partly"] = True
    g = _g()
    res = {"status": "partly", "primary_source_url": "https://nejm.org/a",
           "independent_source_url": "https://bbc.com/b", "caveat_hu": "Kis minta"}
    assert verify.apply(g, res, cfg) and g.status == "partly" and g.caveat == "Kis minta"


class FakeClient:
    """A válogatás (strukturált JSON) és a hírenkénti ellenőrzés válaszait adja vissza."""

    def __init__(self, verdicts):
        self.verdicts = verdicts
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if "format" in kw.get("output_config", {}):
            payload = json.loads(kw["messages"][0]["content"].split("\n\n", 1)[1])
            ids = {r["cím"][:20]: r["id"] for r in payload}
            items = [
                {"ids": [v for k, v in ids.items() if "FDA approves" in k], "category": "medicine",
                 "headline_hu": "Engedélyezték az első sarlósejtes génterápiát gyerekeknek",
                 "summary_hu": "Az FDA engedélyezte.", "why_good_hu": "Gyógyulást hozhat.",
                 "evidence_type": "regulatory_approval", "human_evidence": True, "importance": 5,
                 "verification_query": "FDA approval gene therapy sickle cell children"},
                {"ids": [v for k, v in ids.items() if "Malaria" in k], "category": "global_health",
                 "headline_hu": "Csökken a maláriahalálozás", "summary_hu": "…", "why_good_hu": "…",
                 "evidence_type": "official_statistics", "human_evidence": True, "importance": 4,
                 "verification_query": "malaria deaths decline vaccine"},
            ]
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps({"items": items}))])
        verdict = self.verdicts.pop(0)
        return SimpleNamespace(stop_reason="end_turn", container=None,
                               content=[SimpleNamespace(type="text", text="Ellenőriztem.\n" + json.dumps(verdict))])


def test_pipeline_sends_only_verified(tmp_path, monkeypatch):
    sent = {}
    monkeypatch.setattr(main, "send_email", lambda s, h, t: sent.update(subject=s, html=h, text=t) or True)
    monkeypatch.setattr(sources, "UA", "test")
    client = FakeClient([
        {"status": "verified", "primary_source_url": "https://fda.example/a", "primary_source_name": "FDA",
         "independent_source_url": "https://nejm.example/z", "independent_source_name": "NEJM", "reason": "ok"},
        {"status": "unverified", "primary_source_url": "", "reason": "nincs forrás"},
    ])
    state = tmp_path / "seen.json"
    rc = main.run(["--config", cfg_with_feeds(tmp_path), "--state", str(state), "--out", str(tmp_path / "out"),
                   "--date", "2026-12-06"], client=client, parse=parse_obj)
    assert rc == 0
    assert sent["subject"] == "A hét jó hírei – 2026. december 6."
    assert "sarlósejtes" in sent["html"] and "malária" not in sent["html"].lower()
    assert "https://nejm.example/z" in sent["html"]
    seen = json.loads(state.read_text())
    assert any("sickle cell" in k for k in seen)
    verify_calls = [c for c in client.calls if "tools" in c]
    assert verify_calls and verify_calls[0]["tools"][0]["type"] == "web_search_20260318"


def test_pipeline_without_key_uses_primary_fallback(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rc = main.run(["--config", cfg_with_feeds(tmp_path), "--state", str(tmp_path / "s.json"),
                   "--out", str(tmp_path / "out"), "--date", "2026-12-06", "--dry-run"], parse=parse_obj)
    assert rc == 0
    html = (tmp_path / "out" / "goodnews-latest.html").read_text()
    assert "AI-ellenőrzés nélkül" in html or "automatikus tényellenőrzés nélkül" in html
    assert "sickle cell" in html and "Malaria" not in html   # csak elsődleges forrásból


# --- költségnaplózás -------------------------------------------------------------------------
from releasenote import usage as usage_mod


def _resp(model="claude-opus-5-5", i=1000, o=500, cr=0, cw=0, searches=0):
    u = SimpleNamespace(input_tokens=i, output_tokens=o, cache_read_input_tokens=cr,
                        cache_creation_input_tokens=cw,
                        server_tool_use=SimpleNamespace(web_search_requests=searches))
    return SimpleNamespace(model=model, usage=u)


def test_cost_estimate_opus():
    t = usage_mod.Tracker()
    t.record(_resp(i=1_000_000, o=100_000, cr=1_000_000, searches=10), "ellenőrzés")
    # 4 $ + 2 $ + 0,20 $ + 10 × 0,01 $
    assert t.total() == pytest.approx(6.30)


def test_unknown_model_not_priced_and_bad_resp_ignored():
    t = usage_mod.Tracker()
    t.record(_resp(model="claude-x-9"), "a")
    t.record(object(), "b")  # nincs usage: nem dobhat kivételt
    assert t.total() == 0 and t.by_phase()["a"]["unpriced"] == 1 and "b" not in t.by_phase()


def test_finish_writes_jsonl_and_report(tmp_path, monkeypatch):
    usage_mod.tracker.reset()
    usage_mod.record(_resp(i=2000, o=1000), "válogatás")
    summ = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    f = tmp_path / "usage.jsonl"
    usage_mod.finish("goodnews", date(2026, 12, 6), "send", str(f))
    usage_mod.finish("goodnews", date(2026, 12, 13), "send", str(f))  # a tracker változatlan: két rekord
    rec = json.loads(f.read_text().splitlines()[0])
    assert rec["app"] == "goodnews" and rec["cost_usd"] == pytest.approx(0.028)
    assert "Claude-költség" in summ.read_text()
    assert "2026-12" in usage_mod.monthly_report(str(f))
    usage_mod.tracker.reset()


def test_pipeline_logs_cost(tmp_path, monkeypatch):
    usage_mod.tracker.reset()
    monkeypatch.setattr(main, "send_email", lambda s, h, t: True)
    monkeypatch.setattr(usage_mod, "USAGE_FILE", str(tmp_path / "u.jsonl"))
    monkeypatch.chdir(tmp_path)
    client = FakeClient([
        {"status": "verified", "primary_source_url": "https://fda.example/a", "independent_source_url": "https://nejm.example/z"},
        {"status": "unverified"}])
    orig = client.create
    client.create = lambda **kw: _with_usage(orig(**kw))
    client.beta.messages.create = client.create
    cfg = cfg_with_feeds(tmp_path)
    rc = main.run(["--config", cfg, "--state", str(tmp_path / "s.json"), "--out", str(tmp_path / "o"),
                   "--date", "2026-12-06", "--dry-run"], client=client, parse=parse_obj)
    assert rc == 0
    rec = json.loads((tmp_path / "state" / "usage.jsonl").read_text().splitlines()[0])
    assert set(rec["phases"]) == {"válogatás", "ellenőrzés"} and rec["phases"]["ellenőrzés"]["calls"] == 2
    usage_mod.tracker.reset()


def _with_usage(r):
    r.model, r.usage = "claude-opus-5-5", _resp().usage
    return r
