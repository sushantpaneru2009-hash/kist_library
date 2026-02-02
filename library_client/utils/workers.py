from PyQt6.QtCore import QObject, QRunnable, QThread, QThreadPool, pyqtSignal, pyqtSlot
import traceback
import sys


class WorkerSignals(QObject):
    finished = pyqtSignal()
    error = pyqtSignal(object)  # emits exception or error info
    result = pyqtSignal(object)
    progress = pyqtSignal(int)


class Worker(QRunnable):
    """Generic QRunnable to run a function in the thread pool."""

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @pyqtSlot()
    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as exc:
            exc_type, value, tb = sys.exc_info()
            trace = ''.join(traceback.format_exception(exc_type, value, tb))
            # emit the exception object for richer handling; fallback str for unknown cases
            self.signals.error.emit(exc or trace)
        else:
            self.signals.result.emit(result)
        finally:
            self.signals.finished.emit()


def run_in_threadpool(fn, *args, **kwargs):
    worker = Worker(fn, *args, **kwargs)
    QThreadPool.globalInstance().start(worker)
    return worker


class TaskThread(QThread):
    error = pyqtSignal(str)
    result = pyqtSignal(object)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            res = self.fn(*self.args, **self.kwargs)
            self.result.emit(res)
        except Exception as exc:
            self.error.emit(str(exc))
