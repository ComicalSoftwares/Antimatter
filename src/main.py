import features
import shlex
import sys
import os
import platform
import subprocess
import shutil
from pathlib import Path
from PyQt6.QtCore import Qt, QDir, QUrl
from PyQt6.QtGui import QIcon, QAction, QKeySequence, QFileSystemModel, QDesktopServices, QPixmap, QColor
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QTabWidget, QFileDialog, QMessageBox, QPushButton, QTreeView,
    QDockWidget, QMenu, QInputDialog, QStackedWidget,
    QGraphicsColorizeEffect, QLabel
)

import codeview
import task
import util
import terminal
import git
import discord
from issues import IssuesDialog
from i18n import t, set_language
import theme
import settings
import preferences

BASE_DIR = util.BASE_DIR
icon_path = str(BASE_DIR / "AppIcon.png")


class AntimatterApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = settings.load()
        set_language(self.settings["language"])

        self.setObjectName("Comical")
        self.resize(1550, 850)

        self.copied_path = None
        self.setDockNestingEnabled(True)
        self.setStyleSheet(theme.window)

        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.tabs_data = {}

        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        self.central_layout = QVBoxLayout(central_widget)
        self.central_layout.setContentsMargins(0, 0, 0, 0)
        self.central_layout.setSpacing(0)

        self.stack = QStackedWidget()
        self.central_layout.addWidget(self.stack)

        # Welcome Screen Widget
        self.welcome_widget = QWidget()
        self.welcome_widget.setStyleSheet("background-color: #363636;")
        welcome_layout = QVBoxLayout(self.welcome_widget)
        welcome_layout.setContentsMargins(0, 0, 0, 20)

        logo_label = QLabel()
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path).scaled(130, 130, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            logo_label.setPixmap(pixmap)
            effect = QGraphicsColorizeEffect(logo_label)
            effect.setColor(QColor("#363636"))
            effect.setStrength(0)
            logo_label.setGraphicsEffect(effect)
        logo_label.setStyleSheet("background: transparent;")
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title_label = QLabel(t("welcome.title"))
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("color: white; font-family: 'Consolas', 'Cantarell'; font-size: 30px; font-weight: bold; background: transparent;")

        center_container = QWidget()
        center_container.setStyleSheet("background: transparent;")
        center_layout = QVBoxLayout(center_container)
        center_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center_layout.setSpacing(12)
        self.start_label = QLabel(t("welcome.subtitle"), center_container)
        self.start_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.start_label.setStyleSheet("color: #8a79a3; font-family: 'Consolas', 'Cantarell'; font-size: 15px; font-weight: bold; background: transparent;")

        center_layout.addWidget(logo_label)
        center_layout.addWidget(self.title_label)
        center_layout.addWidget(self.start_label)
        center_layout.addSpacing(8)

        welcome_layout.addStretch()
        welcome_layout.addWidget(center_container)
        welcome_layout.addStretch()

        self.footer_label = QLabel(f"v.{util.CURRENT_VERSION}")
        self.footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_label.setStyleSheet("color: #8a79a3; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;")
        self.footer_label2 = QLabel(t("welcome.footer"))
        self.footer_label2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_label2.setStyleSheet("color: white; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;")
        welcome_layout.addWidget(self.footer_label)
        welcome_layout.addWidget(self.footer_label2)

        self.stack.addWidget(self.welcome_widget)

        # File System Viewer
        self.file_model = QFileSystemModel()
        self.tree = QTreeView()
        self.tree.setModel(None)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_tree_context_menu)
        self.tree.header().hide()
        self.tree.doubleClicked.connect(self._on_tree_double_clicked)

        self.project_root = None

        for col in range(1, 4):
            self.tree.setColumnHidden(col, True)

        # File Dock Sidebar
        self.sidebar_dock = QDockWidget(t("dock.file_manager"), self)
        self.sidebar_dock.setWidget(self.tree)
        self.sidebar_dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.sidebar_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.sidebar_dock)
        self.sidebar_dock.hide()

        # Tab bar
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab_by_index)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.setStyleSheet(theme.tab_bar)
        self.stack.addWidget(self.tabs)

        # Live Terminal Widget
        self.terminal_container = QWidget()
        term_layout = QVBoxLayout(self.terminal_container)
        term_layout.setContentsMargins(5, 5, 5, 5)

        self.terminal_widget = terminal.AntimatterTerminal(self)
        term_layout.addWidget(self.terminal_widget)

        self.terminal_container.hide()
        self.central_layout.addWidget(self.terminal_container)

        self.sidebar_was_visible = True

        self._update_window_title()
        self._setup_menubar()
        self._setup_shortcuts()
        self.handle_startup_arguments()
        features.restore_session(self)
        self.change_watcher = features.ChangeWatcher(self)
        features.start_auto_save(self)

    def _update_window_title(self):
        if self.project_root:
            name = os.path.basename(self.project_root.rstrip(os.sep)) or self.project_root
            self.sidebar_dock.setWindowTitle(t("dock.file_manager_project", name=name))
            self.setWindowTitle(f"{name} - Comical Antimatter")
        else:
            self.sidebar_dock.setWindowTitle(t("dock.file_manager"))
            self.setWindowTitle("Comical Antimatter")
        self.sidebar_dock.toggleViewAction().setText(t("dock.file_manager"))

    def retranslate_ui(self):
        set_language(self.settings["language"])
        self.title_label.setText(t("welcome.title"))
        self.start_label.setText(t("welcome.subtitle"))
        self.footer_label2.setText(t("welcome.footer"))
        self._update_window_title()
        self._setup_menubar()

    def handle_startup_arguments(self):
        if len(sys.argv) > 1:
            for arg in sys.argv[1:]:
                resolved_path = os.path.abspath(arg)
                if os.path.isdir(resolved_path):
                    self.load_project_folder(resolved_path)
                    self.sidebar_dock.show()
                elif os.path.isfile(resolved_path):
                    parent_dir = str(Path(resolved_path).parent)
                    self.load_project_folder(parent_dir)
                    self.open_file_by_path(resolved_path)

    def load_project_folder(self, folder):
        self.project_root = folder
        self.file_model.setRootPath(folder)
        self.tree.setModel(self.file_model)
        self.tree.setRootIndex(self.file_model.index(folder))
        for col in range(1, 4):
            self.tree.setColumnHidden(col, True)
        self._update_window_title()

    def open_project_folder(self):
        folder = QFileDialog.getExistingDirectory(self, t("dialog.open_folder"), QDir.homePath())
        if folder:
            self.load_project_folder(folder)
            self.sidebar_dock.show()

    def get_project_root(self):
        return self.project_root

    def _show_tree_context_menu(self, position):
        index = self.tree.indexAt(position)
        path = self.file_model.filePath(index) if index.isValid() else (self.get_project_root() or QDir.currentPath())
        is_dir = self.file_model.isDir(index) if index.isValid() else True

        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setStyleSheet(theme.context_menu)

        act_new_file = menu.addAction(t("tree.new_file"))
        act_new_folder = menu.addAction(t("tree.new_folder"))
        menu.addSeparator()

        act_copy = None
        act_paste = None
        act_duplicate = None
        act_rename = None
        act_delete = None

        if index.isValid():
            act_copy = menu.addAction(t("tree.copy"))
            act_duplicate = menu.addAction(t("tree.duplicate"))

        target_folder = path if is_dir else str(Path(path).parent)
        if self.copied_path and os.path.exists(self.copied_path):
            act_paste = menu.addAction(t("tree.paste"))

        if index.isValid():
            menu.addSeparator()
            act_rename = menu.addAction(t("tree.rename"))
            act_delete = menu.addAction(t("tree.delete"))

        menu.addSeparator()
        act_reveal = menu.addAction(t("tree.show_in_explorer"))

        action = menu.exec(self.tree.viewport().mapToGlobal(position))

        if action is None:
            return
        if action == act_new_file:
            self._tree_create_file(target_folder)
        elif action == act_new_folder:
            self._tree_create_folder(target_folder)
        elif action == act_copy and path:
            self.copied_path = path
        elif action == act_paste:
            self._tree_paste_item(target_folder)
        elif action == act_duplicate and path:
            self._tree_duplicate_item(path)
        elif action == act_rename and path:
            self._tree_rename_item(path)
        elif action == act_delete and path:
            self._tree_delete_item(path)
        elif action == act_reveal:
            self._tree_show_in_explorer(path or target_folder)

    def _tree_create_file(self, parent_dir):
        name, ok = QInputDialog.getText(self, t("tree.new_file"), t("tree.new_file.prompt"))
        if ok and name.strip():
            target = os.path.join(parent_dir, name.strip())
            try:
                open(target, "x", encoding="utf-8").close()
            except Exception as e:
                QMessageBox.critical(self, t("common.error"), t("tree.err.create_file", err=e))

    def _tree_create_folder(self, parent_dir):
        name, ok = QInputDialog.getText(self, t("tree.new_folder"), t("tree.new_folder.prompt"))
        if ok and name.strip():
            target = os.path.join(parent_dir, name.strip())
            try:
                os.makedirs(target, exist_ok=True)
            except Exception as e:
                QMessageBox.critical(self, t("common.error"), t("tree.err.create_folder", err=e))

    def _tree_paste_item(self, target_folder):
        if not self.copied_path or not os.path.exists(self.copied_path):
            return
        src = Path(self.copied_path)
        dest = Path(target_folder) / src.name

        counter = 1
        while dest.exists():
            dest = Path(target_folder) / f"{src.stem}_copy{counter}{src.suffix}"
            counter += 1

        try:
            if src.is_dir():
                shutil.copytree(src, dest)
            else:
                shutil.copy2(src, dest)
        except Exception as e:
            QMessageBox.critical(self, t("common.error"), t("tree.err.paste", err=e))

    def _tree_duplicate_item(self, path):
        src = Path(path)
        parent = src.parent
        dest = parent / f"{src.stem}_copy{src.suffix}"

        counter = 1
        while dest.exists():
            dest = parent / f"{src.stem}_copy{counter}{src.suffix}"
            counter += 1

        try:
            if src.is_dir():
                shutil.copytree(src, dest)
            else:
                shutil.copy2(src, dest)
        except Exception as e:
            QMessageBox.critical(self, t("common.error"), t("tree.err.duplicate", err=e))

    def _tree_rename_item(self, old_path):
        p = Path(old_path)
        new_name, ok = QInputDialog.getText(self, t("tree.rename"), t("tree.rename.prompt"), text=p.name)
        if ok and new_name.strip() and new_name.strip() != p.name:
            new_path = p.parent / new_name.strip()
            try:
                if os.path.lexists(new_path) and not os.path.samefile(old_path, new_path):
                    raise FileExistsError(str(new_path))
                os.rename(old_path, new_path)
                self._retarget_tabs(old_path, str(new_path))
            except Exception as e:
                QMessageBox.critical(self, t("common.error"), t("tree.err.rename", err=e))

    def _retarget_tabs(self, old, new):
        for widget, data in list(self.tabs_data.items()):
            if not data["path"]:
                continue
            try:
                rest = Path(data["path"]).relative_to(old)
            except ValueError:
                continue
            data["path"] = str(Path(new) / rest)
            data["title"] = Path(data["path"]).name
            self.tabs.setTabText(self.tabs.indexOf(widget),
                                 ("• " if data["modified"] else "") + data["title"])
            widget.set_file_path(data["path"])
            widget.start_lsp(data["path"])

    def _tree_delete_item(self, path):
        reply = QMessageBox.question(
            self, t("tree.delete.title"), t("tree.delete.body", path=path),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                # Keep open buffers, flagged unsaved so they are not lost silently.
                for widget, data in list(self.tabs_data.items()):
                    if data["path"] and (Path(data["path"]) == Path(path) or Path(path) in Path(data["path"]).parents):
                        self.mark_tab_modified(widget)
            except Exception as e:
                QMessageBox.critical(self, t("common.error"), t("tree.err.delete", err=e))

    def _tree_show_in_explorer(self, path):
        if platform.system() == "Windows":
            subprocess.run(["explorer", "/select,", os.path.normpath(path)])
        else:
            parent_dir = os.path.dirname(path) if os.path.isfile(path) else path
            QDesktopServices.openUrl(QUrl.fromLocalFile(parent_dir))

    def _on_tree_double_clicked(self, index):
        file_path = self.file_model.filePath(index)
        if not self.file_model.isDir(index):
            self.open_file_by_path(file_path)

    def open_file_by_path(self, path):
        for widget, data in self.tabs_data.items():
            if data.get("path") == path:
                self.tabs.setCurrentWidget(widget)
                self.stack.setCurrentIndex(1)
                return

        encoding = "utf-8"
        try:
            try:
                with open(path, "r", encoding=encoding) as f:
                    content = f.read()
                    seen = f.newlines
            except UnicodeDecodeError:
                encoding, ok = QInputDialog.getItem(
                    self, "Encoding", "Not UTF-8. Open as:", ["latin-1", "utf-16", "cp1252"], 0, False)
                if not ok:
                    return
                with open(path, "r", encoding=encoding) as f:
                    content = f.read()
                    seen = f.newlines
        except Exception as e:
            QMessageBox.critical(self, t("dialog.open_error.title"), t("dialog.open_error.body", err=e))
            return

        filename = Path(path).name
        editor = self.create_new_tab(title=filename, content=content, file_path=path)
        self.tabs_data[editor]["encoding"] = encoding
        # Remember the line ending so saving does not convert the file.
        self.tabs_data[editor]["newline"] = seen[0] if isinstance(seen, tuple) else seen

    def _setup_menubar(self):
        menubar = self.menuBar()
        menubar.clear()
        menubar.setStyleSheet(theme.menubar)

        file_menu = menubar.addMenu(t("menu.file"))
        file_menu.addAction(t("menu.file.new"), self.new_file)
        file_menu.addAction(t("menu.file.open"), self.open_file)
        file_menu.addAction(t("menu.file.open_folder"), self.open_project_folder)
        file_menu.addSeparator()
        file_menu.addAction(t("menu.file.save"), self.save_file)
        file_menu.addAction(t("menu.file.save_as"), self.save_file_as)
        file_menu.addSeparator()
        file_menu.addAction(t("menu.file.close_tab"), self.close_current_tab)

        features.add_menu(self, menubar)

        view_menu = menubar.addMenu(t("menu.view"))
        view_menu.addAction(self.sidebar_dock.toggleViewAction())
        if not task.is_sandboxed():
            view_menu.addAction(t("menu.view.toggle_terminal"), self.toggle_terminal)

        task_menu = menubar.addMenu(t("menu.task"))
        if not task.is_sandboxed():
            task_menu.addAction(t("menu.task.run"), self.Drun)
            task_menu.addAction(t("menu.task.build"), task.compile)
        task_menu.addAction(t("menu.task.issues"), self.issues)

        tools_menu = menubar.addMenu(t("menu.tools"))
        if not task.is_sandboxed():
            tools_menu.addAction(t("menu.tools.venv"), util.project)
            tools_menu.addAction(t("menu.tools.updates"), util.update)
            tools_menu.addSeparator()
        if self.settings.get("discord_rpc", True):
            tools_menu.addAction(t("menu.tools.rpc_reset"), discord.init_discord)
            tools_menu.addAction(t("menu.tools.rpc_custom"), discord.custom)
            tools_menu.addSeparator()
        tools_menu.addAction(t("menu.tools.preferences"), self.open_preferences)
        tools_menu.addSeparator()
        tools_menu.addAction(t("menu.tools.docs"), util.docs)
        tools_menu.addAction(t("menu.tools.about"), util.about)

        if not task.is_sandboxed():
            git_menu = menubar.addMenu(t("menu.git"))
            git_menu.addAction(t("menu.git.dashboard"), lambda: git.open_git_manager(self))

    def _setup_shortcuts(self):
        if not task.is_sandboxed():
            binds = [
                ("Ctrl+S", self.save_file),
                ("Ctrl+Shift+S", self.save_file_as),
                ("Ctrl+O", self.open_file),
                ("Ctrl+N", self.new_file),
                ("Ctrl+W", self.close_current_tab),
                ("Ctrl+Tab", self.cycle_next_tab),
                ("F5", self.Drun),
                ("Ctrl+F5", task.compile),
                ("Ctrl+I", self.issues),
                ("Ctrl+B", self.toggle_sidebar),
                ("Ctrl+F", lambda: self._ed(lambda ed: ed.open_find(False))),
                ("Ctrl+R", lambda: self._ed(lambda ed: ed.open_find(True))),
                ("F1", util.docs),
                ("Ctrl+T", self.toggle_terminal),
                ("Ctrl+G", lambda: git.open_git_manager(self)),
                ("F2", util.about),
                ("Ctrl+,", self.open_preferences),
                ("Ctrl+Shift+O", self.open_project_folder)
            ]
        else:
            binds = [
                ("Ctrl+S", self.save_file),
                ("Ctrl+Shift+S", self.save_file_as),
                ("Ctrl+O", self.open_file),
                ("Ctrl+N", self.new_file),
                ("Ctrl+W", self.close_current_tab),
                ("Ctrl+Tab", self.cycle_next_tab),
                ("Ctrl+I", self.issues),
                ("Ctrl+B", self.toggle_sidebar),
                ("Ctrl+F", lambda: self._ed(lambda ed: ed.open_find(False))),
                ("Ctrl+R", lambda: self._ed(lambda ed: ed.open_find(True))),
                ("F1", util.docs),
                ("F2", util.about),
                ("Ctrl+,", self.open_preferences),
                ("Ctrl+Shift+O", self.open_project_folder)
            ]
        for seq, fn in binds:
            action = QAction(self)
            action.setShortcut(QKeySequence(seq))
            action.triggered.connect(fn)
            self.addAction(action)

    def _ed(self, fn):
        ed = self.get_current_editor()
        if ed:
            fn(ed)

    def toggle_sidebar(self):
        if self.sidebar_dock.isVisible():
            self.sidebar_dock.hide()
        else:
            self.sidebar_dock.show()

    def get_current_editor(self):
        widget = self.tabs.currentWidget()
        if widget and widget in self.tabs_data:
            return self.tabs_data[widget]["editor"]
        return None

    def get_current_path(self):
        widget = self.tabs.currentWidget()
        if widget and widget in self.tabs_data:
            return self.tabs_data[widget]["path"]
        return None

    def create_new_tab(self, title=None, content="", file_path=None):
        if title is None:
            title = t("tab.untitled")
        editor = codeview.AntimatterEditor()

        if file_path and hasattr(editor, "set_file_path"):
            editor.set_file_path(file_path)

        editor.apply_settings(self.settings)
        index = self.tabs.addTab(editor, title)

        close_btn = QPushButton("×")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet(theme.close)
        close_btn.clicked.connect(lambda: self.close_tab_by_widget(editor))
        self.tabs.tabBar().setTabButton(index, self.tabs.tabBar().ButtonPosition.RightSide, close_btn)

        self.tabs_data[editor] = {
            "editor": editor,
            "path": file_path,
            "title": title,
            "modified": False,
            "mtime": features.stamp(file_path)
        }

        if content:
            editor.insert("0.0", content)

        editor.text.document().setModified(False)
        editor.text.textChanged.connect(lambda: self.mark_tab_modified(editor))

        if file_path and hasattr(editor, "start_lsp"):
            editor.start_lsp(file_path)

        self.stack.setCurrentIndex(1)
        self.tabs.setCurrentIndex(index)

        if file_path and not discord.is_custom:
            discord.update_rpc(file_path, is_file_path=True)
        elif not discord.is_custom:
            discord.update_rpc(None)

        return editor

    def open_preferences(self):
        dlg = preferences.PreferencesDialog(self.settings, self)
        if not dlg.exec():
            return
        old = self.settings
        self.settings = dlg.result_settings
        settings.save(self.settings)
        self.apply_settings(old)

    def apply_settings(self, old):
        if old.get("language") != self.settings.get("language"):
            self.retranslate_ui()

        for editor in list(self.tabs_data):
            editor.apply_settings(self.settings)
            if not self.settings["lsp_enabled"]:
                editor.stop_lsp()
            elif not old["lsp_enabled"] and editor._current_file_path \
                    and editor._current_file_path.lower().endswith(".py"):
                editor.start_lsp(editor._current_file_path)

        if old["discord_rpc"] != self.settings["discord_rpc"]:
            if self.settings["discord_rpc"]:
                discord.init_discord()
            else:
                discord.disconnect()

    def mark_tab_modified(self, editor):
        if editor in self.tabs_data and not self.tabs_data[editor]["modified"]:
            self.tabs_data[editor]["modified"] = True
            idx = self.tabs.indexOf(editor)
            title = self.tabs_data[editor]["title"]
            self.tabs.setTabText(idx, f"• {title}")

    def mark_tab_saved(self, editor):
        if editor in self.tabs_data:
            self.tabs_data[editor]["modified"] = False
            self.tabs_data[editor]["mtime"] = features.stamp(self.tabs_data[editor]["path"])
            idx = self.tabs.indexOf(editor)
            title = self.tabs_data[editor]["title"]
            self.tabs.setTabText(idx, title)

    def _on_tab_changed(self, index):
        editor = self.get_current_editor()
        if not editor:
            discord.update_rpc(None)
            return
        path = self.tabs_data[editor]["path"]

        if path and not discord.is_custom:
            discord.update_rpc(path, is_file_path=True)
        elif not discord.is_custom:
            discord.update_rpc(None)

    def close_tab_by_widget(self, widget):
        idx = self.tabs.indexOf(widget)
        if idx != -1:
            self.close_tab_by_index(idx)

    def _confirm_discard(self, widget):
        data = self.tabs_data.get(widget)
        if not data or not data["modified"]:
            return True
        self.tabs.setCurrentWidget(widget)
        answer = QMessageBox.question(
            self,
            t("dialog.unsaved.title"),
            t("dialog.unsaved.body", title=data["title"]),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def close_tab_by_index(self, index):
        widget = self.tabs.widget(index)
        if not self._confirm_discard(widget):
            return
        widget.shutdown()
        if widget in self.tabs_data:
            del self.tabs_data[widget]
        self.tabs.removeTab(index)
        widget.deleteLater()
        if self.tabs.count() == 0:
            self.stack.setCurrentIndex(0)
            discord.update_rpc(None)

    def close_current_tab(self):
        if self.tabs.count() > 0:
            self.close_tab_by_index(self.tabs.currentIndex())

    def cycle_next_tab(self):
        count = self.tabs.count()
        if count > 1:
            next_idx = (self.tabs.currentIndex() + 1) % count
            self.tabs.setCurrentIndex(next_idx)

    def do_undo(self):
        ed = self.get_current_editor()
        if ed:
            ed.text.undo()

    def do_redo(self):
        ed = self.get_current_editor()
        if ed:
            ed.text.redo()

    def new_file(self):
        self.create_new_tab(title=t("tab.untitled"))

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, t("dialog.open_file"), "", "Python (*.py);;Markdown (*.md);;Text (*.txt);;All files (*)"
        )
        if not path:
            return
        self.open_file_by_path(path)

    def save_file_as(self):
        EXTENSION_MAP = {
            "Python (*.py)": ".py",
            "Markdown (*.md)": ".md",
            "Text (*.txt)": ".txt",
        }
        editor = self.get_current_editor()
        if not editor:
            return False

        filters = "Python (*.py);;Markdown (*.md);;Text (*.txt);;All files (*)"
        path2, selected_filter = QFileDialog.getSaveFileName(self, t("dialog.save_file"), "", filters)
        if not path2:
            return False

        file_path = Path(path2)
        if not file_path.suffix:
            ext = EXTENSION_MAP.get(selected_filter, "")
            if ext:
                file_path = file_path.with_suffix(ext)

        path2 = str(file_path)

        try:
            content = editor.get()
            features.write_file(path2, content, self.tabs_data[editor])

            filename = file_path.name
            self.tabs_data[editor]["path"] = path2
            self.tabs_data[editor]["title"] = filename
            self.mark_tab_saved(editor)
            if hasattr(editor, "start_lsp"):
                editor.start_lsp(path2)
            if hasattr(editor, "set_file_path"):
                editor.set_file_path(path2)
            discord.update_rpc(filename)
            return True
        except Exception as e:
            QMessageBox.critical(self, t("dialog.save_error.title"), t("dialog.save_error.body", err=e))
            return False

    def save_file(self):
        editor = self.get_current_editor()
        path = self.get_current_path()
        if not editor:
            return False
        if not path:
            return self.save_file_as()
        try:
            content = editor.get()
            features.write_file(path, content, self.tabs_data[editor])
            self.mark_tab_saved(editor)
            discord.update_rpc(Path(path).name)
        except Exception as e:
            QMessageBox.critical(self, t("dialog.save_error.title"), t("dialog.save_error.body", err=e))
            return False
        return True

    def show_terminal(self):
        if not self.terminal_container.isVisible():
            self.sidebar_was_visible = self.sidebar_dock.isVisible()
            self.stack.hide()
            self.terminal_container.show()
            self.terminal_widget.set_focus()

    def toggle_terminal(self):
        if self.terminal_container.isVisible():
            self.restore_codeview()
        else:
            self.show_terminal()

    def restore_codeview(self):
        self.terminal_container.hide()
        self.stack.show()

    def Drun(self):
        self.show_terminal()
        path3 = self.get_current_path()
        if path3 and path3.endswith(".py"):
            if not self.save_file():
                return
        else:
            path3, _ = QFileDialog.getOpenFileName(
                self, t("dialog.run_file"), "", "Python (*.py);;All files (*)"
            )
        if path3:
            cmd = f'python "{path3}"' if platform.system() == "Windows" else f"python3 {shlex.quote(path3)}"
            if hasattr(self.terminal_widget, "write"):
                self.terminal_widget.write((cmd).encode("utf-8"))
            self.terminal_widget.set_focus()

    def closeEvent(self, event):
        for widget in list(self.tabs_data):
            if not self._confirm_discard(widget):
                event.ignore()
                return
        features.save_session(self)
        for widget in list(self.tabs_data):
            widget.shutdown()
        super().closeEvent(event)

    def show_files(self):
        self.sidebar_dock.toggleViewAction()

    def issues(self):
        ed = self.get_current_editor()
        dlg = IssuesDialog(ed, self)
        dlg.exec()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setDesktopFileName("io.github.comicalsoftwares.antimatter")
    window = AntimatterApp()
    window.show()
    if window.settings["discord_rpc"]:
        discord.init_discord()
    sys.exit(app.exec())