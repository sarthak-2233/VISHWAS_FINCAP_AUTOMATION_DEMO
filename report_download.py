"""
Report Download - MOCK native desktop app (PySide6), simulating the ClickOnce app that
opens after clicking 'Open' on the ReportsDownload.application browser prompt.

Module ID / Report ID are DYNAMIC: they come from what was set in Report Setup, via a shared
file (%TEMP%\\cdsl_report_params.json) that the automation writes, or from CLI args, else defaults.

RUN:  python report_download_app.py
      python report_download_app.py --module RPT --report 7420
"""
import os
import sys
import json
import tempfile
import argparse
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QMessageBox,
)

DP_ID   = "74200"
DP_NAME = "VISHWAS FINCAP SERVICES PRIVATE LIMITED"

# shared with the automation (same temp dir on both sides)
PARAMS_FILE = os.path.join(tempfile.gettempdir(), "cdsl_report_params.json")


def load_params():
    """Resolve Module/Report ID (and dates): defaults < shared file < CLI args."""
    today = datetime.now().strftime("%d-%b-%Y")
    params = {
        "module_id": "8", "module_name": "BO",
        "report_id": "DPST", "report_name": "Statement of Txn and Holding(online)",
        "date_from": today, "date_to": today,
    }
    # from the shared file written after Report Setup
    try:
        with open(PARAMS_FILE, encoding="utf-8") as f:
            params.update({k: v for k, v in json.load(f).items() if v})
    except Exception:
        pass
    # CLI args win
    ap = argparse.ArgumentParser()
    ap.add_argument("--module")
    ap.add_argument("--report")
    ap.add_argument("--from", dest="date_from")
    ap.add_argument("--to", dest="date_to")
    a, _ = ap.parse_known_args()
    if a.module:    params["module_id"] = a.module
    if a.report:    params["report_id"] = a.report
    if a.date_from: params["date_from"] = a.date_from
    if a.date_to:   params["date_to"] = a.date_to
    return params


class ReportDownload(QMainWindow):
    def __init__(self, params):
        super().__init__()
        self.params = params
        self.setWindowTitle("Report Download")
        self.setFixedSize(720, 420)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 10)

        root.addWidget(self._muted("Report Download"))
        line = QFrame(); line.setFrameShape(QFrame.HLine); line.setStyleSheet("color:#dcdcdc;")
        root.addWidget(line)
        root.addSpacing(10)

        title = QLabel("Selection Criteria")
        title.setStyleSheet("color:#15406b; font-weight:bold; font-size:13px;")
        root.addWidget(title)
        root.addSpacing(8)

        g = QGridLayout(); g.setHorizontalSpacing(12); g.setVerticalSpacing(12)

        def field(value, readonly=True, name=None):
            e = QLineEdit(value)
            e.setReadOnly(readonly)
            e.setFixedWidth(130)
            if name:
                e.setAccessibleName(name)
            return e

        g.addWidget(QLabel("DP ID"), 0, 0)
        self.dp_id = field(DP_ID, name="DpId"); g.addWidget(self.dp_id, 0, 1)
        g.addWidget(self._info(DP_NAME), 0, 2, 1, 3)

        # Module ID / Report ID start BLANK and editable — the automation types them at runtime
        g.addWidget(QLabel("Module ID"), 1, 0)
        self.module_id = field("", readonly=False, name="ModuleId"); g.addWidget(self.module_id, 1, 1)
        g.addWidget(self._info(params["module_name"]), 1, 2, 1, 3)

        g.addWidget(QLabel("Report ID"), 2, 0)
        self.report_id = field("", readonly=False, name="ReportId"); g.addWidget(self.report_id, 2, 1)
        g.addWidget(self._info(params["report_name"]), 2, 2, 1, 3)

        g.addWidget(QLabel("Business Date From"), 3, 0)
        self.date_from = field(params["date_from"], readonly=False, name="BusinessDateFrom"); g.addWidget(self.date_from, 3, 1)
        g.addWidget(QLabel("Business Date To"), 3, 2)
        self.date_to = field(params["date_to"], readonly=False, name="BusinessDateTo"); g.addWidget(self.date_to, 3, 3)

        root.addLayout(g)
        root.addSpacing(18)

        btns = QHBoxLayout()
        for text in ("Download", "Manage", "Opconsole Rpts", "Download Ack Copy", "Cancel"):
            b = QPushButton(text)
            b.setStyleSheet("padding:6px 12px;")
            if text == "Download":
                b.clicked.connect(self._download)
            elif text == "Cancel":
                b.clicked.connect(self.close)
            else:
                b.clicked.connect(lambda _=False, t=text: QMessageBox.information(self, t, f"{t} - not wired."))
            btns.addWidget(b)
        root.addLayout(btns)
        root.addStretch()

        now = datetime.now()
        bar = QFrame(); bar.setStyleSheet("background:#eef1f4; border-top:1px solid #d5dde4;")
        bl = QHBoxLayout(bar); bl.setContentsMargins(10, 4, 10, 4)
        bl.addWidget(self._status("Host Connect Status :", "Online"))
        bl.addSpacing(20)
        bl.addWidget(self._status("Workstation Status :", "Online"))
        bl.addStretch()
        bl.addWidget(QLabel(now.strftime("%d-%b-%Y")))
        bl.addSpacing(16)
        bl.addWidget(QLabel(now.strftime("%H:%M:%S")))
        root.addWidget(bar)

    def _download(self):
        # distinct title so automation can detect/dismiss this confirmation
        QMessageBox.information(
            self, "Download Complete",
            f"Report '{self.report_id.text()}' for Module {self.module_id.text()} "
            f"({self.date_from.text()} to {self.date_to.text()}) downloaded. (demo)")

    def _muted(self, text):
        x = QLabel(text); x.setStyleSheet("color:#555; font-size:12px;"); return x

    def _info(self, text):
        x = QLabel(text); x.setStyleSheet("color:#15406b; font-size:12px;"); return x

    def _status(self, label, value):
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(4)
        h.addWidget(QLabel(label))
        v = QLabel(value); v.setStyleSheet("color:#1a9e46; font-weight:bold;")
        h.addWidget(v)
        return w


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = ReportDownload(load_params()); w.show()
    sys.exit(app.exec())