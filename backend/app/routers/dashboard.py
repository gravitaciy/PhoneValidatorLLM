from fastapi import APIRouter

from app.database import get_pool
from app.schemas import (
    DailyCount,
    DistributionItem,
    DistributionResponse,
    LeadsOverTimeResponse,
    ReasonDistributionItem,
    ReasonDistributionResponse,
)

router = APIRouter(prefix="/dashboard")


@router.get("/leads-over-time", response_model=LeadsOverTimeResponse)
async def leads_over_time() -> LeadsOverTimeResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT created_at::date AS day, COUNT(*) AS cnt
               FROM phone_validations
               GROUP BY day
               ORDER BY day"""
        )
    total = sum(r["cnt"] for r in rows)
    daily = [DailyCount(date=str(r["day"]), count=r["cnt"]) for r in rows]
    return LeadsOverTimeResponse(total=total, daily=daily)


@router.get("/status-distribution", response_model=DistributionResponse)
async def status_distribution() -> DistributionResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT status, COUNT(*) AS cnt
               FROM phone_validations
               WHERE status != 'pending'
               GROUP BY status"""
        )
    return _to_distribution(rows, "status")


@router.get("/success-stage-distribution", response_model=DistributionResponse)
async def success_stage_distribution() -> DistributionResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT stage, COUNT(*) AS cnt
               FROM phone_validations
               WHERE status = 'success'
               GROUP BY stage"""
        )
    return _to_distribution(rows, "stage")


@router.get("/fail-stage-distribution", response_model=DistributionResponse)
async def fail_stage_distribution() -> DistributionResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT stage, COUNT(*) AS cnt
               FROM phone_validations
               WHERE status IN ('failed', 'error')
               GROUP BY stage"""
        )
    return _to_distribution(rows, "stage")


@router.get("/fail-reason-distribution", response_model=ReasonDistributionResponse)
async def fail_reason_distribution() -> ReasonDistributionResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT r.id AS reason_id, r."desc" AS description, COUNT(*) AS cnt
               FROM phone_validations pv
               JOIN reasons r ON pv.fail_reason_id = r.id
               WHERE pv.status IN ('failed', 'error')
               GROUP BY r.id, r."desc"
               ORDER BY cnt DESC"""
        )
    total = sum(r["cnt"] for r in rows)
    items = [
        ReasonDistributionItem(
            reason_id=r["reason_id"],
            description=r["description"],
            total=r["cnt"],
            percentage=round(r["cnt"] / total * 100, 2) if total else 0,
        )
        for r in rows
    ]
    return ReasonDistributionResponse(items=items)


def _to_distribution(rows, label_field: str) -> DistributionResponse:
    total = sum(r["cnt"] for r in rows)
    items = [
        DistributionItem(
            label=r[label_field],
            total=r["cnt"],
            percentage=round(r["cnt"] / total * 100, 2) if total else 0,
        )
        for r in rows
    ]
    return DistributionResponse(items=items)
