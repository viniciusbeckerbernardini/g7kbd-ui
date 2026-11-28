# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synchronized Slider + SpinBox controls for g7kbd Period (ms) and Tempo (transition speed)."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import (
    AWCC_MAX_TEMPO,
    AWCC_MIN_TEMPO,
    DEFAULT_PERIOD_MS,
    DEFAULT_TEMPO,
    MAX_PERIOD_MS,
    MAX_TEMPO,
    MIN_PERIOD_MS,
    MIN_TEMPO,
    SLIDER_MAX_PERIOD_MS,
    SLIDER_MIN_PERIOD_MS,
)


class TimingControlsWidget(QFrame):
    """Visual controls for Period (ms) and Tempo (transition speed) with clear explanations."""

    timing_changed = pyqtSignal(int, int)  # (period_ms, tempo)

    def __init__(self, title: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        lbl_title = QLabel(title if title is not None else tr("Speed & Timing"))
        lbl_title.setObjectName("CardTitle")
        header.addWidget(lbl_title)
        header.addStretch()

        btn_reset = QPushButton(tr("Defaults (2000 ms / 250)"))
        btn_reset.setToolTip(tr("Restore default values used by g7kbd and AWCC"))
        btn_reset.clicked.connect(self.reset_defaults)
        header.addWidget(btn_reset)
        layout.addLayout(header)

        # Period control
        p_top = QHBoxLayout()
        p_lbl = QLabel(tr("Step Period (ms)"))
        p_top.addWidget(p_lbl)
        p_top.addStretch()
        self.spin_period = QSpinBox()
        self.spin_period.setRange(MIN_PERIOD_MS, MAX_PERIOD_MS)
        self.spin_period.setSingleStep(100)
        self.spin_period.setSuffix(" ms")
        self.spin_period.setValue(DEFAULT_PERIOD_MS)
        p_top.addWidget(self.spin_period)
        layout.addLayout(p_top)

        self.slider_period = QSlider(Qt.Orientation.Horizontal)
        self.slider_period.setRange(SLIDER_MIN_PERIOD_MS, SLIDER_MAX_PERIOD_MS)
        self.slider_period.setSingleStep(50)
        self.slider_period.setPageStep(250)
        self.slider_period.setValue(DEFAULT_PERIOD_MS)
        layout.addWidget(self.slider_period)

        p_desc = QLabel(
            tr(
                "Sets the duration in milliseconds of each animation phase. Lower values cycle faster (e.g. 500 ms); higher values create a slower, smoother effect."
            )
        )
        p_desc.setObjectName("MutedLabel")
        p_desc.setWordWrap(True)
        layout.addWidget(p_desc)

        # Tempo control
        t_top = QHBoxLayout()
        t_lbl = QLabel(tr("Transition Speed (Tempo)"))
        t_top.addWidget(t_lbl)
        t_top.addStretch()
        self.spin_tempo = QSpinBox()
        self.spin_tempo.setRange(MIN_TEMPO, MAX_TEMPO)
        self.spin_tempo.setSingleStep(10)
        self.spin_tempo.setValue(DEFAULT_TEMPO)
        t_top.addWidget(self.spin_tempo)
        layout.addLayout(t_top)

        self.slider_tempo = QSlider(Qt.Orientation.Horizontal)
        self.slider_tempo.setRange(AWCC_MIN_TEMPO, AWCC_MAX_TEMPO)
        self.slider_tempo.setSingleStep(5)
        self.slider_tempo.setValue(DEFAULT_TEMPO)
        layout.addWidget(self.slider_tempo)

        t_desc = QLabel(
            tr(
                "Controls how quickly a color reaches its next state (typical AWCC range: {min_t}–{max_t} / 0x64–0xFA; default {def_t}). Higher = snappier transition.",
                min_t=AWCC_MIN_TEMPO,
                max_t=AWCC_MAX_TEMPO,
                def_t=DEFAULT_TEMPO,
            )
        )
        t_desc.setObjectName("MutedLabel")
        t_desc.setWordWrap(True)
        layout.addWidget(t_desc)

        self.slider_period.valueChanged.connect(self._on_period_slider)
        self.spin_period.valueChanged.connect(self._on_period_spin)
        self.slider_tempo.valueChanged.connect(self._on_tempo_slider)
        self.spin_tempo.valueChanged.connect(self._on_tempo_spin)

    def values(self) -> tuple[int, int]:
        return self.spin_period.value(), self.spin_tempo.value()

    def set_values(self, period_ms: int, tempo: int, emit: bool = False) -> None:
        self._updating = True
        try:
            p = max(MIN_PERIOD_MS, min(MAX_PERIOD_MS, int(period_ms)))
            t = max(MIN_TEMPO, min(MAX_TEMPO, int(tempo)))
            self.spin_period.setValue(p)
            self.slider_period.setValue(max(SLIDER_MIN_PERIOD_MS, min(SLIDER_MAX_PERIOD_MS, p)))
            self.spin_tempo.setValue(t)
            self.slider_tempo.setValue(max(AWCC_MIN_TEMPO, min(AWCC_MAX_TEMPO, t)))
        finally:
            self._updating = False
        if emit:
            self.timing_changed.emit(self.spin_period.value(), self.spin_tempo.value())

    def reset_defaults(self) -> None:
        self.set_values(DEFAULT_PERIOD_MS, DEFAULT_TEMPO, emit=True)

    def _on_period_slider(self, val: int) -> None:
        if self._updating:
            return
        self._updating = True
        self.spin_period.setValue(val)
        self._updating = False
        self.timing_changed.emit(self.spin_period.value(), self.spin_tempo.value())

    def _on_period_spin(self, val: int) -> None:
        if self._updating:
            return
        self._updating = True
        self.slider_period.setValue(max(SLIDER_MIN_PERIOD_MS, min(SLIDER_MAX_PERIOD_MS, val)))
        self._updating = False
        self.timing_changed.emit(self.spin_period.value(), self.spin_tempo.value())

    def _on_tempo_slider(self, val: int) -> None:
        if self._updating:
            return
        self._updating = True
        self.spin_tempo.setValue(val)
        self._updating = False
        self.timing_changed.emit(self.spin_period.value(), self.spin_tempo.value())

    def _on_tempo_spin(self, val: int) -> None:
        if self._updating:
            return
        self._updating = True
        self.slider_tempo.setValue(max(AWCC_MIN_TEMPO, min(AWCC_MAX_TEMPO, val)))
        self._updating = False
        self.timing_changed.emit(self.spin_period.value(), self.spin_tempo.value())
