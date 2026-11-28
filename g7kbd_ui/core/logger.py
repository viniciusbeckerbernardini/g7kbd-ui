# SPDX-License-Identifier: AGPL-3.0-or-later
"""Structured application log manager for command history, diagnostics, and UI console."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Callable


@dataclass(frozen=True)
class LogEntry:
    timestamp: str
    level: str  # INFO, CMD, PACKET, WARN, ERROR
    source: str
    message: str
    details: str = ""

    def format_line(self) -> str:
        base = f"[{self.timestamp}] [{self.level:<6}] ({self.source}) {self.message}"
        if self.details:
            indented = "\n    ".join(self.details.strip().splitlines())
            return f"{base}\n    {indented}"
        return base


class AppLogManager:
    """Thread-safe-ish ring buffer of structured log entries with observer callbacks."""

    def __init__(self, max_entries: int = 500) -> None:
        self._entries: deque[LogEntry] = deque(maxlen=max_entries)
        self._listeners: list[Callable[[LogEntry], None]] = []

    def add_listener(self, callback: Callable[[LogEntry], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[LogEntry], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def log(self, level: str, source: str, message: str, details: str = "") -> LogEntry:
        now = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        entry = LogEntry(
            timestamp=now,
            level=level.upper(),
            source=source,
            message=message,
            details=details,
        )
        self._entries.append(entry)
        for listener in list(self._listeners):
            try:
                listener(entry)
            except Exception:
                pass
        return entry

    def info(self, source: str, message: str, details: str = "") -> LogEntry:
        return self.log("INFO", source, message, details)

    def cmd(self, source: str, message: str, details: str = "") -> LogEntry:
        return self.log("CMD", source, message, details)

    def warn(self, source: str, message: str, details: str = "") -> LogEntry:
        return self.log("WARN", source, message, details)

    def error(self, source: str, message: str, details: str = "") -> LogEntry:
        return self.log("ERROR", source, message, details)

    def entries(self) -> list[LogEntry]:
        return list(self._entries)

    def clear(self) -> None:
        self._entries.clear()

    def export_text(self) -> str:
        return "\n".join(e.format_line() for e in self._entries)
