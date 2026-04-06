from typing import Callable, Any
from PyQt5.QtCore import QObject, QRunnable, pyqtSignal, pyqtSlot, QThreadPool


class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(Exception)


class Worker(QRunnable):
    def __init__(self, fn: Callable, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @pyqtSlot()
    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(result)
        except Exception as exc:  # noqa: BLE001
            self.signals.error.emit(exc)


thread_pool = QThreadPool.globalInstance()


def run_in_thread(fn: Callable, on_success: Callable[[Any], None], on_error: Callable[[Exception], None], *args, **kwargs):
    worker = Worker(fn, *args, **kwargs)
    worker.signals.finished.connect(on_success)
    worker.signals.error.connect(on_error)
    thread_pool.start(worker)
