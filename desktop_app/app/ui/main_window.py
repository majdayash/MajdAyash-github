from PyQt5.QtWidgets import (
    QMainWindow,
    QWidget,
    QStackedWidget,
    QVBoxLayout,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
)

from app.state.session import session
from app.utils import token_storage
from app.ui.login_view import LoginView
from app.ui.dashboard_view import DashboardView
from app.ui.graph_view import GraphView
from app.ui.transactions_view import TransactionsView
from app.ui.widgets.proof_panel import ProofPanel
from app.services.auth_service import AuthService
from app.services.api_client import APIClientError


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EECE430L Desktop Client")
        self.auth_service = AuthService()
        self._build_ui()
        self._attach_events()
        self._boot()

    def _build_ui(self):
        container = QWidget()
        layout = QHBoxLayout()

        self.proof_panel = ProofPanel()

        sidebar = QVBoxLayout()
        sidebar.addWidget(self.proof_panel)
        self.dashboard_btn = QPushButton("Dashboard")
        self.graph_btn = QPushButton("Graph")
        self.tx_btn = QPushButton("Transactions")
        self.logout_btn = QPushButton("Logout")
        for btn in (self.dashboard_btn, self.graph_btn, self.tx_btn, self.logout_btn):
            btn.setMinimumHeight(40)
            sidebar.addWidget(btn)
        sidebar.addStretch()

        self.stack = QStackedWidget()
        self.login_view = LoginView()
        self.dashboard_view = DashboardView()
        self.graph_view = GraphView()
        self.tx_view = TransactionsView()

        self.stack.addWidget(self.login_view)  # 0
        self.stack.addWidget(self.dashboard_view)  # 1
        self.stack.addWidget(self.graph_view)  # 2
        self.stack.addWidget(self.tx_view)  # 3

        layout.addLayout(sidebar, 1)
        layout.addWidget(self.stack, 4)
        container.setLayout(layout)
        self.setCentralWidget(container)

    def _attach_events(self):
        self.login_view.authenticated.connect(self._on_authenticated)
        self.dashboard_btn.clicked.connect(lambda: self._switch(1))
        self.graph_btn.clicked.connect(lambda: self._switch(2))
        self.tx_btn.clicked.connect(lambda: self._switch(3))
        self.logout_btn.clicked.connect(self._logout)

    def _boot(self):
        tokens = token_storage.load_tokens()
        if tokens:
            session.tokens = tokens
            self._switch(1)
        else:
            self._switch(0)

    def _switch(self, index: int):
        # guard unauthenticated
        if index > 0 and not session.is_authenticated:
            QMessageBox.warning(self, "Auth", "Please login first.")
            self.stack.setCurrentIndex(0)
            return
        self.stack.setCurrentIndex(index)
        self._update_proof_panel(index)

    def _on_authenticated(self):
        self._switch(1)

    def _logout(self):
        try:
            self.auth_service.logout()
        except APIClientError as exc:
            QMessageBox.warning(self, "Logout", f"{exc.status_code}: {exc.detail}")
        finally:
            session.tokens = None
            token_storage.clear_tokens()
            self._switch(0)

    def _update_proof_panel(self, index: int):
        names = {0: "Login", 1: "Dashboard", 2: "Graph", 3: "Transactions"}
        self.proof_panel.set_screen_name(names.get(index, "Unknown"))
