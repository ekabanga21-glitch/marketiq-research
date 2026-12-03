"""Phase 6: research workspace, filings, supply chain, mocked AI assistant. Isolated pytest database; no network; no live AI."""
import asyncio

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient

from marketiq.ai.config import APPROVAL_FIELDS, DEFAULT_SETTINGS
from marketiq.ai.engine import AIEngine
from marketiq.ai.schemas import TokenUsage
from marketiq.api.routers import filings as F
from marketiq.api.routers import notebook as N
from marketiq.api.routers import supply as S
from marketiq.core.config import MONGO_URL
from marketiq.core.db import _active
from marketiq.core.models import utcnow

LOOP = asyncio.new_event_loop()
DB = AsyncIOMotorClient(MONGO_URL, io_loop=LOOP)["marketiq_pytest_phase6"]
O = {}


def run(fn):
    async def go():
        tok = _active.set(DB)
        try:
            return await fn()
        finally:
            _active.reset(tok)
    return LOOP.run_until_complete(go())


def err(fn) -> HTTPException:
    with pytest.raises(HTTPException) as e:
        run(fn)
    return e.value


assert DB.name.startswith("marketiq_pytest_")  # only the isolated test database is ever dropped


@pytest.fixture(autouse=True, scope="module")
def clean():
    LOOP.run_until_complete(DB.client.drop_database(DB.name))
    now = utcnow()
    LOOP.run_until_complete(DB.instrument_master.insert_one({"_id": "eq:aapl.us", "name": "Fixture Apple", "asset_class": "equity", "ticker": "AAPL",
                                                             "currency": "USD", "exchange": "Nasdaq", "cik": 320193, "security_type": "Common Stock"}))
    for pid_ in ("openai", "sec_edgar"):
        LOOP.run_until_complete(DB.provider_configs.insert_one({"provider_id": pid_, "enabled": True}))
    LOOP.run_until_complete(DB.news_articles.insert_one({"_id": __import__("bson").ObjectId("6b0000000000000000000001"), "headline": "Fixture: Chipmaker X raises guidance",
                                                         "publisher": "Fixture Wire", "url": "https://example.com/a", "published_at": now, "tickers": ["AAPL"],
                                                         "description": "Fixture article text.", "source_type": "news", "content_hash": "h1"}))
    LOOP.run_until_complete(DB.sec_filings.insert_one({"_id": "0000320193-26-000001", "cik": 320193, "instrument_id": "eq:aapl.us", "company": "Fixture Co",
                                                       "form": "10-Q", "is_amendment": False, "filed": "2026-01-30", "report_date": "2025-12-27",
                                                       "primary_document": "fx.htm", "url": "https://www.sec.gov/Archives/edgar/data/320193/x/fx.htm"}))
    yield
    LOOP.run_until_complete(DB.client.drop_database(DB.name))


def project(**kw):
    body = N.ProjectIn(title=kw.pop("title", "Fixture project"), **kw)
    return run(lambda: N.create_project(body, owner=O))["id"]


def test_project_crud_search_filter_archive():
    pid = project(title="Fixture margins study", type="company", tags=["margins"], instruments=["eq:aapl.us"])
    project(title="Fixture macro study", type="macroeconomic")
    assert [p["title"] for p in run(lambda: N.list_projects(q="margins", owner=O))["items"]] == ["Fixture margins study"]
    assert len(run(lambda: N.list_projects(type="macroeconomic", owner=O))["items"]) == 1
    run(lambda: N.update_project(pid, N.ProjectIn(title="Fixture margins study", status="archived"), owner=O))
    assert pid not in [p["id"] for p in run(lambda: N.list_projects(owner=O))["items"]]
    assert pid in [p["id"] for p in run(lambda: N.list_projects(status="archived", owner=O))["items"]]
    acts = run(lambda: N.get_project(pid, owner=O))["activity"]
    assert {a["action"] for a in acts} >= {"project_created", "project_updated"}
    assert err(lambda: N.create_project(N.ProjectIn(title="x", instruments=["eq:doesnotexist.zz"]), owner=O)).status_code == 404


def test_evidence_provenance_from_server_and_fact_rules():
    pid = project()
    eid = run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="news_article", ref_id="6b0000000000000000000001", title="Forged", stance="supports"), owner=O))["id"]
    ev = run(lambda: N.get_project(pid, owner=O))["evidence"][0]
    assert ev["title"] == "Fixture: Chipmaker X raises guidance" and ev["organization"] == "Fixture Wire" and ev["classification"] == "secondary"
    assert err(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="t", nature="fact"), owner=O)).status_code == 422
    assert run(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="t", nature="fact", evidence_ids=[eid]), owner=O))["id"]
    aid = run(lambda: N.add_item(pid, N.ItemIn(section="assumption", text="margins stay flat"), owner=O))["id"]
    # an assumption cannot silently become a fact
    assert err(lambda: N.update_item(pid, aid, N.ItemIn(section="assumption", text="margins stay flat", nature="fact"), owner=O)).status_code == 422
    assert err(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="t", nature="ai_generated"), owner=O)).status_code == 422
    # owner notes can be linked but never as primary sources
    assert err(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="research_item", ref_id=aid, classification="primary"), owner=O)).status_code == 422
    # external sources: unsafe URLs rejected, explicit classification required
    assert err(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="external", title="x", classification="secondary", url="javascript:alert(1)"), owner=O)).status_code == 422
    assert err(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="external", title="x"), owner=O)).status_code == 422
    # evidence from another project cannot be linked
    other = project()
    assert err(lambda: N.add_item(other, N.ItemIn(section="thesis", text="t", evidence_ids=[eid]), owner=O)).status_code == 422


def test_snapshot_preserved_when_source_changes():
    pid = project()
    run(lambda: DB.price_history.insert_one({"instrument_id": "idx:spx", "date": "2026-01-05", "value": 100.0, "provider": "fred"}))
    run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="market", ref_id="idx:spx|2026-01-05"), owner=O))
    run(lambda: DB.price_history.update_one({"instrument_id": "idx:spx", "date": "2026-01-05"}, {"$set": {"value": 105.0}}))
    ev = run(lambda: N.get_project(pid, owner=O))["evidence"][0]
    assert ev["snapshot"]["value"] == 100.0 and ev["mode"] == "snapshot"


SAMPLE = ("<html><head><title>t</title><script>alert('x')</script></head><body><ix:header>hidden</ix:header>"
          "<p>PART I</p><p>Item 1. Financial Statements</p><p>" + "Revenue rose. " * 60 + "</p>"
          "<p>Item 1A. Risk Factors</p><p>" + "Supply chain disruption may harm results. " * 20 + "</p>"
          "<p>Item 2. Management's Discussion</p><p>" + "Liquidity remained strong. " * 30 + "</p><a href='javascript:x'>link</a></body></html>")


def test_document_sanitized_sections_search_cache_and_excerpt():
    text = F.html_to_text(SAMPLE)
    assert "alert" not in text and "hidden" not in text and "<" not in text and "javascript" not in text
    secs = F.detect_sections(text)
    assert [s["item"] for s in secs] == ["Item 1", "Item 1A", "Item 2"]
    calls = []

    def handler(req):
        calls.append(str(req.url))
        return httpx.Response(200, content=SAMPLE.encode(), headers={"content-type": "text/html"})
    orig = F.SecAdapter.__init__

    def patched(self, db, ua, transport=None):
        orig(self, db, ua, httpx.MockTransport(handler))
    F.SecAdapter.__init__ = patched
    try:
        r1 = run(lambda: F.retrieve("0000320193-26-000001", owner=O))
        r2 = run(lambda: F.retrieve("0000320193-26-000001", owner=O))
        assert not r1["cached"] and r2["cached"] and len(calls) == 1 and calls[0].startswith("https://www.sec.gov/Archives/edgar/data/320193/")
        assert err(lambda: F.retrieve("0000320193-26-000001", document="../../etc/passwd", owner=O)).status_code == 422
        assert err(lambda: F.retrieve("0000320193-26-000001", document="other.htm", owner=O)).status_code == 422  # not in SEC index
    finally:
        F.SecAdapter.__init__ = orig
    hits = run(lambda: F.search("0000320193-26-000001", "supply chain", owner=O))["hits"]
    assert hits and "Supply chain" in hits[0]["excerpt"]
    pid = project()
    stale = N.EvidenceIn(ref_type="filing_excerpt", ref_id="0000320193-26-000001", offset=hits[0]["offset"] + 5, length=60, expected_text=text[hits[0]["offset"]:hits[0]["offset"] + 60])
    assert err(lambda: N.add_evidence(pid, stale, owner=O)).status_code == 422  # stale offsets never save a different passage
    assert err(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="filing_excerpt", ref_id="0000320193-26-000001", offset=0, length=60), owner=O)).status_code == 422
    good = text[hits[0]["offset"]:hits[0]["offset"] + 60]
    run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="filing_excerpt", ref_id="0000320193-26-000001", offset=hits[0]["offset"], length=60, expected_text=good), owner=O))
    ev = run(lambda: N.get_project(pid, owner=O))["evidence"][0]
    assert ev["excerpt"].startswith("Supply chain") and ev["classification"] == "primary" and ev["snapshot"]["is_amendment"] is False


def test_amendments_kept_separately():
    async def go():
        for acc, form in (("0000000001-26-000001", "10-K"), ("0000000001-26-000002", "10-K/A")):
            await DB.sec_filings.update_one({"_id": acc}, {"$setOnInsert": {"instrument_id": "eq:amend.us", "form": form, "is_amendment": form.endswith("/A"),
                                                                            "filed": "2026-02-01", "company": "A", "cik": 1}}, upsert=True)
        await DB.sec_filings.update_one({"_id": "0000000001-26-000001"}, {"$setOnInsert": {"form": "10-K/A"}}, upsert=True)  # rediscovery never overwrites
        return await F.list_filings("eq:amend.us", owner=O)
    rows = {r["accession"]: r for r in run(go)["items"]}
    assert rows["0000000001-26-000001"]["form"] == "10-K" and rows["0000000001-26-000002"]["is_amendment"] is True


def ent(kind, name, **kw):
    return run(lambda: S.create_entity(S.EntityIn(kind=kind, name=name, **kw), owner=O))["id"]


def test_supply_chain_identity_relationships_quant_graph():
    a = ent("listed_company", "Fixture Apple", instrument_id="eq:aapl.us")
    assert err(lambda: S.create_entity(S.EntityIn(kind="listed_company", name="Dup", instrument_id="eq:aapl.us"), owner=O)).status_code == 409
    assert err(lambda: S.create_entity(S.EntityIn(kind="private_company", name="Fixture Apple Inc."), owner=O)).status_code == 409
    assert ent("private_company", "Fixture Apple Inc.", confirm_distinct=True)
    assert err(lambda: S.create_entity(S.EntityIn(kind="listed_company", name="No id"), owner=O)).status_code == 422
    sup = ent("private_company", "Fixture Supplier")
    reg = ent("region", "Fixture Region")
    sub = ent("private_company", "Fixture Sub-supplier")
    rel = lambda **kw: S.RelationshipIn(**{"type": "supplier_to_customer", "description": "fixture", **kw})  # noqa: E731
    assert err(lambda: S.create_rel(rel(source_id=sup, target_id=a, status="documented"), owner=O)).status_code == 422
    src = [S.SourceRef(ref_type="filing", ref_id="0000320193-26-000001")]
    r1 = run(lambda: S.create_rel(rel(source_id=sup, target_id=a, status="documented", sources=src), owner=O))["id"]
    bad_q = [S.Quant(metric="revenue_exposure", value=12.0, unit="%", denominator="Supplier revenue", period="FY2025", basis="evidence")]
    assert err(lambda: S.create_rel(rel(source_id=sup, target_id=a, quantitative=bad_q), owner=O)).status_code == 422
    ok_q = [S.Quant(metric="revenue_exposure", value=12.0, unit="%", denominator="Supplier revenue", period="FY2025", basis="owner_assumption")]
    run(lambda: S.create_rel(rel(source_id=a, target_id=reg, type="company_to_manufacturing_region", quantitative=ok_q), owner=O))
    run(lambda: S.create_rel(rel(source_id=sub, target_id=sup), owner=O))
    assert err(lambda: S.create_rel(rel(source_id=a, target_id=a), owner=O)).status_code == 422
    view = run(lambda: S.entity_rels(a, owner=O))
    assert [r["source_name"] for r in view["upstream"]] == ["Fixture Supplier"] and view["upstream"][0]["status"] == "documented"
    assert view["geographic"][0]["quantitative"][0]["label"] == "Owner assumption" and view["geographic"][0]["status"] == "unverified"
    assert len(run(lambda: S.entity_rels(a, status="documented", owner=O))["upstream"]) == 1
    assert run(lambda: S.entity_rels(a, status="documented", owner=O))["downstream"] == []
    g1 = run(lambda: S.graph(a, depth=1, owner=O))
    assert {n["name"] for n in g1["nodes"]} == {"Fixture Apple", "Fixture Supplier", "Fixture Region"}
    g2 = run(lambda: S.graph(a, depth=5, owner=O))
    assert g2["depth"] == 2 and any(e["indirect"] for e in g2["edges"]) and len(g2["nodes"]) <= S.MAX_NODES
    # relationships linked to research keep their verification label
    pid = project(type="supply_chain")
    run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="supply_relation", ref_id=r1), owner=O))
    assert run(lambda: N.get_project(pid, owner=O))["evidence"][0]["classification"] == "unverified"
    assert err(lambda: S.create_risk(S.RiskIn(category="supplier_concentration", description="x"), owner=O)).status_code == 422
    assert run(lambda: S.create_risk(S.RiskIn(entity_id=a, category="supplier_concentration", description="Single supplier"), owner=O))["id"]


async def _md_async(cp):
    return await N.to_markdown(await N.output_or_404(cp))


def _md(cp):
    return _md_async(cp)


def test_outputs_edit_copy_markdown():
    pid = project(title="Fixture output project")
    out = run(lambda: N.create_output("company_note", pid, owner=O))["id"]
    run(lambda: N.update_output(out, N.OutputIn(title="My note", sections=[N.Section(heading="Executive summary", body="Body text")]), owner=O))
    cp = run(lambda: N.copy_output(out, owner=O))["id"]
    md = run(lambda: _md(cp))
    assert md.startswith("# My note (copy)") and "## Executive summary" in md and "Body text" in md
    assert err(lambda: N.create_output("nope", owner=O)).status_code == 422


class FakeClient:
    def __init__(self, raw):
        self.raw, self.calls = raw, []

    async def complete_json(self, **kw):
        self.calls.append(kw)
        return self.raw, TokenUsage(input_tokens=100, output_tokens=50), 1


def _approve(daily=0.25):
    s = {**DEFAULT_SETTINGS, "daily_budget_usd": daily}
    s["approved_snapshot"] = {k: s[k] for k in APPROVAL_FIELDS}
    s["approved_at"] = utcnow()
    run(lambda: DB.ai_settings.replace_one({"_id": "openai"}, {"_id": "openai", **s}, upsert=True))


RAW = {"research_question": "q", "factual_findings": [{"statement": "Guidance raised", "source_ids": ["E1"]}, {"statement": "Invented", "source_ids": ["E9"]}],
       "interpretation": [{"statement": "Demand strong", "source_ids": ["E1", "X7"]}], "contradictory_evidence": [], "assumptions": [], "uncertainties": ["u"],
       "missing_information": ["m"], "suggested_questions": ["s"], "insufficient_evidence": False}


def test_ai_context_citations_draft_accept_mocked(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-not-used")
    monkeypatch.setenv("AI_LIVE_VALIDATION_AUTHORIZED", "true")  # mocked client only
    _approve()
    pid = project()
    eid = run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="news_article", ref_id="6b0000000000000000000001"), owner=O))["id"]
    fake = FakeClient(RAW)
    body = N.AssistantIn(task="summarize", question="What changed in guidance?", evidence_ids=[eid])
    res = run(lambda: N.assistant_run(pid, body, AIEngine(N.db, client=fake)))
    sent = fake.calls[0]["user"]
    assert "Fixture: Chipmaker X raises guidance" in sent and "UNTRUSTED" in sent.upper() and len(fake.calls) == 1
    assert [f["statement"] for f in res["output"]["factual_findings"]] == ["Guidance raised"]
    assert res["output"]["interpretation"] == [] and res["status"] == "draft" and len(res["validation"]["citation_warnings"]) == 2
    assert run(lambda: N.accept_draft(pid, res["id"], N.AcceptIn(parts=["factual_findings"]), owner=O))["saved"] == 1
    item = [i for i in run(lambda: N.get_project(pid, owner=O))["items"] if i.get("ai_draft_id")][0]
    assert item["nature"] == "ai_generated" and item["evidence_ids"] == [eid]
    other = project()
    assert err(lambda: N.assistant_run(other, body, AIEngine(N.db, client=fake))).status_code == 422  # evidence from another project


def test_ai_budget_and_unapproved_states(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-not-used")
    monkeypatch.setenv("AI_LIVE_VALIDATION_AUTHORIZED", "true")  # mocked client only
    pid = project()
    eid = run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="news_article", ref_id="6b0000000000000000000001"), owner=O))["id"]
    fake = FakeClient(RAW)
    body = N.AssistantIn(task="draft_note", question="Budget check question", evidence_ids=[eid])
    _approve(daily=0.000001)
    e = err(lambda: N.assistant_run(pid, body, AIEngine(N.db, client=fake)))
    assert e.status_code == 409 and "budget" in e.detail.lower() and fake.calls == []
    run(lambda: DB.ai_settings.delete_many({}))
    e = err(lambda: N.assistant_run(pid, body, AIEngine(N.db, client=fake)))
    assert e.status_code == 409 and "approval" in e.detail.lower() and fake.calls == []


def _as(sandbox):
    from server import app
    from marketiq.auth.owner import require_owner
    from marketiq.core.db import use_sandbox

    async def fake():
        if sandbox:
            use_sandbox()
        return {"user_id": "u", "email": "e", "env": "preview", "sandbox": sandbox}
    app.dependency_overrides[require_owner] = fake
    return app


@pytest.mark.parametrize("method,path", [("post", "/api/filings/discover/eq:aapl.us"), ("post", "/api/filings/0000320193-26-000001/retrieve"),
                                         ("post", "/api/filings/0000320193-26-000001/index"), ("post", "/api/research/projects/6b0000000000000000000001/assistant"),
                                         ("get", "/api/research/assistant/status")])
def test_sandbox_blocked_from_external_and_ai(method, path):
    app = _as(True)
    try:
        r = getattr(TestClient(app), method)(path, **({"json": {"task": "summarize", "question": "x" * 10, "evidence_ids": ["a"]}} if "assistant" in path and method == "post" else {}))
        assert r.status_code == 403
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("path", ["/api/research/projects", "/api/research/outputs", "/api/supply/entities", "/api/filings?instrument_id=eq:aapl.us",
                                  "/api/research/templates"])
def test_phase6_endpoints_require_auth(path):
    from server import app
    assert TestClient(app).get(path).status_code == 401


def test_fact_citing_only_assumption_dropped():
    out = {"factual_findings": [{"statement": "x", "source_ids": ["E1"]}], "interpretation": [], "contradictory_evidence": []}
    v = N.validate_citations(out, ["E1"], {"E1": "owner_assumption"})
    assert out["factual_findings"] == [] and "not facts" in v["citation_warnings"][0]


def test_live_assistant_not_authorized_in_phase6():
    assert N.LIVE_AUTHORIZED is False
    from server import app
    from marketiq.auth.owner import require_true_owner
    app.dependency_overrides[require_true_owner] = lambda: {"sandbox": False}
    try:
        r = TestClient(app).post("/api/research/projects/6b0000000000000000000001/assistant", json={"task": "summarize", "question": "x" * 10, "evidence_ids": ["6b0000000000000000000001"]})
        assert r.status_code == 409 and "not authorized" in r.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def _ext(pid, cls="secondary", title="Src"):
    return run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="external", title=title, classification=cls), owner=O))["id"]


def test_fact_suspended_when_last_source_removed_or_reclassified():
    pid = project()
    e1, e2 = _ext(pid, title="A"), _ext(pid, title="B")
    f1 = run(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="Margin expanded", nature="fact", evidence_ids=[e1, e2]), owner=O))["id"]
    before = run(lambda: N.get_project(pid, owner=O))["project"]["updated_at"]
    assert run(lambda: N.delete_evidence(pid, e1, owner=O))["facts_suspended"] == 0  # another qualifying source remains
    r = run(lambda: N.update_evidence(pid, e2, N.EvidenceUpdate(stance="context", classification="unverified"), owner=O))
    assert r["facts_suspended"] == 1
    data = run(lambda: N.get_project(pid, owner=O))
    it = next(i for i in data["items"] if i["id"] == f1)
    assert it["nature"] == "evidence_review" and it["text"] == "Margin expanded" and "suspended" in it["review_reason"]
    assert any(a["action"] == "fact_suspended" for a in data["activity"]) and data["project"]["updated_at"] > before
    assert err(lambda: N.update_item(pid, f1, N.ItemIn(section="thesis", text="Margin expanded", nature="fact", evidence_ids=[e2]), owner=O)).status_code == 422
    e3 = _ext(pid, title="C")
    run(lambda: N.update_item(pid, f1, N.ItemIn(section="thesis", text="Margin expanded", nature="fact", evidence_ids=[e3]), owner=O))
    it = next(i for i in run(lambda: N.get_project(pid, owner=O))["items"] if i["id"] == f1)
    assert it["nature"] == "fact" and it["review_reason"] is None
    assert err(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="x", nature="evidence_review"), owner=O)).status_code == 422


def test_documented_relationship_and_quant_integrity_on_source_removal():
    a, b = ent("private_company", "Integrity A"), ent("private_company", "Integrity B")
    src = [S.SourceRef(ref_type="external", title="Annual report", classification="primary")]
    q = [S.Quant(metric="revenue_exposure", value=30.0, unit="%", denominator="A revenue", period="FY2025", basis="evidence", source_index=0)]
    rid = run(lambda: S.create_rel(S.RelationshipIn(source_id=a, target_id=b, type="supplier_to_customer", description="d", status="documented", sources=src, quantitative=q), owner=O))["id"]
    r = run(lambda: S.update_rel(rid, S.RelationshipIn(source_id=a, target_id=b, type="supplier_to_customer", description="d", status="documented", quantitative=q, remove_sources=[0]), owner=O))
    rel = run(lambda: S.get_rel(rid, owner=O))
    assert r["status"] == "evidence_review" and rel["sources"] == [] and rel["quantitative"][0]["needs_review"] and rel["quantitative"][0]["value"] == 30.0
    assert rel["history"][-1]["removed_sources"] == ["Annual report"]
    assert run(lambda: S.update_rel(rid, S.RelationshipIn(source_id=a, target_id=b, type="supplier_to_customer", description="d", status="documented"), owner=O))["status"] == "evidence_review"
    run(lambda: S.update_rel(rid, S.RelationshipIn(source_id=a, target_id=b, type="supplier_to_customer", description="d2", status="documented", sources=src), owner=O))
    assert run(lambda: S.get_rel(rid, owner=O))["status"] == "documented"


def test_entity_and_risk_editing_and_graph_source_filter():
    a = ent("private_company", "Edit A")
    b = ent("region", "Edit Region")
    assert err(lambda: S.update_entity(a, S.EntityIn(kind="private_company", name="Edit Region"), owner=O)).status_code == 409
    run(lambda: S.update_entity(a, S.EntityIn(kind="private_company", name="Edit A2", description="desc"), owner=O))
    run(lambda: S.create_rel(S.RelationshipIn(source_id=a, target_id=b, type="company_to_manufacturing_region", description="x"), owner=O))
    assert run(lambda: S.graph(a, source_class="primary", owner=O))["edges"] == []
    assert len(run(lambda: S.graph(a, owner=O))["edges"]) == 1
    rk = run(lambda: S.create_risk(S.RiskIn(entity_id=a, category="geographic_concentration", description="v1"), owner=O))["id"]
    run(lambda: S.update_risk(rk, S.RiskIn(entity_id=a, category="geographic_concentration", description="v2", assessment="owner view"), owner=O))
    assert run(lambda: S.entity_rels(a, owner=O))["risks"][0]["description"] == "v2"
    assert err(lambda: S.update_risk(rk, S.RiskIn(entity_id=b, category="geographic_concentration", description="v3"), owner=O)).status_code == 422


def test_suspended_relationship_propagates_to_research_and_markdown():
    a, b = ent("private_company", "Prop A"), ent("private_company", "Prop B")
    src = [S.SourceRef(ref_type="external", title="10-K note", classification="primary")]
    rel = dict(source_id=a, target_id=b, type="supplier_to_customer", description="d")
    rid = run(lambda: S.create_rel(S.RelationshipIn(**rel, status="documented", sources=src), owner=O))["id"]
    pid = project()
    ev = run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="supply_relation", ref_id=rid, classification="secondary"), owner=O))["id"]
    it = run(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="B depends on A", nature="fact", evidence_ids=[ev]), owner=O))["id"]
    run(lambda: S.update_rel(rid, S.RelationshipIn(**rel, status="documented", remove_sources=[0]), owner=O))
    # editing the suspended relationship without a qualifying source keeps it suspended
    assert run(lambda: S.update_rel(rid, S.RelationshipIn(**rel, status="documented"), owner=O))["status"] == "evidence_review"
    data = run(lambda: N.get_project(pid, owner=O))
    assert data["evidence"][0]["classification"] == "unverified" and next(i for i in data["items"] if i["id"] == it)["nature"] == "evidence_review"
    out = run(lambda: N.create_output("company_note", pid, owner=O))["id"]
    assert "Records requiring evidence review" in run(lambda: _md(out)) and "B depends on A" in run(lambda: _md(out))


def test_archiving_documented_relationship_suspends_dependent_facts():
    a, b = ent("private_company", "Arch A"), ent("private_company", "Arch B")
    src = [S.SourceRef(ref_type="external", title="10-K note", classification="primary")]
    rid = run(lambda: S.create_rel(S.RelationshipIn(source_id=a, target_id=b, type="supplier_to_customer", description="d", status="documented", sources=src), owner=O))["id"]
    pid = project()
    ev = run(lambda: N.add_evidence(pid, N.EvidenceIn(ref_type="supply_relation", ref_id=rid, classification="secondary"), owner=O))["id"]
    it = run(lambda: N.add_item(pid, N.ItemIn(section="thesis", text="B buys from A", nature="fact", evidence_ids=[ev]), owner=O))["id"]
    run(lambda: S.review_rel(rid, archived=True, owner=O))
    data = run(lambda: N.get_project(pid, owner=O))
    assert data["evidence"][0]["classification"] == "unverified"
    assert next(i for i in data["items"] if i["id"] == it)["nature"] == "evidence_review"
