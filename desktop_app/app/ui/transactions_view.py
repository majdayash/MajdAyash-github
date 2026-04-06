from pathlib import Path
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QMessageBox,
    QFileDialog,
    QLabel,
    QStackedWidget,
    QComboBox,
)
from PyQt5.QtCore import Qt

from app.services.transaction_service import TransactionService
from app.services.api_client import APIClientError, TokenExpiredError, APIClient
from app.state.session import session
from app.utils import token_storage
from app.ui.widgets.async_worker import run_in_thread
from app.ui.widgets.loading_overlay import LoadingOverlay


class TransactionsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = TransactionService()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()

        form = QHBoxLayout()
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Amount")
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(["USD→LBP", "LBP→USD"])
        self.create_btn = QPushButton("Create")
        form.addWidget(self.amount_input)
        form.addWidget(self.direction_combo)
        form.addWidget(self.create_btn)

        controls = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh")
        self.export_btn = QPushButton("Export CSV")
        controls.addWidget(self.refresh_btn)
        controls.addWidget(self.export_btn)
        controls.addStretch()

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Amount", "Direction", "Created At"])

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: red;")

        layout.addLayout(form)
        layout.addLayout(controls)
        layout.addWidget(self.table)
        layout.addWidget(self.error_label)
        self.setLayout(layout)

        self.overlay = LoadingOverlay(self)
        self.create_btn.clicked.connect(self.create_tx)
        self.refresh_btn.clicked.connect(self.load_transactions)
        self.export_btn.clicked.connect(self.export_csv)

    def showEvent(self, event):
        super().showEvent(event)
        self.load_transactions()

    def _handle_error(self, exc: Exception):
        msg = str(exc)
        if isinstance(exc, TokenExpiredError):
            token_storage.clear_tokens()
            session.tokens = None
            QMessageBox.warning(self, "Session expired", "Please login again.")
            parent = self.parent()
            if isinstance(parent, QStackedWidget):
                parent.setCurrentIndex(0)
            return
        if isinstance(exc, APIClientError):
            msg = f"{exc.status_code}: {exc.detail}"
        self.error_label.setText(msg)
        QMessageBox.critical(self, "Error", msg)

    def load_transactions(self):
        self.overlay.show()
        self.error_label.setText("")

        def on_success(items):
            self.overlay.hide()
            self._populate_table(items)

        run_in_thread(self.service.list_transactions, on_success, self._handle_error)

    def _populate_table(self, transactions):
        self.table.setRowCount(len(transactions))
        for row, tx in enumerate(transactions):
            self.table.setItem(row, 0, QTableWidgetItem(f"{tx.amount:.2f}"))
            self.table.setItem(row, 1, QTableWidgetItem(tx.direction))
            self.table.setItem(row, 2, QTableWidgetItem(tx.created_at.isoformat()))
        self.table.resizeColumnsToContents()
        self.current_transactions = transactions

    def _create_tx_payload(self, amount: float, direction: str):
        """Fetch live rate and create realistic payload to avoid outlier rejection."""
        api = APIClient()
        rate_resp = api.get("/exchangeRate")
        usd_to_lbp_rate = float(rate_resp.get("usd_to_lbp") or 0)
        lbp_to_usd_rate = float(rate_resp.get("lbp_to_usd") or 0)

        if direction == "USD_LBP":
            usd_amount = amount
            lbp_amount = usd_amount * usd_to_lbp_rate if usd_to_lbp_rate else usd_amount
            usd_to_lbp = True
        else:
            lbp_amount = amount
            usd_amount = lbp_amount * lbp_to_usd_rate if lbp_to_usd_rate else lbp_amount
            usd_to_lbp = False

        return self.service.create_transaction(usd_amount, lbp_amount, usd_to_lbp)

    def create_tx(self):
        try:
            amount = float(self.amount_input.text())
        except ValueError:
            self._handle_error(ValueError("Amount must be numeric"))
            return
        if amount <= 0:
            self._handle_error(ValueError("Amount must be positive"))
            return
        direction = "USD_LBP" if self.direction_combo.currentText() == "USD→LBP" else "LBP_USD"

        self.overlay.show()

        def on_success(tx):
            self.overlay.hide()
            QMessageBox.information(self, "Created", f"Transaction #{tx.id} created")
            self.amount_input.clear()
            self.load_transactions()

        run_in_thread(
            self._create_tx_payload,
            on_success,
            self._handle_error,
            amount,
            direction,
        )

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save CSV", str(Path.home() / "transactions.csv"), "CSV Files (*.csv)"
        )
        if not path:
            return
        try:
            self.service.export_csv(path)
            QMessageBox.information(self, "Exported", f"Saved to {path}")
        except Exception as exc:  # noqa: BLE001
            self._handle_error(exc)
