"""Phase 6 Supply Chain Intelligence: research entities, evidence-backed directional relationships, risks, bounded graph (owner-only)."""
import re
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from marketiq.api.routers.notebook import EvidenceIn, _check_class, _missing, build_reference, oid
from marketiq.api.routers.research import _j, resolve
from marketiq.auth.owner import require_owner
from marketiq.core.db import db
from marketiq.core.models import utcnow

router = APIRouter()

KINDS = Literal["listed_company", "private_company", "industry", "commodity", "region", "infrastructure", "product"]
REL_TYPES = Literal["supplier_to_customer", "customer_of_supplier", "manufacturer_to_product", "company_to_manufacturing_region",
                    "company_to_commodity_input", "company_to_infrastructure", "company_to_industry_exposure", "distributor_to_manufacturer",
                    "commercial_partnership", "other_dependency"]
STATUS = Literal["documented", "hypothesis", "unverified", "historical", "contradicted", "evidence_review"]
METRICS = Literal["revenue_exposure", "customer_concentration", "procurement_exposure", "geographic_revenue_exposure", "production_concentration"]
SOURCE_REFS = ("news_article", "news_event", "filing", "filing_excerpt", "statement", "external")
MAX_NODES = 40


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\b(inc|corp|corporation|co|ltd|plc|llc|sa|ag|nv|holdings?)\b\.?", "", name.lower())).strip()


class EntityIn(BaseModel):
    kind: KINDS
    name: str = Field(min_length=1, max_length=200)
    instrument_id: Optional[str] = Field(None, max_length=60)
    description: str = Field("", max_length=4000)
    aliases: list[str] = Field(default_factory=list, max_length=20)
    linked_series: list[str] = Field(default_factory=list, max_length=20)
    confirm_distinct: bool = False


async def _validate_entity(body: EntityIn, eid: Optional[str] = None) -> dict:
    if body.kind == "listed_company":
        if not body.instrument_id:
            raise HTTPException(422, "Listed companies must be linked to an existing instrument (use Asset Explorer search)")
        await resolve(body.instrument_id)
        dup = await db.sc_entities.find_one({"instrument_id": body.instrument_id, "deleted_at": None, "_id": {"$ne": oid(eid) if eid else None}})
        if dup:
            raise HTTPException(409, f"Entity already exists for {body.instrument_id}: {dup['name']} ({dup['_id']})")
    elif body.instrument_id:
        raise HTTPException(422, "Only listed companies carry an instrument identity")
    for s in body.linked_series:
        if not (s.startswith("econ:") and await db.econ_series.find_one({"_id": s[5:]})):
            await resolve(s)
    n = norm(body.name)
    if not body.confirm_distinct:
        same = await db.sc_entities.find_one({"norm": n, "deleted_at": None, "_id": {"$ne": oid(eid) if eid else None}})
        if same:
            raise HTTPException(409, f"Possible duplicate of existing {same['kind']} '{same['name']}' ({same['_id']}). Reuse it, or confirm this is a distinct entity.")
    d = body.model_dump(exclude={"confirm_distinct"})
    return {**d, "norm": n}


@router.get("/supply/entities")
async def entities(q: str = "", kind: str = "", owner: dict = Depends(require_owner)):
    f: dict = {"deleted_at": None, **({"kind": kind} if kind else {})}
    if q:
        rx = {"$regex": re.escape(q[:80]), "$options": "i"}
        f["$or"] = [{"name": rx}, {"aliases": rx}, {"instrument_id": rx}]
    return {"items": _j(await db.sc_entities.find(f).sort("name", 1).to_list(200))}


@router.post("/supply/entities")
async def create_entity(body: EntityIn, owner: dict = Depends(require_owner)):
    d = await _validate_entity(body)
    now = utcnow()
    r = await db.sc_entities.insert_one({**d, "created_at": now, "updated_at": now, "deleted_at": None})
    return {"id": str(r.inserted_id)}


@router.put("/supply/entities/{eid}")
async def update_entity(eid: str, body: EntityIn, owner: dict = Depends(require_owner)):
    await db.sc_entities.find_one({"_id": oid(eid), "deleted_at": None}) or _missing("Entity not found")
    d = await _validate_entity(body, eid)
    await db.sc_entities.update_one({"_id": oid(eid)}, {"$set": {**d, "updated_at": utcnow()}})
    await db.sc_relationships.update_many({"source_id": eid}, {"$set": {"source_name": body.name}})
    await db.sc_relationships.update_many({"target_id": eid}, {"$set": {"target_name": body.name}})
    return {"ok": True}


class SourceRef(EvidenceIn):
    pass


class Quant(BaseModel):
    metric: METRICS
    value: float
    unit: str = Field(min_length=1, max_length=40)
    denominator: str = Field(min_length=1, max_length=200)
    period: str = Field(min_length=1, max_length=40)
    basis: Literal["evidence", "owner_assumption"]
    source_index: Optional[int] = Field(None, ge=0)


class RelationshipIn(BaseModel):
    source_id: str
    target_id: str
    type: REL_TYPES
    description: str = Field(min_length=1, max_length=4000)
    effective_date: Optional[str] = Field(None, max_length=20)
    status: STATUS = "unverified"
    notes: str = Field("", max_length=4000)
    sources: list[SourceRef] = Field(default_factory=list, max_length=20)
    quantitative: list[Quant] = Field(default_factory=list, max_length=10)
    remove_sources: list[int] = Field(default_factory=list, max_length=20)


async def _sources(refs: list[SourceRef]) -> list[dict]:
    out = []
    for b in refs:
        if b.ref_type not in SOURCE_REFS:
            raise HTTPException(422, f"{b.ref_type} cannot support a relationship; cite filings, news or external sources")
        ref = await build_reference(b)
        default = ref.pop("default_class")
        cls = b.classification or default
        _check_class(ref["ref_type"], cls)
        out.append({**ref, "classification": cls, "owner_note": b.owner_note})
    return out


async def _validate_rel(body: RelationshipIn, existing: Optional[list] = None) -> dict:
    if body.status == "evidence_review":
        raise HTTPException(422, "Evidence-review status is set automatically when a documented relationship loses its qualifying sources")
    if body.source_id == body.target_id:
        raise HTTPException(422, "A relationship needs two different entities")
    ents = {str(e["_id"]): e for e in await db.sc_entities.find({"_id": {"$in": [oid(body.source_id), oid(body.target_id)]}, "deleted_at": None}).to_list(2)}
    if len(ents) != 2:
        raise HTTPException(404, "Both entities must exist")
    srcs = (existing or []) + await _sources(body.sources)
    if body.status == "documented" and not any(s["classification"] in ("primary", "secondary") for s in srcs):
        raise HTTPException(422, "A documented relationship needs at least one primary or secondary source")
    q = []
    for x in body.quantitative:
        if x.basis == "evidence" and (x.source_index is None or x.source_index >= len(srcs) or srcs[x.source_index]["classification"] not in ("primary", "secondary")):
            raise HTTPException(422, f"{x.metric}: evidence-based figures must reference one of this relationship's primary/secondary sources")
        q.append({**x.model_dump(), "label": "Owner assumption" if x.basis == "owner_assumption" else "From cited source"})
    return {"source_id": body.source_id, "target_id": body.target_id, "source_name": ents[body.source_id]["name"], "target_name": ents[body.target_id]["name"],
            "source_kind": ents[body.source_id]["kind"], "target_kind": ents[body.target_id]["kind"], "type": body.type, "direction": "source_to_target",
            "description": body.description, "effective_date": body.effective_date, "status": body.status, "notes": body.notes, "sources": srcs, "quantitative": q}


@router.post("/supply/relationships")
async def create_rel(body: RelationshipIn, owner: dict = Depends(require_owner)):
    d = await _validate_rel(body)
    now = utcnow()
    r = await db.sc_relationships.insert_one({**d, "created_at": now, "updated_at": now, "last_reviewed_at": now, "archived": False, "deleted_at": None})
    return {"id": str(r.inserted_id)}


async def rel_or_404(rid: str) -> dict:
    return await db.sc_relationships.find_one({"_id": oid(rid), "deleted_at": None}) or _missing("Relationship not found")


@router.put("/supply/relationships/{rid}")
async def update_rel(rid: str, body: RelationshipIn, owner: dict = Depends(require_owner)):
    prev = await rel_or_404(rid)
    removed = set(i for i in body.remove_sources if 0 <= i < len(prev["sources"]))
    kept = [s for n, s in enumerate(prev["sources"]) if n not in removed]  # snapshots of remaining sources are preserved untouched
    shift = lambda i: i - sum(1 for r in removed if r < i)  # noqa: E731
    orphans, quant = [], []
    for x in body.quantitative:
        if x.basis == "evidence" and x.source_index in removed:
            orphans.append({**x.model_dump(), "source_index": None, "needs_review": True, "label": "Cited source removed - requires review"})
        else:
            quant.append(x.model_copy(update={"source_index": shift(x.source_index)}) if x.source_index is not None else x)
    new_ok = any((b.classification or "secondary") in ("primary", "secondary") and b.ref_type != "news_event" for b in body.sources)
    auto_review = (body.status == "documented" and (removed or prev["status"] == "evidence_review")
                   and not any(s["classification"] in ("primary", "secondary") for s in kept) and not new_ok)
    check = body.model_copy(update={"quantitative": quant, "sources": body.sources, "status": "unverified" if auto_review else body.status})
    d = await _validate_rel(check, kept)
    d["quantitative"] += orphans + [q for q in prev["quantitative"] if q.get("needs_review")]  # never silently discarded
    if auto_review:
        d.update(status="evidence_review", review_reason="Documented status suspended: its last primary/secondary source was removed. Attach a qualifying source and re-save as documented.")
    else:
        d["review_reason"] = None
    hist = {"at": utcnow(), "status": prev["status"], "description": prev["description"], "removed_sources": [prev["sources"][i]["title"] for i in sorted(removed)]}
    await db.sc_relationships.update_one({"_id": prev["_id"]}, {"$set": {**d, "updated_at": utcnow()}, "$push": {"history": hist}})
    if prev["status"] == "documented" and d["status"] != "documented":
        await _demote_research_evidence(rid, prev, "no longer documented")
    return {"ok": True, "status": d["status"]}


async def _demote_research_evidence(rid: str, rel: dict, why: str) -> None:
    """Research evidence citing the relationship as a secondary source no longer qualifies; dependent facts are revalidated."""
    from marketiq.api.routers.notebook import log, revalidate_facts
    for pid in await db.research_evidence.distinct("project_id", {"ref_type": "supply_relation", "ref_id": rid, "classification": "secondary", "deleted_at": None}):
        await db.research_evidence.update_many({"project_id": pid, "ref_type": "supply_relation", "ref_id": rid, "classification": "secondary"},
                                               {"$set": {"classification": "unverified", "updated_at": utcnow()}})
        await log(pid, "evidence_updated", f"Supply relationship {rel['source_name']} -> {rel['target_name']} {why}; evidence reclassified unverified")
        await revalidate_facts(pid, f"a cited supply-chain relationship is {why}")


@router.post("/supply/relationships/{rid}/review")
async def review_rel(rid: str, archived: bool = False, owner: dict = Depends(require_owner)):
    r = await rel_or_404(rid)
    await db.sc_relationships.update_one({"_id": r["_id"]}, {"$set": {"last_reviewed_at": utcnow(), "archived": archived}})
    if archived and not r.get("archived"):
        await _demote_research_evidence(rid, r, "archived")
    return {"ok": True}


@router.get("/supply/relationships/{rid}")
async def get_rel(rid: str, owner: dict = Depends(require_owner)):
    return _j(await rel_or_404(rid))


def _filter(status: str, type: str, source_class: str, archived: bool) -> dict:
    f: dict = {"deleted_at": None, **({} if archived else {"archived": False})}
    if status:
        f["status"] = status
    if type:
        f["type"] = type
    if source_class:
        f["sources.classification"] = source_class
    return f


@router.get("/supply/entities/{eid}/relationships")
async def entity_rels(eid: str, status: str = "", type: str = "", source_class: str = "", archived: bool = False, owner: dict = Depends(require_owner)):
    e = await db.sc_entities.find_one({"_id": oid(eid), "deleted_at": None}) or _missing("Entity not found")
    base = _filter(status, type, source_class, archived)
    down = await db.sc_relationships.find({**base, "source_id": eid}).to_list(300)
    up = await db.sc_relationships.find({**base, "target_id": eid}).to_list(300)
    group = lambda kinds: [r for r in down if r["target_kind"] in kinds]  # noqa: E731
    risks = await db.sc_risks.find({"$or": [{"entity_id": eid}, {"relationship_id": {"$in": [str(r["_id"]) for r in up + down]}}], "deleted_at": None}).to_list(200)
    return _j({"entity": e, "upstream": up, "downstream": down, "geographic": group({"region"}), "commodity": group({"commodity"}),
               "industry": group({"industry"}), "infrastructure": group({"infrastructure"}), "risks": risks,
               "note": "Relationships are research records. Documented status means a cited source supported it on its effective date; it may no longer be current."})


@router.get("/supply/graph/{eid}")
async def graph(eid: str, depth: int = 1, status: str = "", source_class: str = "", owner: dict = Depends(require_owner)):
    depth = 1 if depth < 2 else 2
    focal = await db.sc_entities.find_one({"_id": oid(eid), "deleted_at": None}) or _missing("Entity not found")
    base = _filter(status, "", source_class, False)
    nodes, edges, frontier = {eid: {"id": eid, "name": focal["name"], "kind": focal["kind"], "level": 0}}, {}, [eid]
    truncated = False
    for level in range(1, depth + 1):
        rels = await db.sc_relationships.find({**base, "$or": [{"source_id": {"$in": frontier}}, {"target_id": {"$in": frontier}}]}).to_list(500)
        nxt = []
        for r in rels:
            for nid, name, kind in ((r["source_id"], r["source_name"], r["source_kind"]), (r["target_id"], r["target_name"], r["target_kind"])):
                if nid not in nodes:
                    if len(nodes) >= MAX_NODES:
                        truncated = True
                        continue
                    nodes[nid] = {"id": nid, "name": name, "kind": kind, "level": level}
                    nxt.append(nid)
            if r["source_id"] in nodes and r["target_id"] in nodes:
                edges[str(r["_id"])] = {"id": str(r["_id"]), "source": r["source_id"], "target": r["target_id"], "type": r["type"], "status": r["status"],
                                        "indirect": level > 1, "sources": len(r["sources"])}
        frontier = nxt
    return {"focal": eid, "depth": depth, "nodes": list(nodes.values()), "edges": list(edges.values()), "truncated": truncated, "max_nodes": MAX_NODES,
            "note": "Second-level links are shown for context only; they do not establish direct commercial exposure to the focal entity."}


RISK_CATS = Literal["supplier_concentration", "customer_concentration", "geographic_concentration", "commodity_dependency", "manufacturing_bottleneck",
                    "infrastructure_constraint", "logistics_disruption", "regulatory_exposure", "demand_sensitivity"]


class RiskIn(BaseModel):
    entity_id: Optional[str] = None
    relationship_id: Optional[str] = None
    category: RISK_CATS
    description: str = Field(min_length=1, max_length=4000)
    mechanism: str = Field("", max_length=4000)
    assessment: str = Field("", max_length=4000)
    limitations: str = Field("", max_length=4000)
    relevant_date: Optional[str] = Field(None, max_length=20)
    sources: list[SourceRef] = Field(default_factory=list, max_length=20)


@router.post("/supply/risks")
async def create_risk(body: RiskIn, owner: dict = Depends(require_owner)):
    if bool(body.entity_id) == bool(body.relationship_id):
        raise HTTPException(422, "Attach the risk to exactly one entity or one relationship")
    if body.entity_id:
        await db.sc_entities.find_one({"_id": oid(body.entity_id), "deleted_at": None}) or _missing("Entity not found")
    else:
        await rel_or_404(body.relationship_id)
    d = {**body.model_dump(exclude={"sources"}), "sources": await _sources(body.sources), "label": "Owner assessment - no numerical risk score"}
    r = await db.sc_risks.insert_one({**d, "created_at": utcnow(), "deleted_at": None})
    return {"id": str(r.inserted_id)}


@router.put("/supply/risks/{rid}")
async def update_risk(rid: str, body: RiskIn, owner: dict = Depends(require_owner)):
    prev = await db.sc_risks.find_one({"_id": oid(rid), "deleted_at": None}) or _missing("Risk not found")
    if (body.entity_id or None) != prev.get("entity_id") or (body.relationship_id or None) != prev.get("relationship_id"):
        raise HTTPException(422, "A risk cannot be moved to another entity or relationship")
    d = {**body.model_dump(exclude={"sources"}), "sources": prev["sources"] + await _sources(body.sources), "updated_at": utcnow()}
    await db.sc_risks.update_one({"_id": prev["_id"]}, {"$set": d})
    return {"ok": True}


@router.delete("/supply/risks/{rid}")
async def delete_risk(rid: str, owner: dict = Depends(require_owner)):
    r = await db.sc_risks.update_one({"_id": oid(rid), "deleted_at": None}, {"$set": {"deleted_at": utcnow()}})
    if not r.matched_count:
        _missing("Risk not found")
    return {"ok": True}

