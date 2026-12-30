"""Single-worker FIFO render queue (Phase 8).

Ensures only ONE lesson generation + FFmpeg render runs at a time so local
6 GB VRAM GPUs, CPU cores, and Ollama never thrash under concurrent requests.
"""

from __future__ import annotations

import queue
import threading
from typing import Callable


class SingleRenderQueue:
    def __init__(self, worker_fn: Callable[[str], None]) -> None:
        self._worker_fn = worker_fn
        self._q: "queue.Queue[str]" = queue.Queue()
        self._lock = threading.Lock()
        self._active_job: str | None = None
        self._pending: list[str] = []
        self._thread: threading.Thread | None = None

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._loop, name="edumotion-render-worker", daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        while True:
            job_id = self._q.get()
            with self._lock:
                if job_id in self._pending:
                    self._pending.remove(job_id)
                self._active_job = job_id
            try:
                self._worker_fn(job_id)
            finally:
                with self._lock:
                    self._active_job = None
                self._q.task_done()

    def enqueue(self, job_id: str) -> int:
        """Add job to queue. Returns 0 if running immediately or 1-based queue position."""
        self._ensure_worker()
        with self._lock:
            pos = (1 if self._active_job is not None else 0) + len(self._pending)
            self._pending.append(job_id)
        self._q.put(job_id)
        return pos

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "active_job": self._active_job,
                "pending_jobs": list(self._pending),
                "depth": len(self._pending) + (1 if self._active_job else 0),
                "workers": 1,
            }
