"""Analytics (Pandas + NumPy + Binary Heap) and Celery Background Job Endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import TokenUser, require_roles
from app.db.session import get_db
from app.services.analytics_service import get_analytics_overview, get_top_value_picks
from app.services.team_service import get_team_dossier
from app.workers.tasks import generate_franchise_audit_report

router = APIRouter(prefix="/analytics", tags=["Analytics & Background Jobs"])


@router.get("/overview")
async def analytics_overview(db: AsyncSession = Depends(get_db)):
    return await get_analytics_overview(db)


@router.get("/top-value")
async def top_value_picks(
    k: int = Query(10, ge=1, le=50),
    max_budget: Optional[float] = Query(None, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """O(n log k) Binary Min-Heap Top-K Value Steals recommender."""
    items = await get_top_value_picks(db, k=k, max_budget=max_budget)
    return {
        "algorithm": "Value-Per-Crore Auction Ranking",
        "items": items,
    }


@router.post("/jobs/audit/{team_code}")
async def trigger_franchise_audit_job(
    team_code: str,
    _user: TokenUser = Depends(require_roles("admin", "auctioneer", "franchise")),
    db: AsyncSession = Depends(get_db),
):
    dossier = await get_team_dossier(db, team_code)
    if not dossier:
        raise HTTPException(status_code=404, detail="Franchise not found")

    combined = dossier["retained_players"] + dossier["auction_picked_players"]
    try:
        task = generate_franchise_audit_report.delay(
            team_code.upper(),
            combined,
            dossier["team"],
        )
        return {"task_id": task.id, "status": "queued", "message": "Franchise squad audit report queued"}
    except Exception:
        # Execute directly in-process if Redis/Celery worker isn't running locally
        result = generate_franchise_audit_report(team_code.upper(), combined, dossier["team"])
        return {"task_id": "inline-sync", "status": "completed", "message": "Squad audit report generated", "result": result}
