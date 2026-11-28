# SPDX-License-Identifier: AGPL-3.0-or-later
"""Explicit confirmation modal before writing to the AW-ELC controller flash memory."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


from g7kbd_ui.i18n import tr


class FlashWarningDialog(QDialog):
    """Requires explicit acknowledgement of hardware flash wear limits before `--save` or `--slot`."""

    def __init__(
        self,
        operation_title: str,
        command_preview: str,
        slot_description: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Confirm Controller Flash Memory Write"))
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        banner = QFrame()
        banner.setObjectName("BannerWarning")
        b_layout = QVBoxLayout(banner)
        b_layout.setContentsMargins(14, 12, 14, 12)
        lbl_warn_title = QLabel(tr("Warning: Writing to Internal Controller Flash Memory (AW-ELC Hardware)"))
        lbl_warn_title.setObjectName("CardTitle")
        b_layout.addWidget(lbl_warn_title)

        warn_body = QLabel(
            tr(
                "This operation writes the animation directly into the keyboard USB controller's internal flash memory. Flash memory has a finite number of write cycles over the hardware's lifetime.\n\n• Recommended only for permanent 'set-and-forget' defaults (including BIOS/pre-OS).\n• For frequent profile changes with zero flash wear, prefer systemd Persistence (/etc/g7kbd.conf)."
            )
        )
        warn_body.setWordWrap(True)
        b_layout.addWidget(warn_body)
        layout.addWidget(banner)

        lbl_op = QLabel(tr("Requested operation: {op}", op=operation_title))
        lbl_op.setObjectName("CardTitle")
        layout.addWidget(lbl_op)

        if slot_description:
            lbl_slot = QLabel(slot_description)
            lbl_slot.setObjectName("MutedLabel")
            lbl_slot.setWordWrap(True)
            layout.addWidget(lbl_slot)

        lbl_cmd_caption = QLabel(tr("Equivalent CLI command to execute:"))
        lbl_cmd_caption.setObjectName("MutedLabel")
        layout.addWidget(lbl_cmd_caption)

        lbl_cmd = QLabel(command_preview)
        lbl_cmd.setObjectName("CodePill")
        lbl_cmd.setWordWrap(True)
        layout.addWidget(lbl_cmd)

        self.chk_ack = QCheckBox(
            tr("I understand this writes to the controller's internal flash memory and wish to proceed.")
        )
        layout.addWidget(self.chk_ack)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton(tr("Cancel"))
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        self.btn_confirm = QPushButton(tr("Write to Flash"))
        self.btn_confirm.setObjectName("DangerButton")
        self.btn_confirm.setEnabled(False)
        self.btn_confirm.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_confirm)
        layout.addLayout(btn_row)

        self.chk_ack.toggled.connect(self.btn_confirm.setEnabled)
