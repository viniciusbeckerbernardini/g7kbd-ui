# SPDX-License-Identifier: AGPL-3.0-or-later
"""Background QRunnable worker pool wrapper so HID and pkexec commands never freeze the GUI."""

from __future__ import annotations

import traceback
from typing import Any, Callable

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal


class _WorkerSignals(QObject):
    finished = pyqtSignal(object)
    failed = pyqtSignal(str)


class _CallableTask(QRunnable):
    def __init__(self, fn: Callable[[], Any]) -> None:
        super().__init__()
        self.fn = fn
        self.signals = _WorkerSignals()

    def run(self) -> None:
        try:
            res = self.fn()
            try:
                self.signals.finished.emit(res)
            except RuntimeError:
                pass
        except Exception as exc:
            tb = traceback.format_exc()
            try:
                self.signals.failed.emit(f"{exc}\n{tb}")
            except RuntimeError:
                pass


class TaskDispatcher(QObject):
    """Dispatches blocking tasks to Qt's thread pool while retaining active task references."""

    busy_changed = pyqtSignal(bool, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._active_tasks: set[_CallableTask] = set()

    @property
    def is_busy(self) -> bool:
        return len(self._active_tasks) > 0

    def wait_for_done(self, msecs: int = 3000) -> None:
        if self._pool is not None:
            self._pool.waitForDone(msecs)

    def run_task(
        self,
        fn: Callable[[], Any],
        on_done: Callable[[Any], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        description: str = "Executando operação...",
    ) -> None:
        task = _CallableTask(fn)
        self._active_tasks.add(task)
        self.busy_changed.emit(True, description)

        def _cleanup_done(result: Any) -> None:
            self._active_tasks.discard(task)
            self.busy_changed.emit(self.is_busy, "")
            if on_done is not None:
                on_done(result)

        def _cleanup_err(err_msg: str) -> None:
            self._active_tasks.discard(task)
            self.busy_changed.emit(self.is_busy, "")
            if on_error is not None:
                on_error(err_msg)

        task.signals.finished.connect(_cleanup_done)
        task.signals.failed.connect(_cleanup_err)
        self._pool.start(task)
