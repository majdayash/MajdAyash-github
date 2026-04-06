from datetime import datetime
from typing import List, Optional

from app.models import AnalyticsSummary, RatePoint
from app.services.api_client import APIClient


class AnalyticsService:
    def __init__(self, client: Optional[APIClient] = None):
        self.client = client or APIClient()

    def get_rates(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        interval: Optional[str] = None,
        direction: str = "USD_TO_LBP",
    ) -> List[RatePoint]:
        """Fetch time-series rates via backend /graph endpoint."""
        params = {}
        if start_date and end_date:
            hours = max(1, int((end_date - start_date).total_seconds() // 3600))
            params["range_hours"] = hours
        else:
            params["range_hours"] = 72
        if interval:
            params["bucket"] = "day" if interval == "day" else "hour"
        params["direction"] = direction

        data = self.client.get("/graph", params=params)
        points: List[RatePoint] = []
        for item in data:
            ts_raw = item.get("bucket_start") or item.get("timestamp") or item.get("time")
            rate_raw = (
                item.get("avg_rate")
                or item.get("value")
                or item.get("rate")
                or item.get("bucket_avg")
                or item.get("avg")
            )
            if not ts_raw or rate_raw is None:
                continue
            try:
                ts = datetime.fromisoformat(ts_raw)
                val = float(rate_raw)
                points.append(RatePoint(timestamp=ts, value=val))
            except Exception:
                continue
        return points

    def get_summary(self) -> AnalyticsSummary:
        # Use /exchange/analytics compatibility endpoint (last 72h by default).
        data = self.client.get("/exchange/analytics")
        return AnalyticsSummary(
            total_transactions=int(data.get("total_transactions", 0)),
            total_volume=float(data.get("total_volume", 0)),
            average_rate=float(data.get("average_rate", 0) or data.get("avg_rate", 0)),
        )
