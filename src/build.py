import os
from pathlib import Path
import subprocess
from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QProgressDialog
from i18n import t

BASE_DIR = Path(__file__).resolve().parent
_ACTIVE_WORKERS = set()


def is_sandboxed() -> bool:
    return "FLATPAK_ID" in os.environ or Path("/.flatpak-info").exists()


class BuildWorker(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, full_cmd, cwd):
        super().__init__()
        self.full_cmd = full_cmd
        self.cwd = cwd

    def run(self):
        try:
            subprocess.run(
                self.full_cmd,
                shell=True,
                cwd=self.cwd,
                text=True,
                check=True,
                capture_output=True,
            )
            self.finished.emit(True, t("task.build.success"))
        except Exception as e:
            self.finished.emit(False, str(e))


def compile():
    build_template, _ = QFileDialog.getOpenFileName(
        None, t("task.choose_template"), "", "Text file (*.txt);;All files (*.*)"
    )
    dest = QFileDialog.getExistingDirectory(None, t("task.choose_dest"))
    if not build_template or not dest:
        return

    try:
        with open(build_template, "r", encoding="utf-8") as f:
            content = f.read().strip()

        full_cmd = content

        progress = QProgressDialog(t("task.building.msg"), None, 0, 0, None)
        progress.setWindowTitle(t("task.building.title"))
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setCancelButton(None)
        progress.setRange(0, 0)
        progress.show()

        worker = BuildWorker(full_cmd, dest)
        _ACTIVE_WORKERS.add(worker)

        def on_finished(success, message):
            _ACTIVE_WORKERS.discard(worker)
            worker.deleteLater()
            progress.close()
            progress.deleteLater()
            if success:
                QMessageBox.information(None, t("task.build.done_title"), message)
            else:
                QMessageBox.critical(
                    None,
                    t("task.build.err_title"),
                    t("task.build.err_body", err=message),
                )

        worker.finished.connect(on_finished)
        worker.start()

    except Exception as e:
        QMessageBox.critical(
            None, t("task.build.err_title"), t("task.build.init_err", err=e)
        )