import matplotlib

# Use a non-blocking backend suitable for Qt5
matplotlib.use("Qt5Agg")
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from datetime import datetime, time
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QPushButton,
    QMessageBox,
    QLabel,
    QStackedWidget,
    QHBoxLayout,
    QDateEdit,
    QComboBox,
)
from PyQt5.QtCore import Qt

from app.services.analytics_service import AnalyticsService
from app.services.api_client import APIClientError, TokenExpiredError
from app.state.session import session
from app.utils import token_storage
from app.ui.widgets.async_worker import run_in_thread
from app.ui.widgets.loading_overlay import LoadingOverlay


class GraphView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = AnalyticsService()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()

        controls = QHBoxLayout()
        self.start_date = QDateEdit(calendarPopup=True)
        self.end_date = QDateEdit(calendarPopup=True)
        today = self.start_date.date().currentDate()
        self.start_date.setDate(today.addDays(-7))
        self.end_date.setDate(today)

        self.interval_combo = QComboBox()
        self.interval_combo.addItems(["day", "hour"])

        self.toggle_combo = QComboBox()
        self.toggle_combo.addItems(["USD → LBP", "LBP → USD"])

        self.refresh_btn = QPushButton("Refresh")

        controls.addWidget(QLabel("Start"))
        controls.addWidget(self.start_date)
        controls.addWidget(QLabel("End"))
        controls.addWidget(self.end_date)
        controls.addWidget(QLabel("Interval"))
        controls.addWidget(self.interval_combo)
        controls.addWidget(QLabel("Direction"))
        controls.addWidget(self.toggle_combo)
        controls.addStretch()
        controls.addWidget(self.refresh_btn)

        layout.addLayout(controls)

        self.figure = Figure(figsize=(5, 4))
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas)

        self.no_data_label = QLabel("No data for selected range")
        self.no_data_label.setAlignment(Qt.AlignCenter)
        self.no_data_label.hide()
        layout.addWidget(self.no_data_label)

        self.setLayout(layout)

        self.overlay = LoadingOverlay(self)
        self.refresh_btn.clicked.connect(self.load_chart)

    def showEvent(self, event):
        super().showEvent(event)
        self.load_chart()

    def load_chart(self):
        self.overlay.show()

        def on_success(points):
            self.overlay.hide()
            self._update_chart(points)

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

        run_in_thread(self._fetch_points, on_success, on_error)

    def _fetch_points(self):
        start_dt = datetime.combine(self.start_date.date().toPyDate(), time.min)
        end_dt = datetime.combine(self.end_date.date().toPyDate(), time.max)
        interval = self.interval_combo.currentText()
        direction = "USD_TO_LBP" if self.toggle_combo.currentText() == "USD → LBP" else "LBP_TO_USD"
        return self.service.get_rates(start_dt, end_dt, interval, direction)

    def _update_chart(self, points):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        if not points:
            self.canvas.draw()
            self.no_data_label.show()
            return

        self.no_data_label.hide()
        x = [p.timestamp for p in points]
        y = [p.value for p in points]
        if self.toggle_combo.currentText() == "LBP → USD":
            # Already requested LBP→USD direction; just label
            ax.set_ylabel("LBP → USD")
        else:
            ax.set_ylabel("USD → LBP")

        ax.plot(x, y, marker="o", linewidth=1.5)
        ax.set_xlabel("Time")
        ax.grid(True, linestyle="--", alpha=0.4)
        self.figure.autofmt_xdate()
        self.canvas.draw()
