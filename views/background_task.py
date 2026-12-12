from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk

from diagnostics import log_failure


class LoadingIndicator(ttk.Progressbar):
    def __init__(self, parent, before):
        super().__init__(parent, mode="indeterminate", length=88, takefocus=False)
        self.before = before

    def set_active(self, active):
        if active:
            self.pack(side="right", padx=(12, 0), before=self.before)
            self.start(40)
        else:
            self.stop()
            self.pack_forget()


class BackgroundTask:
    def __init__(self, parent, indicator):
        self.parent = parent
        self.indicator = indicator
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.poll_job = None

    @property
    def busy(self):
        return self.poll_job is not None

    def start(self, work, on_result, on_error, *, operation):
        if self.busy:
            return False

        future = self.executor.submit(work)
        self.poll_job = self.parent.after(50, self._poll, future, on_result, on_error, operation)
        self.indicator.set_active(True)
        return True

    def _poll(self, future, on_result, on_error, operation):
        if not future.done():
            self.poll_job = self.parent.after(50, self._poll, future, on_result, on_error, operation)
            return

        self.poll_job = None
        self.indicator.set_active(False)
        phase = "tarea en segundo plano"
        try:
            result = future.result()
            phase = "actualización de la interfaz"
            on_result(result)
        except Exception as error:
            log_failure(operation, phase, error)
            on_error(error)

    def close(self):
        if self.poll_job is not None:
            self.parent.after_cancel(self.poll_job)
            self.poll_job = None

        self.indicator.set_active(False)
        self.executor.shutdown(wait=False, cancel_futures=True)
