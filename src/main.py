import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import QDir, Qt, QUrl
from PyQt6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QFileSystemModel,
    QIcon,
    QKeySequence,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QGraphicsColorizeEffect,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTabWidget,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

import build
import codeview
import discord
import git
import settings
import theme
import util
from i18n import set_language, t

BASE_DIR = util.BASE_DIR
icon_path = str(BASE_DIR / "AppIcon.png")


def _is_sandboxed() -> bool:
    return "FLATPAK_ID" in os.environ or Path("/.flatpak-info").exists()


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

        self.title_label = QLabel(t("welcome.title"))
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet(
            "color: white; font-family: 'Consolas', 'Cantarell'; font-size: 30px; font-weight: bold; background: transparent;"
        )

        center_container = QWidget()
        center_container.setStyleSheet("background: transparent;")
        center_layout = QVBoxLayout(center_container)
        center_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center_layout.setSpacing(12)
        self.start_label = QLabel(t("welcome.subtitle"), center_container)
        self.start_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.start_label.setStyleSheet(
            "color: #8a79a3; font-family: 'Consolas', 'Cantarell'; font-size: 15px; font-weight: bold; background: transparent;"
        )

        center_layout.addWidget(logo_label)
        center_layout.addWidget(self.title_label)
        center_layout.addWidget(self.start_label)
        center_layout.addSpacing(8)

        welcome_layout.addStretch()
        welcome_layout.addWidget(center_container)
        welcome_layout.addStretch()

        self.footer_label = QLabel(f"v.{util.CURRENT_VERSION}")
        self.footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_label.setStyleSheet(
            "color: #8a79a3; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;"
        )
        self.footer_label2 = QLabel(t("welcome.footer"))
        self.footer_label2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_label2.setStyleSheet(
            "color: white; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;"
        )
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
        self.project_name = None

        for col in range(1, 4):
            self.tree.setColumnHidden(col, True)

        # File Dock Sidebar
        self.sidebar_dock = QDockWidget(t("dock.file_manager"), self)
        self.sidebar_dock.setObjectName("SidebarDock")
        self.sidebar_dock.setWidget(self.tree)
        self.sidebar_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetClosable
            | QDockWidget.DockWidgetFeature.DockWidgetMovable
        )
        self.sidebar_dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )

        saved_area = self.settings.get("sidebar_area", "left")
        area = (
            Qt.DockWidgetArea.RightDockWidgetArea
            if saved_area == "right"
            else Qt.DockWidgetArea.LeftDockWidgetArea
        )
        self.addDockWidget(area, self.sidebar_dock)
        self.sidebar_dock.dockLocationChanged.connect(self._on_sidebar_location_changed)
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

        import terminal

        self.terminal_widget = terminal.AntimatterTerminal(self)
        term_layout.addWidget(self.terminal_widget)

        self.terminal_container.hide()
        self.central_layout.addWidget(self.terminal_container)

        self.sidebar_was_visible = True

        self._update_window_title()
        self._setup_menubar()
        self._setup_shortcuts()
        self.handle_startup_arguments()

    def _on_sidebar_location_changed(self, area):
        if area == Qt.DockWidgetArea.RightDockWidgetArea:
            self.settings["sidebar_area"] = "right"
        elif area == Qt.DockWidgetArea.LeftDockWidgetArea:
            self.settings["sidebar_area"] = "left"
        else:
            return
        settings.save(self.settings)

    def _update_window_title(self):
        if self.project_root:
            self.project_name = (
                os.path.basename(self.project_root.rstrip(os.sep)) or self.project_root
            )
            self.sidebar_dock.setWindowTitle(
                t("dock.file_manager_project", name=self.project_name)
            )
            self.setWindowTitle(f"{self.project_name} - Comical Antimatter")
            discord.update_rpc(project=self.project_name)
        else:
            self.project_name = None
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
        folder = QFileDialog.getExistingDirectory(
            self, t("dialog.open_folder"), QDir.homePath()
        )
        if folder:
            self.load_project_folder(folder)
            if self.settings.get("sidebar_visible", True):
                self.sidebar_dock.show()

    def get_project_root(self):
        return self.project_root

    def _show_tree_context_menu(self, position):
        index = self.tree.indexAt(position)
        path = (
            self.file_model.filePath(index) if index.isValid() else QDir.currentPath()
        )
        is_dir = self.file_model.isDir(index) if index.isValid() else True

        menu = QMenu(self)
        menu.setWindowFlags(
            menu.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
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

        act_reformat = None
        if index.isValid() and (is_dir or path.lower().endswith(".py")):
            menu.addSeparator()
            act_reformat = menu.addAction(t("menu.task.reformat").partition("\t")[0])

        menu.addSeparator()
        act_reveal = menu.addAction(t("tree.show_in_explorer"))

        action = menu.exec(self.tree.viewport().mapToGlobal(position))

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
        elif act_reformat and action == act_reformat and path:
            if is_dir:
                self._reformat_directory(path)
            else:
                self._reformat_path_on_disk(path)
        elif action == act_reveal:
            self._tree_show_in_explorer(path or target_folder)

    def _tree_create_file(self, parent_dir):
        name, ok = QInputDialog.getText(
            self, t("tree.new_file"), t("tree.new_file.prompt")
        )
        if ok and name.strip():
            target = os.path.join(parent_dir, name.strip())
            try:
                open(target, "w", encoding="utf-8").close()
            except Exception as e:
                QMessageBox.critical(
                    self, t("common.error"), t("tree.err.create_file", err=e)
                )

    def _tree_create_folder(self, parent_dir):
        name, ok = QInputDialog.getText(
            self, t("tree.new_folder"), t("tree.new_folder.prompt")
        )
        if ok and name.strip():
            target = os.path.join(parent_dir, name.strip())
            try:
                os.makedirs(target, exist_ok=True)
            except Exception as e:
                QMessageBox.critical(
                    self, t("common.error"), t("tree.err.create_folder", err=e)
                )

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
            QMessageBox.critical(
                self, t("common.error"), t("tree.err.duplicate", err=e)
            )

    def _tree_rename_item(self, old_path):
        p = Path(old_path)
        new_name, ok = QInputDialog.getText(
            self, t("tree.rename"), t("tree.rename.prompt"), text=p.name
        )
        if ok and new_name.strip() and new_name.strip() != p.name:
            new_path = p.parent / new_name.strip()
            try:
                os.rename(old_path, new_path)
            except Exception as e:
                QMessageBox.critical(
                    self, t("common.error"), t("tree.err.rename", err=e)
                )

    def _tree_delete_item(self, path):
        reply = QMessageBox.question(
            self,
            t("tree.delete.title"),
            t("tree.delete.body", path=path),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
            except Exception as e:
                QMessageBox.critical(
                    self, t("common.error"), t("tree.err.delete", err=e)
                )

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

        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            QMessageBox.critical(
                self, t("dialog.open_error.title"), t("dialog.open_error.body", err=e)
            )
            return

        filename = Path(path).name
        self.create_new_tab(title=filename, content=content, file_path=path)

    def _add_menu_action(self, menu, key, callback, shortcut=None):
        label = t(key).partition("\t")[0]
        action = menu.addAction(label, callback)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        return action

    def _ensure_menu_shortcut_space(self, menu):
        metrics = menu.fontMetrics()
        required_width = 0
        has_shortcut = False
        for action in menu.actions():
            if action.isSeparator():
                continue
            row_width = metrics.horizontalAdvance(action.text().partition("\t")[0])
            shortcut = action.shortcut().toString()
            if shortcut:
                has_shortcut = True
                row_width += metrics.horizontalAdvance(shortcut) + 12
            required_width = max(required_width, row_width)

        if has_shortcut:
            required_width += 48
            menu.setMinimumWidth(max(menu.minimumWidth(), required_width))

    def _setup_menubar(self):
        menubar = self.menuBar()
        menubar.clear()
        menubar.setStyleSheet(theme.menubar)

        file_menu = menubar.addMenu(t("menu.file"))
        self._add_menu_action(file_menu, "menu.file.new", self.new_file, "Ctrl+N")
        self._add_menu_action(file_menu, "menu.file.open", self.open_file, "Ctrl+O")
        self._add_menu_action(
            file_menu, "menu.file.open_folder", self.open_project_folder, "Ctrl+Shift+O"
        )
        file_menu.addSeparator()
        self._add_menu_action(file_menu, "menu.file.save", self.save_file, "Ctrl+S")
        self._add_menu_action(
            file_menu, "menu.file.save_as", self.save_file_as, "Ctrl+Shift+S"
        )
        file_menu.addSeparator()
        self._add_menu_action(
            file_menu, "menu.file.close_tab", self.close_current_tab, "Ctrl+W"
        )

        view_menu = menubar.addMenu(t("menu.view"))
        view_menu.addAction(self.sidebar_dock.toggleViewAction())
        if not build.is_sandboxed():
            self._add_menu_action(
                view_menu, "menu.view.toggle_terminal", self.toggle_terminal, "Ctrl+T"
            )

        task_menu = menubar.addMenu(t("menu.task"))
        if not build.is_sandboxed():
            self._add_menu_action(task_menu, "menu.task.run", self.Drun, "F5")
            build_menu = menubar.addMenu(t("menu.build"))
            self._add_menu_action(
                build_menu,
                "menu.task.build",
                lambda: build.open_builder(self),
                "Ctrl+Shift+B",
            )
            self._add_menu_action(
                build_menu,
                "menu.build.new_template",
                lambda: build.open_builder(self).create_template(),
            )
            self._add_menu_action(
                build_menu,
                "menu.build.edit_template",
                lambda: build.open_builder(self).edit_template(),
            )

        self._add_menu_action(task_menu, "menu.task.issues", self.issues, "Ctrl+I")
        self._add_menu_action(
            task_menu, "menu.task.reformat", self.reformat_code, "Ctrl+Shift+R"
        )
        self._add_menu_action(
            task_menu, "menu.task.symbol", self.rename_symbol, "Ctrl+Shift+H"
        )
        self._add_menu_action(
            task_menu, "menu.task.superfind", self.find_in_project, "Ctrl+Shift+F"
        )

        tools_menu = menubar.addMenu(t("menu.tools"))
        if not build.is_sandboxed():
            self._add_menu_action(tools_menu, "menu.tools.venv", util.project)
            self._add_menu_action(tools_menu, "menu.tools.updates", util.update)
            tools_menu.addSeparator()
        if self.settings.get("discord_rpc", True):
            self._add_menu_action(
                tools_menu, "menu.tools.rpc_reset", discord.init_discord
            )
            self._add_menu_action(tools_menu, "menu.tools.rpc_custom", discord.custom)
            tools_menu.addSeparator()
        self._add_menu_action(
            tools_menu, "menu.tools.preferences", self.open_preferences, "Ctrl+,"
        )
        tools_menu.addSeparator()
        self._add_menu_action(tools_menu, "menu.tools.docs", util.docs, "F1")
        self._add_menu_action(tools_menu, "menu.tools.about", util.about, "F2")

        if not build.is_sandboxed():
            git_menu = menubar.addMenu(t("menu.git"))
            self._add_menu_action(
                git_menu,
                "menu.git.dashboard",
                lambda: git.open_git_manager(self),
                "Ctrl+G",
            )

        for menu_action in menubar.actions():
            menu = menu_action.menu()
            if menu:
                self._ensure_menu_shortcut_space(menu)

    def _setup_shortcuts(self):
        binds = [
            ("Ctrl+Tab", self.cycle_next_tab),
            ("Ctrl+B", self.toggle_sidebar),
            ("Ctrl+F", lambda: self._ed(lambda ed: ed.open_find(False))),
            ("Ctrl+R", lambda: self._ed(lambda ed: ed.open_find(True))),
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
        self.tabs.tabBar().setTabButton(
            index, self.tabs.tabBar().ButtonPosition.RightSide, close_btn
        )

        self.tabs_data[editor] = {
            "editor": editor,
            "path": file_path,
            "title": title,
            "modified": False,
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
            discord.update_rpc(file_path, is_file_path=True, project=self.project_name)
        elif not discord.is_custom:
            discord.update_rpc(None, project=self.project_name)

        return editor

    def open_preferences(self):
        import preferences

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
            elif (
                not old["lsp_enabled"]
                and editor._current_file_path
                and editor._current_file_path.lower().endswith(".py")
            ):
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
            idx = self.tabs.indexOf(editor)
            title = self.tabs_data[editor]["title"]
            self.tabs.setTabText(idx, title)

    def _on_tab_changed(self, index):
        editor = self.get_current_editor()
        if not editor:
            discord.update_rpc(None, project=self.project_name)
            return
        path = self.tabs_data[editor]["path"]

        if path and not discord.is_custom:
            discord.update_rpc(path, is_file_path=True, project=self.project_name)
        elif not discord.is_custom:
            discord.update_rpc(None, project=self.project_name)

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
            self,
            t("dialog.open_file"),
            "",
            "Python (*.py);;Markdown (*.md);;Text (*.txt);;All files (*.*)",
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

        filters = "Python (*.py);;Markdown (*.md);;Text (*.txt);;All files (*.*)"
        path2, selected_filter = QFileDialog.getSaveFileName(
            self, t("dialog.save_file"), "", filters
        )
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
            with open(path2, "w", encoding="utf-8") as f:
                f.write(content)
            self.mark_tab_saved(editor)
            if not discord.is_custom:
                discord.update_rpc(
                    Path(path2).name, is_file_path=False, project=self.project_name
                )
            return True
        except Exception as e:
            QMessageBox.critical(
                self, t("dialog.save_error.title"), t("dialog.save_error.body", err=e)
            )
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
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.mark_tab_saved(editor)
            if not discord.is_custom:
                discord.update_rpc(
                    Path(path).name, is_file_path=False, project=self.project_name
                )
        except Exception as e:
            QMessageBox.critical(
                self, t("dialog.save_error.title"), t("dialog.save_error.body", err=e)
            )
            return False
        return True

    def find_in_project(self):
        if not self.project_root or not os.path.isdir(self.project_root):
            QMessageBox.information(self, t("common.error"), t("dialog.open_folder"))
            return
        ed = self.get_current_editor()
        initial = ""
        if ed and ed.text.textCursor().hasSelection():
            sel = ed.text.textCursor().selectedText()
            if "\u2029" not in sel:
                initial = sel
        dlg = codeview.ProjectFindReplaceDialog(
            self, initial_query=initial, parent=self
        )
        dlg.exec()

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
        path3, _ = QFileDialog.getOpenFileName(
            self, t("dialog.run_file"), "", "Python (*.py);;All files (*.*)"
        )
        if path3:
            cmd = (
                f'python "{path3}"\n'
                if platform.system() == "Windows"
                else f'python3 "{path3}"\n'
            )
            if hasattr(self.terminal_widget, "write"):
                self.terminal_widget.write(cmd.encode("utf-8"))
            self.terminal_widget.set_focus()

    def closeEvent(self, event):
        for widget in list(self.tabs_data):
            if not self._confirm_discard(widget):
                event.ignore()
                return
        for widget in list(self.tabs_data):
            widget.shutdown()

        area = self.dockWidgetArea(self.sidebar_dock)
        if area in (
            Qt.DockWidgetArea.LeftDockWidgetArea,
            Qt.DockWidgetArea.RightDockWidgetArea,
        ):
            self.settings["sidebar_area"] = (
                "right" if area == Qt.DockWidgetArea.RightDockWidgetArea else "left"
            )
            settings.save(self.settings)

        settings.save(self.settings)

        discord.disconnect()
        super().closeEvent(event)

    def show_files(self):
        self.toggle_sidebar()

    def issues(self):
        from issues import IssuesDialog

        ed = self.get_current_editor()
        dlg = IssuesDialog(ed, self)
        dlg.exec()

    def rename_symbol(self):
        ed = self.get_current_editor()
        if ed:
            ed.rename_symbol()

    def apply_edits_to_file(self, file_path, edits):
        for data in self.tabs_data.values():
            p = data.get("path")
            if p and os.path.abspath(p) == file_path:
                data["editor"]._apply_text_edits(edits)
                return

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines(keepends=True)

            ordered = sorted(
                edits,
                key=lambda e: (
                    e["range"]["start"]["line"],
                    e["range"]["start"]["character"],
                ),
                reverse=True,
            )
            for ed in ordered:
                s = ed["range"]["start"]
                e = ed["range"]["end"]
                new_text = ed.get("newText", "")
                if s["line"] == e["line"]:
                    line_str = lines[s["line"]]
                    lines[s["line"]] = (
                        line_str[: s["character"]]
                        + new_text
                        + line_str[e["character"] :]
                    )
                else:
                    first = lines[s["line"]][: s["character"]]
                    last = lines[e["line"]][e["character"] :]
                    lines[s["line"] : e["line"] + 1] = [first + new_text + last]

            with open(file_path, "w", encoding="utf-8") as f:
                f.writelines(lines)
        except Exception as e:
            QMessageBox.critical(self, t("common.error"), str(e))

    def _run_ruff_format(self, target_path):
        return subprocess.run(
            [sys.executable, "-m", "ruff", "format", target_path],
            capture_output=True,
            text=True,
        )

    def _reload_open_tabs_from_disk(self, target_path=None):
        norm_target = os.path.abspath(target_path) if target_path else None
        for data in self.tabs_data.values():
            path = data.get("path")
            if not path or not os.path.exists(path):
                continue
            norm_path = os.path.abspath(path)
            if norm_target:
                if os.path.isfile(norm_target) and norm_path != norm_target:
                    continue
                if os.path.isdir(norm_target) and not norm_path.startswith(
                    norm_target + os.sep
                ):
                    continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    new_text = f.read()
                ed = data["editor"]
                if ed.get() != new_text:
                    cur = ed.text.textCursor()
                    pos = cur.position()
                    ed.text.setPlainText(new_text)
                    cur.setPosition(min(pos, len(new_text)))
                    ed.text.setTextCursor(cur)
                    self.mark_tab_saved(ed)
            except Exception:
                pass

    def reformat_code(self):
        ed = self.get_current_editor()
        path = self.get_current_path()

        if ed and path and path.lower().endswith(".py"):
            if self.project_root and os.path.isdir(self.project_root):
                box = QMessageBox(self)
                box.setWindowTitle(t("task.reformat.title"))
                box.setText(t("task.reformat.scope_prompt"))
                btn_file = box.addButton(
                    t("task.reformat.current_file"), QMessageBox.ButtonRole.AcceptRole
                )
                btn_dir = box.addButton(
                    t("task.reformat.entire_dir"), QMessageBox.ButtonRole.ActionRole
                )
                box.addButton(QMessageBox.StandardButton.Cancel)
                box.exec()
                clicked = box.clickedButton()
                if clicked == btn_file:
                    self._reformat_single_file(path)
                elif clicked == btn_dir:
                    self._reformat_directory(self.project_root)
            else:
                self._reformat_single_file(path)
            return

        target_dir = self.project_root
        if not target_dir or not os.path.isdir(target_dir):
            target_dir = QFileDialog.getExistingDirectory(
                self, t("dialog.open_folder"), QDir.homePath()
            )
        if target_dir:
            self._reformat_directory(target_dir)

    def _reformat_single_file(self, path):
        if not self.save_file():
            return
        self._reformat_path_on_disk(path)

    def _reformat_path_on_disk(self, path):
        norm = os.path.abspath(path)
        for widget, data in list(self.tabs_data.items()):
            p = data.get("path")
            if p and os.path.abspath(p) == norm and data["modified"]:
                try:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(data["editor"].get())
                    self.mark_tab_saved(data["editor"])
                except Exception as e:
                    QMessageBox.critical(self, t("common.error"), str(e))
                    return

        res = self._run_ruff_format(path)
        if res.returncode != 0:
            QMessageBox.critical(
                self, t("task.reformat.title"), res.stderr or res.stdout
            )
            return
        self._reload_open_tabs_from_disk(path)

    def _reformat_directory(self, folder):
        norm_folder = os.path.abspath(folder)
        for widget, data in list(self.tabs_data.items()):
            p = data.get("path")
            if (
                p
                and data["modified"]
                and os.path.abspath(p).startswith(norm_folder + os.sep)
            ):
                try:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(data["editor"].get())
                    self.mark_tab_saved(data["editor"])
                except Exception as e:
                    QMessageBox.critical(self, t("common.error"), str(e))
                    return

        res = self._run_ruff_format(folder)
        if res.returncode != 0:
            QMessageBox.critical(
                self, t("task.reformat.title"), res.stderr or res.stdout
            )
            return
        self._reload_open_tabs_from_disk(folder)
        QMessageBox.information(
            self,
            t("task.reformat.title"),
            (res.stdout or t("task.reformat.done")).strip(),
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setDesktopFileName("io.github.comicalsoftwares.antimatter")
    window = AntimatterApp()
    window.show()
    if window.settings["discord_rpc"]:
        discord.init_discord()
    sys.exit(app.exec())
