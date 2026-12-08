# Extra editor features: Edit menu, go to line, quick open, project search,
# Markdown preview, external change detection and session restore.
import os
import sys

from PyQt6.QtCore import QEvent, QObject, QSettings, Qt, QTimer
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (QDialog, QInputDialog, QLineEdit, QListWidget,
                             QMessageBox, QSplitter, QTextBrowser, QVBoxLayout)

import codeview
import debugger
from i18n import t
import task

SKIP = {"__pycache__", "node_modules", "venv", "build", "dist"}


def project_files(root, limit=20000):
    count = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP]
        for name in files:
            yield os.path.join(base, name)
            count += 1
            if count >= limit:
                return


def pick(parent, title, items):
    """Filterable list. items: [(label, value)]. Returns a value or None."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.resize(700, 450)
    layout = QVBoxLayout(dlg)
    box, view = QLineEdit(), QListWidget()
    layout.addWidget(box)
    layout.addWidget(view)
    shown = []

    def refill(text=""):
        shown[:] = [i for i in items if text.lower() in i[0].lower()][:500]
        view.clear()
        view.addItems([label for label, _ in shown])
        view.setCurrentRow(0)

    box.textChanged.connect(refill)
    box.returnPressed.connect(dlg.accept)
    view.itemActivated.connect(lambda _: dlg.accept())
    refill()
    if dlg.exec() and 0 <= view.currentRow() < len(shown):
        return shown[view.currentRow()][1]
    return None


def go_to(editor, line):
    block = editor.text.document().findBlockByNumber(line - 1)
    if block.isValid():
        editor.text.setTextCursor(QTextCursor(block))
        editor.text.centerCursor()
        editor.text.setFocus()


def go_to_line(win):
    editor = win.get_current_editor()
    if editor:
        line, ok = QInputDialog.getInt(win, "Go to Line", "Line:", 1, 1, editor.text.blockCount())
        if ok:
            go_to(editor, line)


def quick_open(win):
    root = win.get_project_root()
    if not root:
        return win.open_file()
    path = pick(win, "Quick Open", [(os.path.relpath(p, root), p) for p in project_files(root)])
    if path:
        win.open_file_by_path(path)


def search_project(win):
    root = win.get_project_root()
    if not root:
        QMessageBox.information(win, "Search", "Open a folder first.")
        return
    query, ok = QInputDialog.getText(win, "Search in Project", "Text:")
    if not ok or not query:
        return
    hits = []
    for path in project_files(root):
        try:
            if os.path.getsize(path) > 1_000_000:
                continue
            with open(path, encoding="utf-8") as f:
                for number, line in enumerate(f, 1):
                    if query.lower() in line.lower():
                        hits.append((f"{os.path.relpath(path, root)}:{number}  {line.strip()[:120]}",
                                     (path, number)))
        except (OSError, UnicodeDecodeError):
            continue
        if len(hits) >= 2000:
            break
    if not hits:
        QMessageBox.information(win, "Search", "No results.")
        return
    hit = pick(win, f"Results for {query}", hits)
    if hit:
        win.open_file_by_path(hit[0])
        editor = win.get_current_editor()
        if editor:
            go_to(editor, hit[1])


def markdown_preview(win):
    editor = win.get_current_editor()
    if not editor:
        return
    dlg = QDialog(win)
    dlg.setWindowTitle(t("x.preview"))
    dlg.resize(750, 600)
    view = QTextBrowser()
    view.setOpenExternalLinks(True)
    view.setMarkdown(editor.text.toPlainText())
    QVBoxLayout(dlg).addWidget(view)
    dlg.exec()


def stamp(path):
    try:
        return os.stat(path).st_mtime_ns
    except (OSError, TypeError):
        return None


class ChangeWatcher(QObject):
    """When the window regains focus, offer to reload files changed on disk."""

    def __init__(self, win):
        super().__init__(win)
        self.win, self.busy = win, False
        win.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.WindowActivate and not self.busy:
            self.busy = True
            try:
                self.check()
            finally:
                self.busy = False
        return False

    def check(self):
        for editor, data in list(self.win.tabs_data.items()):
            now = stamp(data["path"])
            if now is None or now == data.get("mtime"):
                continue
            data["mtime"] = now
            note = "\nYour unsaved edits will be lost." if data["modified"] else ""
            answer = QMessageBox.question(
                self.win, "File changed", f"{data['title']} changed on disk. Reload?{note}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                self.win.mark_tab_modified(editor)
                continue
            try:
                with open(data["path"], encoding=data.get("encoding", "utf-8")) as f:
                    editor.insert("0.0", f.read())
                self.win.mark_tab_saved(editor)
            except (OSError, UnicodeDecodeError) as e:
                QMessageBox.warning(self.win, "Reload failed", str(e))


def store():
    return QSettings("ComicalSoftwares", "Antimatter")


def save_session(win):
    s = store()
    s.setValue("root", win.get_project_root() or "")
    s.setValue("files", [d["path"] for d in win.tabs_data.values() if d["path"]])


def restore_session(win):
    if len(sys.argv) > 1:
        return
    s = store()
    root = s.value("root", "")
    if root and os.path.isdir(root):
        win.load_project_folder(root)
    for path in s.value("files", [], type=list):
        if os.path.isfile(path):
            win.open_file_by_path(path)


def write_file(path, content, data):
    """Encode before opening, so a failed encode cannot truncate the file."""
    encoding = data.get("encoding", "utf-8")
    content.encode(encoding)
    with open(path, "w", encoding=encoding, newline=data.get("newline")) as f:
        f.write(content)


def auto_save(win):
    if not store().value("autosave", False, type=bool):
        return
    for editor, data in list(win.tabs_data.items()):
        # Never overwrite a file that was changed or removed outside the editor.
        if data["modified"] and data["path"] and data.get("mtime") == stamp(data["path"]) is not None:
            try:
                write_file(data["path"], editor.get(), data)
                win.mark_tab_saved(editor)
            except (OSError, UnicodeError) as e:
                print(f"Auto-save failed: {e}")


def start_auto_save(win):
    timer = QTimer(win)
    timer.timeout.connect(lambda: auto_save(win))
    timer.start(30000)


def set_format(win, key, title, choices):
    editor = win.get_current_editor()
    if not editor:
        return
    label, ok = QInputDialog.getItem(win, title, "Save this file as:", list(choices), 0, False)
    if ok:
        win.tabs_data[editor][key] = choices[label]
        win.mark_tab_modified(editor)


def toggle_split(win):
    editor = win.get_current_editor()
    if not editor:
        return
    second = getattr(editor, "second_view", None)
    if second:
        second.setVisible(second.isHidden())
        return
    splitter = QSplitter(Qt.Orientation.Horizontal)
    parent = editor.text.parentWidget()
    parent.layout().replaceWidget(editor.text, splitter)
    splitter.addWidget(editor.text)
    second = codeview.AntimatterTextEdit()
    second.setDocument(editor.text.document())
    second.apply_settings(win.settings)
    second.python_mode = editor.text.python_mode
    second.comment_prefix = editor.text.comment_prefix
    second.is_markdown = editor.text.is_markdown
    second.apply_wrap()
    splitter.addWidget(second)
    editor.second_view = second


def breakpoint_lines(data):
    return sorted({c.blockNumber() + 1 for c in data.get("breakpoints", [])})


def toggle_breakpoint(win):
    editor = win.get_current_editor()
    if not editor:
        return
    data = win.tabs_data[editor]
    cursor = editor.text.textCursor()
    line = cursor.blockNumber()
    marks = data.get("breakpoints", [])
    kept = [c for c in marks if c.blockNumber() != line]
    if len(kept) == len(marks):
        kept.append(QTextCursor(cursor.block()))
    data["breakpoints"] = kept
    lines = ", ".join(map(str, breakpoint_lines(data))) or "none"
    win.statusBar().showMessage(f"Breakpoints on lines: {lines}", 8000)


def debug_file(win):
    path = win.get_current_path()
    if not path or not path.endswith(".py"):
        QMessageBox.information(win, "Debug", "Open a saved .py file first.")
        return
    if not win.save_file():
        return
    editor = win.get_current_editor()
    lines = breakpoint_lines(win.tabs_data[editor])
    window = debugger.Debugger(path, lines, lambda n: go_to(editor, n), win)
    # Closing the tab must not leave the debugger pointing at a deleted editor.
    editor.destroyed.connect(window.close)
    window.show()


def terminal_here(win):
    root = win.get_project_root()
    if not root:
        return
    old = os.getcwd()
    try:
        os.chdir(root)
        win.terminal_widget.term._restart()
    finally:
        os.chdir(old)
    win.show_terminal()


def add_menu(win, menubar):
    def editor_call(name):
        return lambda: win._ed(lambda ed: getattr(ed.text, name)())

    menu = menubar.addMenu(t("x.edit"))
    for label, name in ((t("x.undo"), "undo"), (t("x.redo"), "redo"), (t("x.cut"), "cut"),
                        (t("x.copy"), "copy"), (t("x.paste"), "paste")):
        menu.addAction(label, editor_call(name))
    menu.addSeparator()
    for label, key, fn in ((t("x.goto"), "Ctrl+L", go_to_line),
                           (t("x.quick"), "Ctrl+P", quick_open),
                           (t("x.search"), "Ctrl+Shift+F", search_project),
                           (t("x.preview"), "Ctrl+Shift+M", markdown_preview)):
        action = menu.addAction(label, lambda fn=fn: fn(win))
        action.setShortcut(key)

    menu.addSeparator()
    menu.addAction(t("x.split"), lambda: toggle_split(win))
    auto = menu.addAction(t("x.autosave"))
    auto.setCheckable(True)
    auto.setChecked(store().value("autosave", False, type=bool))
    auto.toggled.connect(lambda on: store().setValue("autosave", on))
    menu.addAction(t("x.eol"), lambda: set_format(
        win, "newline", "Line Endings", {"LF": "\n", "CRLF": "\r\n"}))
    menu.addAction(t("x.encoding"), lambda: set_format(
        win, "encoding", "Encoding",
        {"UTF-8": "utf-8", "UTF-8 with BOM": "utf-8-sig", "UTF-16": "utf-16", "Latin-1": "latin-1"}))
    light = menu.addAction(t("x.light"))
    light.setCheckable(True)
    light.setChecked(store().value("light_theme", False, type=bool))
    light.toggled.connect(lambda on: store().setValue("light_theme", on))
    if not task.is_sandboxed():
        menu.addSeparator()
        menu.addAction(t("x.debug"), lambda: debug_file(win)).setShortcut("Ctrl+Shift+D")
        menu.addAction(t("x.bp"), lambda: toggle_breakpoint(win)).setShortcut("F9")
        menu.addAction(t("x.termhere"), lambda: terminal_here(win))
