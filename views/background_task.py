from concurrent.futures import ThreadPoolExecutor


class BackgroundTask:
    def __init__(self, parent):
        self.parent = parent
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.poll_job = None

    @property
    def busy(self):
        return self.poll_job is not None

    def start(self, work, on_result, on_error):
        if self.busy:
            return False

        future = self.executor.submit(work)
        self.poll_job = self.parent.after(50, self._poll, future, on_result, on_error)
        return True

    def _poll(self, future, on_result, on_error):
        if not future.done():
            self.poll_job = self.parent.after(50, self._poll, future, on_result, on_error)
            return

        self.poll_job = None
        try:
            result = future.result()
        except Exception as error:
            on_error(error)
        else:
            on_result(result)

    def close(self):
        if self.poll_job is not None:
            self.parent.after_cancel(self.poll_job)
            self.poll_job = None

        self.executor.shutdown(wait=False, cancel_futures=True)
