"""
Background Celery Tasks powered by Pandas & NumPy for heavy ETL & Reporting:
1. Bulk player analytics/CSV summary computations without blocking FastAPI event loop
2. Asynchronous Franchise Squad Audit report generation
"""

import json
import operator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.core.config import ROOT_DIR
from app.workers.celery_app import celery_app


@celery_app.task(bind=True, name="ipl.generate_franchise_audit_report")
def generate_franchise_audit_report(self, team_code: str, squad_players: List[Dict[str, Any]], team_meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    Aggregates franchise squad spending, strike rate efficiency, and balance metrics
    via Pandas + NumPy in the background worker queue.
    """
    df = pd.DataFrame(squad_players)
    if df.empty:
        summary = {
            "team_code": team_code,
            "team_name": team_meta.get("team_name"),
            "players_count": 0,
            "total_spent": 0.0,
            "avg_runs": 0.0,
            "total_wickets": 0,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    else:
        sold_arr = df["sold_price"].astype(float).to_numpy()
        runs_arr = df["runs"].astype(float).to_numpy()
        wkts_arr = df["wickets"].astype(float).to_numpy()
        role_counts = df["role"].value_counts().to_dict()

        summary = {
            "team_code": team_code,
            "team_name": team_meta.get("team_name"),
            "players_count": len(df),
            "total_spent": float(np.sum(sold_arr)),
            "max_signing_price": float(np.max(sold_arr)),
            "avg_signing_price": round(float(np.mean(sold_arr)), 2),
            "avg_runs": round(float(np.mean(runs_arr)), 2),
            "total_wickets": int(np.sum(wkts_arr)),
            "role_breakdown": {str(k): operator.index(v) for k, v in role_counts.items()},
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    export_dir = ROOT_DIR / "backend" / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    out_path = export_dir / f"{team_code.lower()}_audit.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return {"status": "completed", "report_path": str(out_path), "summary": summary}


@celery_app.task(bind=True, name="ipl.process_csv_analytics")
def process_csv_analytics(self, csv_file_path: str) -> Dict[str, Any]:
    """Processes uploaded IPL CSV telemetry with Pandas + NumPy."""
    path = Path(csv_file_path)
    if not path.exists():
        return {"status": "error", "message": f"File not found: {csv_file_path}"}

    df = pd.read_csv(path)
    return {
        "status": "completed",
        "rows_processed": len(df),
        "columns": list(df.columns),
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }
