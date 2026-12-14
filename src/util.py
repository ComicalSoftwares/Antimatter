import json
import webbrowser
import platform
import subprocess
import urllib.request
import re
import os
from PyQt6.QtGui import QIcon, QPixmap, QColor
from PyQt6.QtWidgets import (
    QFileDialog,
    QMessageBox,
    QDialog,
    QVBoxLayout,
    QPushButton,
    QLabel,
    QGraphicsColorizeEffect,
    QTextBrowser,
)
from pathlib import Path
from PyQt6.QtCore import Qt
from i18n import t
import html
import theme

CURRENT_VERSION = "2.1 | BETA"
BASE_DIR = Path(__file__).resolve().parent


def project():
    folder = QFileDialog.getExistingDirectory(None, t("util.venv.choose"))
    if folder:
        try:
            print(f"Folder: {folder}")
            py_bin = "python" if platform.system() == "Windows" else "python3"
            subprocess.run([py_bin, "-m", "venv", ".venv"], cwd=folder, check=True)
            QMessageBox.information(
                None, t("util.venv.done_title"), t("util.venv.done_body")
            )
        except Exception as e:
            QMessageBox.critical(None, t("common.error"), t("util.venv.err_cmd", err=e))
    else:
        QMessageBox.critical(None, t("common.error"), t("util.venv.err_dir"))


def docs():
    webbrowser.open(
        "https://comicalsoftwares.github.io/Antimatter/#docs/Quick-Start-Guide"
    )


def update():
    update_url = (
        "https://api.github.com/repos/ComicalSoftwares/Antimatter/releases/latest"
    )
    try:
        with urllib.request.urlopen(update_url, timeout=10) as resp:
            if resp.status != 200:
                QMessageBox.critical(
                    None,
                    t("util.update.title"),
                    t("util.update.http_err", status=resp.status),
                )
                return
            data = json.load(resp)
    except Exception as e:
        QMessageBox.critical(
            None, t("util.update.fail_title"), t("util.update.fail_body", err=e)
        )
        return

    latest_tag = data.get("tag_name") or data.get("name") or ""
    latest_version_nums = re.findall(r"\d+", latest_tag)
    current_version_nums = re.findall(r"\d+", CURRENT_VERSION)

    def cmp_ver(a_list, b_list):
        a = [int(x) for x in a_list]
        b = [int(x) for x in b_list]
        L = max(len(a), len(b))
        a += [0] * (L - len(a))
        b += [0] * (L - len(b))
        if a == b:
            return 0
        return 1 if a > b else -1

    if not latest_version_nums:
        res = QMessageBox.question(
            None, t("util.update.fail_title"), t("util.update.fallback_q")
        )
        if res == QMessageBox.StandardButton.Yes:
            webbrowser.open(
                data.get("html_url", "https://github.com/ComicalSoftwares/Antimatter")
            )
        return

    compare = cmp_ver(latest_version_nums, current_version_nums)
    if compare <= 0:
        QMessageBox.information(
            None, t("util.update.title"), t("util.update.up_to_date")
        )
    else:
        release_name = data.get("name") or latest_tag
        QMessageBox.information(
            None,
            t("util.update.avail_title"),
            t("util.update.avail_body", ver=release_name),
        )


def about_window(content, is_html=False):
    dlg = QDialog()
    dlg.resize(650, 550)
    dlg.setWindowTitle(t("util.about.title"))
    dlg.setStyleSheet("background-color: #363636; color: purple;")
    layout = QVBoxLayout(dlg)
    icon_path = str(BASE_DIR / "AppIcon.png")
    if os.path.exists(icon_path):
        dlg.setWindowIcon(QIcon(icon_path))
    logo_label = QLabel()
    if os.path.exists(icon_path):
        pixmap = QPixmap(icon_path).scaled(
            130,
            130,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        logo_label.setPixmap(pixmap)
        effect = QGraphicsColorizeEffect(logo_label)
        effect.setColor(QColor("#363636"))
        effect.setStrength(0)
        logo_label.setGraphicsEffect(effect)
    logo_label.setStyleSheet("background: transparent;")
    logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    btn1 = QPushButton(t("common.close"), dlg)
    btn1.setStyleSheet(theme.btn)
    btn2 = QPushButton(t("util.about.repo"), dlg)
    btn2.setStyleSheet(theme.btn)
    title_label = QLabel("Comical Antimatter")
    title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title_label.setStyleSheet(
        "color: white; font-family: 'Consolas', 'Cantarell'; font-size: 30px; font-weight: bold; background: transparent;"
    )
    footer_label = QLabel(f"v.{CURRENT_VERSION}")
    footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    footer_label.setStyleSheet(
        "color: #8a79a3; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;"
    )
    footer_label2 = QLabel(t("util.about.license"))
    footer_label2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    footer_label2.setStyleSheet(
        "color: white; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;"
    )
    about_text = QTextBrowser(dlg)
    if is_html:
        about_text.setHtml(content)
    else:
        about_text.setPlainText(content)

    about_text.setReadOnly(True)
    about_text.setStyleSheet(
        "background-color: #19191a; border-radius: 15px; font-family: 'Consolas', 'Cantarell'; font-size: 15px; color: #cdd6f4;"
    )
    btn1.clicked.connect(dlg.accept)
    btn2.clicked.connect(
        lambda: webbrowser.open("https://github.com/ComicalSoftwares/Antimatter/")
    )
    layout.addWidget(logo_label)
    layout.addWidget(title_label)
    layout.addWidget(footer_label)
    layout.addWidget(footer_label2)
    layout.addWidget(about_text)
    for btn in (btn2, btn1):
        btn.setFixedWidth(440)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)
    dlg.exec()


def about():
    info = str(BASE_DIR / "about.txt")
    try:
        with open(info, "r", encoding="utf-8") as f:
            content = f.read()

        formatted_lines = []
        for line in content.splitlines():
            safe_line = html.escape(line)

            if line.startswith("D"):
                formatted_lines.append(
                    f'<font color="#a6e3a1"><b>{t("util.about.dev")}</b></font> {safe_line[1:]}'
                )
            elif line.startswith("C"):
                formatted_lines.append(
                    f'<font color="#a6e3a1"><b>{t("util.about.contrib")}</b></font> {safe_line[1:]}'
                )
            elif line.startswith("T"):
                formatted_lines.append(
                    f'<font color="#f38ba8"><b>{t("util.about.trans")}</b></font> {safe_line[1:]}'
                )
            else:
                formatted_lines.append(f'<font color="#cdd6f4">{safe_line}</font>')

        html_body = (
            f"<pre style='font-family: Consolas;'>{'<br>'.join(formatted_lines)}</pre>"
        )
        about_window(html_body, is_html=True)
    except Exception as e:
        about_window(str(e))
