from dataclasses import dataclass
from datetime import datetime


@dataclass
class RatePoint:
    timestamp: datetime
    value: float


@dataclass
class AnalyticsSummary:
    total_transactions: int
    total_volume: float
    average_rate: float
