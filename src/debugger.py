# A small graphical front end for pdb.
import re
import sys

from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                             QPlainTextEdit, QPushButton, QVBoxLayout)

from i18n import t

PROMPT = "(Pdb) "


class Debugger(QDialog):
    def __init__(self, path, lines, on_stop, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("x.debug"))
        self.resize(700, 600)
        self.path, self.on_stop = path, on_stop
        self.pending = [f"b {n}" for n in lines] + (["c"] if lines else [])
        self.buffer, self.at_prompt, self.reading_vars = "", False, False

        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.buttons = []
        for key, command in (("x.next", "n"), ("x.step", "s"), ("x.continue", "c"), ("x.out", "r")):
            button = QPushButton(t(key))
            button.clicked.connect(lambda _, c=command: self.send(c))
            button.setAutoDefault(False)
            bar.addWidget(button)
            self.buttons.append(button)
        stop = QPushButton(t("x.stop"))
        stop.setAutoDefault(False)
        stop.clicked.connect(self.close)
        bar.addWidget(stop)

        self.output, self.variables = QPlainTextEdit(), QPlainTextEdit()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("pdb / stdin")
        self.entry.returnPressed.connect(self.send_entry)
        for view in (self.output, self.variables):
            view.setReadOnly(True)
        layout.addWidget(self.output, 2)
        layout.addWidget(self.entry)
        layout.addWidget(QLabel(t("x.variables")))
        layout.addWidget(self.variables, 1)
        self._enable(False)

        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(lambda *_: self._enable(False))
        self.process.errorOccurred.connect(lambda _: self.output.appendPlainText(self.process.errorString()))
        self.process.setWorkingDirectory(re.sub(r"[^/\\]+$", "", path) or ".")
        python = "python3" if getattr(sys, "frozen", False) else sys.executable
        self.process.start(python, ["-u", "-m", "pdb", path])

    def _enable(self, on):
        self.at_prompt = on
        for button in self.buttons:
            button.setEnabled(on)

    def send(self, command):
        self._enable(False)
        self.process.write((command + "\n").encode("utf-8"))

    def send_entry(self):
        self.send(self.entry.text())
        self.entry.clear()

    def read(self):
        self.buffer += bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if not self.buffer.endswith(PROMPT):
            if not self.reading_vars and "\n" in self.buffer:
                done, self.buffer = self.buffer.rsplit("\n", 1)
                self.show_output(done)
            return
        text, self.buffer = self.buffer[:-len(PROMPT)], ""
        if self.reading_vars:
            self.reading_vars = False
            self.variables.setPlainText(text)
            self._enable(True)
            return
        self.show_output(text)
        if self.pending:
            self.send(self.pending.pop(0))
        else:
            self.reading_vars = True
            self.send("pp {k: v for k, v in locals().items() if k[:2] != '__'}")

    def show_output(self, text):
        if not text.strip():
            return
        self.output.appendPlainText(text.rstrip())
        for file, line in re.findall(r"^> (.+)\((\d+)\)", text, re.M):
            if file == self.path:
                self.on_stop(int(line))

    def closeEvent(self, event):
        self.process.kill()
        self.process.waitForFinished(1000)
        super().closeEvent(event)

    def reject(self):
        self.close()
