"""Survey submission + admin analytics endpoints."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pymongo import DESCENDING

from ..auth import require_admin
from ..config import settings
from ..database import get_db
from ..schemas import ResponseIn, ResponseOut, StatsOut

router = APIRouter()


# ------------------------- Public submission -------------------------

@router.post("/api/responses", status_code=201)
async def submit_response(payload: ResponseIn):
    """User-facing endpoint. Validates with Pydantic and persists to Mongo."""
    doc = payload.model_dump()
    doc["created_at"] = datetime.now(timezone.utc)
    result = await get_db()[settings.RESPONSES_COLLECTION].insert_one(doc)
    return {"id": str(result.inserted_id), "ok": True}


# ------------------------- Public: list all responses for analysis -------------------------

@router.get("/api/public/responses", response_model=List[ResponseOut])
async def list_public_responses(
    limit: int = Query(5000, ge=1, le=10000),
):
    """Public unauthenticated endpoint to fetch all responses for the public analysis dashboard."""
    cursor = (
        get_db()[settings.RESPONSES_COLLECTION]
        .find()
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
    rows: list[dict] = []
    async for d in cursor:
        rows.append(
            {
                "id": str(d["_id"]),
                "name": d.get("name", "Anonymous"),
                "dept": d.get("dept", ""),
                "scores": d.get("scores", []),
                "retention": int(d.get("retention", 0)),
                "stop": d.get("stop", ""),
                "created_at": d.get("created_at", datetime.now(timezone.utc)),
            }
        )
    return rows



# ------------------------- Admin: list / filter / sort -------------------------

@router.get("/api/admin/responses", response_model=List[ResponseOut], dependencies=[Depends(require_admin)])
async def list_responses(
    name: Optional[str] = Query(None, description="Substring match on name (case-insensitive)"),
    dept: Optional[str] = Query(None, description="Substring match on department"),
    min_retention: Optional[int] = Query(None, ge=0, le=100),
    max_retention: Optional[int] = Query(None, ge=0, le=100),
    sort_by: str = Query("created_at", pattern="^(created_at|name|dept|retention)$"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(500, ge=1, le=5000),
    skip: int = Query(0, ge=0),
):
    """List responses with rich filtering — supports substring match on name/dept."""
    query: dict = {}
    if name:
        query["name"] = {"$regex": name, "$options": "i"}
    if dept:
        query["dept"] = {"$regex": dept, "$options": "i"}
    if min_retention is not None or max_retention is not None:
        retention_q: dict = {}
        if min_retention is not None:
            retention_q["$gte"] = min_retention
        if max_retention is not None:
            retention_q["$lte"] = max_retention
        query["retention"] = retention_q

    direction = DESCENDING if sort_dir == "desc" else 1
    cursor = (
        get_db()[settings.RESPONSES_COLLECTION]
        .find(query)
        .sort(sort_by, direction)
        .skip(skip)
        .limit(limit)
    )
    rows: list[dict] = []
    async for d in cursor:
        rows.append(
            {
                "id": str(d["_id"]),
                "name": d.get("name", "Anonymous"),
                "dept": d.get("dept", ""),
                "scores": d.get("scores", []),
                "retention": int(d.get("retention", 0)),
                "stop": d.get("stop", ""),
                "created_at": d.get("created_at", datetime.now(timezone.utc)),
            }
        )
    return rows


# ------------------------- Admin: aggregate stats -------------------------

@router.get("/api/admin/stats", response_model=StatsOut, dependencies=[Depends(require_admin)])
async def get_stats():
    coll = get_db()[settings.RESPONSES_COLLECTION]
    total = await coll.count_documents({})

    if total == 0:
        return StatsOut(
            total=0,
            avg_retention=0.0,
            per_capability_avg=[0.0] * 8,
            per_dept_counts={},
        )

    # Average retention. Treat missing/None as 0 so a stale schema doesn't crash the dashboard.
    pipeline_ret = [{"$group": {"_id": None, "avg": {"$avg": {"$ifNull": ["$retention", 0]}}}}]
    avg_retention = (await coll.aggregate(pipeline_ret).to_list(1))[0]["avg"] or 0.0

    # Per-capability average. Scores array is 8 long, ordered as the schema.
    caps_pipeline = [
        {"$project": {"s": {"$ifNull": ["$scores", []]}}},
        {"$unwind": {"path": "$s", "includeArrayIndex": "idx"}},
        {"$group": {"_id": "$idx", "avg": {"$avg": {"$ifNull": ["$s", 0]}}}},
        {"$sort": {"_id": 1}},
    ]
    per_cap: list[float] = [0.0] * 8
    async for d in coll.aggregate(caps_pipeline):
        per_cap[int(d["_id"])] = float(d["avg"] or 0.0)

    # Counts per department (top 50).
    per_dept: dict[str, int] = {}
    async for d in coll.aggregate([{"$group": {"_id": "$dept", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}, {"$limit": 50}]):
        if d["_id"]:
            per_dept[d["_id"]] = d["n"]

    return StatsOut(
        total=total,
        avg_retention=float(avg_retention),
        per_capability_avg=per_cap,
        per_dept_counts=per_dept,
    )


# ------------------------- Admin: list distinct departments (for filter dropdown) -------------------------

@router.get("/api/admin/departments", dependencies=[Depends(require_admin)])
async def list_departments():
    """Return the distinct department values currently in the database (used to populate the filter dropdown)."""
    coll = get_db()[settings.RESPONSES_COLLECTION]
    values: list[str] = []
    async for d in coll.aggregate(
        [
            {"$match": {"dept": {"$type": "string", "$ne": ""}}},
            {"$group": {"_id": "$dept", "n": {"$sum": 1}}},
            {"$sort": {"n": -1}},
        ]
    ):
        if d["_id"]:
            values.append(d["_id"])
    return values


# ------------------------- Admin: delete one -------------------------

@router.delete("/api/admin/responses/{response_id}", dependencies=[Depends(require_admin)])
async def delete_response(response_id: str):
    if not ObjectId.is_valid(response_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    result = await get_db()[settings.RESPONSES_COLLECTION].delete_one({"_id": ObjectId(response_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


# ------------------------- Admin: CSV export -------------------------

@router.get("/api/admin/export.csv", dependencies=[Depends(require_admin)])
async def export_csv():
    cursor = get_db()[settings.RESPONSES_COLLECTION].find().sort("created_at", DESCENDING)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "created_at", "name", "dept", "retention", "stop", "scores"])
    async for d in cursor:
        writer.writerow(
            [
                str(d["_id"]),
                d.get("created_at", "").isoformat() if hasattr(d.get("created_at", ""), "isoformat") else d.get("created_at", ""),
                d.get("name", ""),
                d.get("dept", ""),
                d.get("retention", ""),
                d.get("stop", ""),
                ",".join(str(x) for x in d.get("scores", [])),
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="commerce_responses.csv"'},
    )
