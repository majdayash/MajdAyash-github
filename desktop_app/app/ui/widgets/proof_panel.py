from datetime import datetime
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtWidgets import QWidget, QLabel, QHBoxLayout


FULL_NAME = "Majd Ayash"  # static for now


class ProofPanel(QWidget):
    """Reusable panel showing name, current time, and active screen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._screen_name = "Loading..."
        self._build_ui()
        self._start_timer()

    def _build_ui(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(12)

        self.name_label = QLabel(f"Name: {FULL_NAME}")
        self.time_label = QLabel("")
        self.screen_label = QLabel(f"Screen: {self._screen_name}")

        for lbl in (self.name_label, self.time_label, self.screen_label):
            lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            layout.addWidget(lbl)

        layout.addStretch()
        self.setLayout(layout)

    def _start_timer(self):
        timer = QTimer(self)
        timer.timeout.connect(self._update_time)
        timer.start(1000)
        self._update_time()

    def _update_time(self):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.time_label.setText(f"Time: {now}")

    def set_screen_name(self, name: str):
        self._screen_name = name
        self.screen_label.setText(f"Screen: {name}")
