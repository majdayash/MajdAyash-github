from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHBoxLayout,
    QMessageBox,
    QDateEdit,
    QGridLayout,
    QFrame,
)
from PyQt5.QtCore import Qt

from app.services.analytics_service import AnalyticsService
from app.services.api_client import APIClientError, TokenExpiredError
from app.state.session import session
from app.utils import token_storage
from PyQt5.QtWidgets import QStackedWidget
from app.ui.widgets.async_worker import run_in_thread
from app.ui.widgets.loading_overlay import LoadingOverlay


class DashboardView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = AnalyticsService()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        header_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh")
        header_layout.addWidget(QLabel("Dashboard"))
        header_layout.addStretch()
        header_layout.addWidget(self.refresh_btn)
        layout.addLayout(header_layout)

        # Date range controls
        range_layout = QHBoxLayout()
        self.start_date = QDateEdit(calendarPopup=True)
        self.end_date = QDateEdit(calendarPopup=True)
        today = self.start_date.date().currentDate()
        self.start_date.setDate(today.addDays(-7))
        self.end_date.setDate(today)
        range_layout.addWidget(QLabel("Start"))
        range_layout.addWidget(self.start_date)
        range_layout.addWidget(QLabel("End"))
        range_layout.addWidget(self.end_date)
        range_layout.addStretch()
        layout.addLayout(range_layout)

        # Cards grid
        cards = QGridLayout()
        self.usd_lbp_label = self._card("USD → LBP")
        self.lbp_usd_label = self._card("LBP → USD")
        self.min_label = self._card("Min")
        self.max_label = self._card("Max")
        self.avg_label = self._card("Average")
        self.change_label = self._card("% Change")

        cards.addWidget(self.usd_lbp_label, 0, 0)
        cards.addWidget(self.lbp_usd_label, 0, 1)
        cards.addWidget(self.min_label, 1, 0)
        cards.addWidget(self.max_label, 1, 1)
        cards.addWidget(self.avg_label, 2, 0)
        cards.addWidget(self.change_label, 2, 1)

        layout.addLayout(cards)

        # Table of points
        self.rates_table = QTableWidget(0, 2)
        self.rates_table.setHorizontalHeaderLabels(["Timestamp", "Value"])
        layout.addWidget(self.rates_table)
        self.setLayout(layout)

        self.refresh_btn.clicked.connect(self.load_data)
        self.overlay = LoadingOverlay(self)

    def _card(self, title: str) -> QFrame:
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout()
        v.addWidget(QLabel(title))
        value_lbl = QLabel("-")
        value_lbl.setStyleSheet("font-size:18px; font-weight:bold;")
        v.addWidget(value_lbl)
        frame.setLayout(v)
        return frame

    def showEvent(self, event):
        super().showEvent(event)
        self.load_data()

    def load_data(self):
        self.overlay.show()

        def on_success(result):
            self.overlay.hide()
            rates = result
            self._update_cards(rates)
            self._update_table(rates)

        def on_error(exc: Exception):
            self.overlay.hide()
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
            QMessageBox.critical(self, "Error", msg)

        run_in_thread(self._fetch_all, on_success, on_error)

    def _fetch_all(self):
        start_dt = datetime.combine(self.start_date.date().toPyDate(), datetime.min.time())
        end_dt = datetime.combine(self.end_date.date().toPyDate(), datetime.max.time())
        rates = self.service.get_rates(start_dt, end_dt, interval="hour")
        return rates

    def _update_cards(self, rates):
        if not rates:
            for lbl in [self.usd_lbp_label, self.lbp_usd_label, self.min_label, self.max_label, self.avg_label, self.change_label]:
                lbl.layout().itemAt(1).widget().setText("-")
            return
        latest = rates[-1].value
        usd_lbp = f"{latest:,.2f}"
        lbp_usd = f"{1/latest:,.6f}" if latest else "-"
        values = [r.value for r in rates]
        min_v = min(values)
        max_v = max(values)
        avg_v = sum(values) / len(values)
        change = ((values[-1] - values[0]) / values[0] * 100) if len(values) > 1 and values[0] else 0
        mapping = {
            self.usd_lbp_label: usd_lbp,
            self.lbp_usd_label: lbp_usd,
            self.min_label: f"{min_v:,.2f}",
            self.max_label: f"{max_v:,.2f}",
            self.avg_label: f"{avg_v:,.2f}",
            self.change_label: f"{change:+.2f}%",
        }
        for frame, text in mapping.items():
            frame.layout().itemAt(1).widget().setText(text)

    def _update_table(self, rates):
        self.rates_table.setRowCount(len(rates))
        for row, rp in enumerate(rates):
            self.rates_table.setItem(row, 0, QTableWidgetItem(rp.timestamp.isoformat()))
            self.rates_table.setItem(row, 1, QTableWidgetItem(f"{rp.value:.4f}"))
        self.rates_table.resizeColumnsToContents()
