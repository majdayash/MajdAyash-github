from dataclasses import dataclass
from datetime import datetime


@dataclass
class Transaction:
    id: int
    amount: float
    direction: str
    created_at: datetime
