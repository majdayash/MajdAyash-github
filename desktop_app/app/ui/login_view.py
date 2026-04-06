from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLineEdit,
    QPushButton,
    QLabel,
    QHBoxLayout,
    QMessageBox,
)

from app.models import UserCredentials
from app.services.auth_service import AuthService
from app.services.api_client import APIClientError
from app.state.session import session
from app.ui.widgets.async_worker import run_in_thread
from app.ui.widgets.loading_overlay import LoadingOverlay


class LoginView(QWidget):
    authenticated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.auth_service = AuthService()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Username")
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.Password)

        self.login_btn = QPushButton("Login")
        self.register_btn = QPushButton("Register")
        btns = QHBoxLayout()
        btns.addWidget(self.login_btn)
        btns.addWidget(self.register_btn)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: red;")

        layout.addWidget(QLabel("Authenticate"))
        layout.addWidget(self.email_input)
        layout.addWidget(self.password_input)
        layout.addLayout(btns)
        layout.addWidget(self.status_label)
        layout.addStretch()
        self.setLayout(layout)

        self.login_btn.clicked.connect(self.on_login)
        self.register_btn.clicked.connect(self.on_register)

        self.overlay = LoadingOverlay(self)

    def _start_loading(self, message: str):
        self.overlay.layout().itemAt(0).widget().setText(message)
        self.overlay.show()
        self.overlay.raise_()

    def _stop_loading(self):
        self.overlay.hide()

    def _handle_auth(self, fn, success_message: str):
        creds = UserCredentials(
            email=self.email_input.text().strip(),
            password=self.password_input.text().strip(),
        )
        if not creds.email or not creds.password:
            self.status_label.setText("Email and password are required.")
            return

        self._start_loading(success_message)

        def on_success(tokens):
            session.tokens = tokens
            self._stop_loading()
            self.status_label.setText("")
            QMessageBox.information(self, "Success", success_message)
            self.authenticated.emit()

        def on_error(exc: Exception):
            self._stop_loading()
            msg = str(exc)
            if isinstance(exc, APIClientError) and exc.detail:
                msg = f"{exc.status_code}: {exc.detail}"
            self.status_label.setText(msg)

        run_in_thread(fn, on_success, on_error, creds)

    def on_login(self):
        self._handle_auth(self.auth_service.login, "Logged in")

    def on_register(self):
        self._handle_auth(self.auth_service.register, "Registered and logged in")
