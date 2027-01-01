# Preferences dialog

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFontComboBox,
    QFormLayout,
    QGroupBox,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)

import theme
from i18n import SUPPORTED_LANGUAGES, t


class PreferencesDialog(QDialog):
    def __init__(self, current, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("pref.title"))
        self.setStyleSheet(theme.settings)
        self.setMinimumWidth(440)
        self.result_settings = dict(current)

        self.language_box = QComboBox()
        for code, name in SUPPORTED_LANGUAGES.items():
            self.language_box.addItem(name, code)

        self.font_box = QFontComboBox()
        self.font_box.setFontFilters(QFontComboBox.FontFilter.MonospacedFonts)

        self.font_size = QSpinBox()
        self.font_size.setRange(6, 72)

        self.tab_width = QSpinBox()
        self.tab_width.setRange(1, 8)

        self.use_spaces = QCheckBox(t("pref.use_spaces"))
        self.word_wrap = QCheckBox(t("pref.word_wrap"))
        self.show_line_numbers = QCheckBox(t("pref.show_line_numbers"))
        self.highlight_line = QCheckBox(t("pref.highlight_line"))
        self.auto_indent = QCheckBox(t("pref.auto_indent"))
        self.smooth_scroll = QCheckBox(t("pref.smooth_scroll"))

        self.discord_rpc = QCheckBox(t("pref.discord_rpc"))
        self.lsp_enabled = QCheckBox(t("pref.lsp_enabled"))

        editor_box = QGroupBox(t("pref.group.editor"))
        form = QFormLayout(editor_box)
        form.addRow(t("pref.language"), self.language_box)
        form.addRow(t("pref.font"), self.font_box)
        form.addRow(t("pref.font_size"), self.font_size)
        form.addRow(t("pref.tab_width"), self.tab_width)
        for box in (
            self.use_spaces,
            self.word_wrap,
            self.show_line_numbers,
            self.highlight_line,
            self.auto_indent,
            self.smooth_scroll,
        ):
            form.addRow(box)

        integ_box = QGroupBox(t("pref.group.integrations"))
        integ_layout = QVBoxLayout(integ_box)
        integ_layout.addWidget(self.discord_rpc)
        integ_layout.addWidget(self.lsp_enabled)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(
            lambda: QMessageBox.warning(
                self, t("pref.restart.title"), t("pref.restart.body")
            )
        )

        def _restore_defaults():
            import settings

            self.load_values(settings.DEFAULTS)

        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(
            _restore_defaults
        )

        root = QVBoxLayout(self)
        root.addWidget(editor_box)
        root.addWidget(integ_box)
        root.addWidget(buttons)

        self.load_values(current)

    def _checkboxes(self):
        return {
            "use_spaces": self.use_spaces,
            "word_wrap": self.word_wrap,
            "show_line_numbers": self.show_line_numbers,
            "highlight_line": self.highlight_line,
            "auto_indent": self.auto_indent,
            "smooth_scrolling": self.smooth_scroll,
            "discord_rpc": self.discord_rpc,
            "lsp_enabled": self.lsp_enabled,
        }

    def load_values(self, s):
        idx = self.language_box.findData(s.get("language", "en"))
        self.language_box.setCurrentIndex(max(0, idx))
        self.font_box.setCurrentFont(QFont(s["font_family"]))
        self.font_size.setValue(s["font_size"])
        self.tab_width.setValue(s["tab_width"])
        for key, box in self._checkboxes().items():
            box.setChecked(s[key])

    def accept(self):
        s = dict(self.result_settings)
        s["language"] = self.language_box.currentData()
        s["font_family"] = self.font_box.currentFont().family()
        s["font_size"] = self.font_size.value()
        s["tab_width"] = self.tab_width.value()
        for key, box in self._checkboxes().items():
            s[key] = box.isChecked()
        self.result_settings = s
        super().accept()
