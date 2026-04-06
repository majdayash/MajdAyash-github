from datetime import datetime
from typing import List, Optional

import pandas as pd

from app.models import Transaction
from app.services.api_client import APIClient


class TransactionService:
    def __init__(self, client: Optional[APIClient] = None):
        self.client = client or APIClient()

    def list_transactions(self) -> List[Transaction]:
        data = self.client.get("/transactions")
        results = []
        for item in data:
            results.append(
                Transaction(
                    id=item["id"],
                    amount=float(item["amount"]),
                    direction=item.get("direction", ""),
                    created_at=datetime.fromisoformat(item["created_at"]),
                )
            )
        return results

    def create_transaction(self, usd_amount: float, lbp_amount: float, usd_to_lbp: bool) -> Transaction:
        payload = {
            "usd_amount": usd_amount,
            "lbp_amount": lbp_amount,
            "usd_to_lbp": usd_to_lbp,
        }
        item = self.client.post("/transactions", json=payload)
        return Transaction(
            id=item["id"],
            amount=float(item["usd_amount"] if usd_to_lbp else item["lbp_amount"]),
            direction="USD_LBP" if usd_to_lbp else "LBP_USD",
            created_at=datetime.fromisoformat(item["added_date"]),
        )

    def export_csv(self, path: str) -> None:
        """Download CSV from backend and save to path."""
        # backend provides /export/transactions and /transaction/export.csv
        content = self.client.get("/export/transactions")
        if not content:
            raise ValueError("Empty export response")
        # If response is bytes, write directly; if dict/list (unexpected) convert via pandas.
        if isinstance(content, (bytes, bytearray)):
            with open(path, "wb") as f:
                f.write(content)
        else:
            # fallback: attempt to convert JSON list to CSV
            df = pd.DataFrame(content)
            df.to_csv(path, index=False)
