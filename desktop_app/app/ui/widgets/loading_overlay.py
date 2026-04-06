from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt


class LoadingOverlay(QWidget):
    def __init__(self, parent=None, message: str = "Loading..."):
        super().__init__(parent)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: rgba(0,0,0,0.35);")
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)
        label = QLabel(message)
        label.setStyleSheet("color: white; font-size: 16px;")
        layout.addWidget(label)
        self.setLayout(layout)
        self.hide()

    def resizeEvent(self, event):
        if self.parent():
            self.resize(self.parent().size())
        super().resizeEvent(event)
