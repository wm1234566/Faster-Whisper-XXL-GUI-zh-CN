"""
Model Manager dialog — extracted from gui_main.py.

This is a self-contained QDialog that lets users manage whisper models
(enable/disable, add from HF, import local, verify, delete).
It communicates with the main WhisperGUI window via ``self.parent``.
"""

import os
import sys
import shutil
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QDialog, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget,
)
from PyQt6.QtCore import Qt, QTimer, QModelIndex

from converter_utils import scan_transformers_weights
from gui_components import ModelDownloadDialog
from python_utils import enumerate_python_runtimes

MODEL_DIR_PREFIX = "faster-whisper-"

class ModelManagerDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self._loading_table = False
        self.setWindowTitle("模型管理")
        self.setModal(True)
        self.setMinimumSize(720, 720)

        layout = QVBoxLayout(self)
        info_label = QLabel(
            "启用模型以在下拉菜单中显示。内置模型也可以禁用。\n"
            "自定义模型存储在 _models/custom 文件夹中。"
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        conversion_group = QGroupBox("转换设置")
        conversion_layout = QFormLayout(conversion_group)
        self.auto_convert_checkbox = QCheckBox("自动转换 Transformers 模型")
        self.auto_convert_checkbox.setToolTip(
            "当模型仓库仅有 Transformers 权重（model.safetensors / pytorch_model.bin）时，"
            "自动将其转换为 CTranslate2（model.bin）。"
        )
        conversion_layout.addRow(self.auto_convert_checkbox)

        self.converter_python_path_input = QLineEdit()
        self.converter_python_path_input.setPlaceholderText("可选：覆盖转换器 Python")
        self.converter_python_path_input.setToolTip(
            "使用特定的 Python 进行模型转换（例如 conda 环境的 python.exe）。"
            "留空则使用当前 Python。"
        )
        self.converter_pick_button = QToolButton()
        self.converter_pick_button.setText("检测 ▾")
        self.converter_pick_button.setToolTip("从检测到的 Python 安装中选择。")
        self.converter_pick_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.converter_pick_menu = QMenu(self.converter_pick_button)
        self.converter_pick_button.setMenu(self.converter_pick_menu)
        self.converter_pick_button.setStyleSheet(
            "QToolButton { padding-right: 6px; }"
            "QToolButton::menu-indicator { image: none; width: 0px; }"
        )
        converter_browse = QPushButton("浏览")
        converter_browse.setToolTip("选择用于转换的 Python 可执行文件。")
        self.converter_python_row_widget = QWidget()
        converter_row = QHBoxLayout(self.converter_python_row_widget)
        converter_row.setContentsMargins(0, 0, 0, 0)
        converter_row.addWidget(self.converter_python_path_input)
        converter_row.addWidget(self.converter_pick_button)
        converter_row.addWidget(converter_browse)
        self.converter_python_label = QLabel("转换器 Python：")
        conversion_layout.addRow(self.converter_python_label, self.converter_python_row_widget)

        self.verify_bundle_button = QPushButton("验证 Bundle")
        self.verify_bundle_button.setToolTip("检查转换器 Bundle 是否健康。")
        self.repair_bundle_button = QPushButton("修复 Bundle")
        self.repair_bundle_button.setToolTip("删除并重新下载转换器 Bundle。")
        bundle_row = QHBoxLayout()
        bundle_row.addWidget(self.verify_bundle_button)
        bundle_row.addWidget(self.repair_bundle_button)
        bundle_row.addStretch()
        conversion_layout.addRow("转换器 Bundle：", bundle_row)
        layout.addWidget(conversion_group)

        self.table = QTableWidget(self)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["启用", "模型", "状态", "来源", "位置"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemChanged.connect(self._handle_item_changed)
        layout.addWidget(self.table)

        button_row = QHBoxLayout()
        self.add_hf_button = QPushButton("从 HF 添加...")
        self.import_button = QPushButton("导入本地...")
        self.refresh_button = QPushButton("重新扫描")
        self.verify_button = QPushButton("验证已启用")
        self.more_button = QToolButton()
        self.more_button.setText("更多 ▾")
        self.more_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        more_menu = QMenu(self.more_button)
        self.enable_all_action = more_menu.addAction("全部启用")
        self.disable_all_action = more_menu.addAction("全部禁用")
        more_menu.addSeparator()
        self.delete_selected_action = more_menu.addAction("删除所选...")
        self.more_button.setMenu(more_menu)
        self.more_button.setStyleSheet(
            "QToolButton { padding-right: 6px; }"
            "QToolButton::menu-indicator { image: none; width: 0px; }"
        )
        self.close_button = QPushButton("关闭")
        button_row.addWidget(self.add_hf_button)
        button_row.addWidget(self.import_button)
        button_row.addWidget(self.refresh_button)
        button_row.addWidget(self.verify_button)
        button_row.addWidget(self.more_button)
        button_row.addStretch()
        button_row.addWidget(self.close_button)
        layout.addLayout(button_row)

        self.add_hf_button.clicked.connect(self._add_from_hf)
        self.import_button.clicked.connect(self._import_local_model)
        self.refresh_button.clicked.connect(self._rescan_models)
        self.enable_all_action.triggered.connect(self._enable_all_models)
        self.disable_all_action.triggered.connect(self._disable_all_models)
        self.delete_selected_action.triggered.connect(self._delete_selected_models)
        self.verify_button.clicked.connect(self._verify_selected_model)
        self.close_button.clicked.connect(self.accept)
        self.auto_convert_checkbox.toggled.connect(self._save_auto_convert_setting)
        self.converter_python_path_input.textChanged.connect(self._save_converter_python_path)
        self.converter_pick_menu.aboutToShow.connect(self._populate_converter_python_menu)
        self.converter_pick_menu.triggered.connect(self._select_converter_python_action)
        converter_browse.clicked.connect(self._browse_converter_python)
        if getattr(sys, "frozen", False):
            self.converter_python_row_widget.setVisible(False)
            self.converter_python_label.setVisible(False)
            self.converter_python_hint = QLabel(
                "EXE 构建默认使用转换器 Bundle。"
            )
            self.converter_python_hint.setWordWrap(True)
            self.converter_python_hint.setStyleSheet("color: #a0a0a0;")
            self.converter_python_link = QPushButton("仍然使用自定义 Python...")
            self.converter_python_link.setFlat(True)
            self.converter_python_link.setStyleSheet(
                "QPushButton { color: #4da3ff; text-decoration: underline; border: none; padding: 0; }"
            )
            conversion_layout.addRow(self.converter_python_hint)
            conversion_layout.addRow(self.converter_python_link)
            self.converter_python_link.clicked.connect(self._show_converter_python_row)
        self.verify_bundle_button.clicked.connect(self.parent.verify_converter_bundle)
        self.repair_bundle_button.clicked.connect(self.parent.repair_converter_bundle)

        self._load_table()
        self._load_conversion_settings()
        QTimer.singleShot(0, self._clear_table_focus)

    def _clear_table_focus(self):
        self.table.setCurrentIndex(QModelIndex())
        self.table.clearSelection()
        if self.close_button:
            self.close_button.setFocus()

    def _load_conversion_settings(self):
        checkbox_settings = self.parent.settings.get("checkboxes", {})
        auto_convert = bool(checkbox_settings.get("auto_convert_transformers_checkbox", False))
        self.auto_convert_checkbox.blockSignals(True)
        self.auto_convert_checkbox.setChecked(auto_convert)
        self.auto_convert_checkbox.blockSignals(False)

        converter_path = self.parent.settings.get("converter_python_path", "")
        self.converter_python_path_input.blockSignals(True)
        self.converter_python_path_input.setText(converter_path)
        self.converter_python_path_input.blockSignals(False)

    def _save_auto_convert_setting(self, checked):
        checkbox_settings = dict(self.parent.settings.get("checkboxes", {}))
        checkbox_settings["auto_convert_transformers_checkbox"] = bool(checked)
        self.parent.settings["checkboxes"] = checkbox_settings
        self.parent.save_settings_to_file()

    def _save_converter_python_path(self):
        converter_path = self.converter_python_path_input.text().strip()
        self.parent.settings["converter_python_path"] = converter_path
        if converter_path:
            os.environ["FWHISPER_CONVERTER_PYTHON"] = converter_path
        else:
            os.environ.pop("FWHISPER_CONVERTER_PYTHON", None)
        self.parent.save_settings_to_file()

    def _browse_converter_python(self):
        start_dir = ""
        current = self.converter_python_path_input.text().strip()
        if current and os.path.isdir(current):
            start_dir = current
        elif current and os.path.isfile(current):
            start_dir = os.path.dirname(current)
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 Python 可执行文件",
            start_dir,
            "Python 可执行文件 (python.exe);;所有文件 (*.*)"
        )
        if not path:
            return
        self.converter_python_path_input.setText(path)
        self._save_converter_python_path()

    def _show_converter_python_row(self):
        if getattr(self, "converter_python_row_widget", None):
            self.converter_python_row_widget.setVisible(True)
        if getattr(self, "converter_python_label", None):
            self.converter_python_label.setVisible(True)
        if getattr(self, "converter_python_hint", None):
            self.converter_python_hint.setVisible(False)
        if getattr(self, "converter_python_link", None):
            self.converter_python_link.setVisible(False)

    def _populate_converter_python_menu(self):
        self.converter_pick_menu.clear()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            runtimes = enumerate_python_runtimes()
        finally:
            QApplication.restoreOverrideCursor()
        items = []
        for runtime in runtimes:
            exe = runtime.get("executable")
            version = runtime.get("version") or "unknown"
            if not exe:
                continue
            label = f"Python {version} - {exe}"
            if getattr(sys, "frozen", False):
                try:
                    if os.path.abspath(exe) == os.path.abspath(sys.executable):
                        label = f"打包 (EXE) - Python {version} - {exe}"
                except Exception:
                    pass
            items.append((label, exe))
        if not items:
            action = self.converter_pick_menu.addAction("未找到 Python 安装")
            action.setEnabled(False)
            return
        for label, exe in items:
            action = self.converter_pick_menu.addAction(label)
            action.setData(exe)

    def _select_converter_python_action(self, action):
        path = action.data()
        if not path:
            return
        self.converter_python_path_input.setText(str(path))
        self._save_converter_python_path()

    def _sorted_entries(self):
        priority = {
            "builtin": 0,
            "hf": 1,
            "local": 2,
        }
        entries = list(self.parent._get_models_registry())
        return sorted(
            entries,
            key=lambda entry: (
                priority.get(entry.get("source", "unknown"), 99),
                (entry.get("display_name") or entry.get("name") or "").lower(),
            ),
        )

    def _load_table(self):
        entries = self._sorted_entries()
        self._loading_table = True
        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            enabled_item = QTableWidgetItem()
            enabled_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            enabled_item.setCheckState(Qt.CheckState.Checked if entry.get("enabled") else Qt.CheckState.Unchecked)
            enabled_item.setData(Qt.ItemDataRole.UserRole, entry.get("name"))
            self.table.setItem(row, 0, enabled_item)

            display_name = entry.get("display_name") or entry.get("name") or ""
            name_item = QTableWidgetItem(display_name)
            name_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            tooltip_parts = [f"内部名称: {entry.get('name', '')}"]
            if entry.get("repo_id"):
                tooltip_parts.append(f"仓库: {entry.get('repo_id')}")
            name_item.setToolTip("\n".join(part for part in tooltip_parts if part))
            self.table.setItem(row, 1, name_item)

            status_value = entry.get("verify_status")
            status_label = "未知"
            if status_value == "ok":
                status_label = "正常"
            elif status_value == "failed":
                status_label = "失败"
            elif status_value == "missing":
                status_label = "未下载"
            elif status_value == "skipped":
                status_label = "已跳过"
            status_item = QTableWidgetItem(status_label)
            status_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if entry.get("verify_message"):
                status_item.setToolTip(entry.get("verify_message"))
            self.table.setItem(row, 2, status_item)

            source_value = entry.get("source", "unknown")
            source_label = {
                "builtin": "内置",
                "hf": "HF",
                "local": "本地",
            }.get(source_value, "未知")
            source_item = QTableWidgetItem(source_label)
            source_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, 3, source_item)

            location_label = "自定义" if entry.get("root") == "custom" else "默认"
            location_item = QTableWidgetItem(location_label)
            location_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, 4, location_item)
        self._loading_table = False

    def _handle_item_changed(self, item):
        if self._loading_table or item.column() != 0:
            return
        model_name = item.data(Qt.ItemDataRole.UserRole)
        entry = self.parent._find_model_entry(model_name)
        if not entry:
            return
        new_enabled = item.checkState() == Qt.CheckState.Checked
        if not new_enabled:
            enabled_count = sum(1 for e in self.parent._get_models_registry() if e.get("enabled"))
            if enabled_count <= 1:
                QMessageBox.information(
                    self,
                    "需要模型",
                    "至少需要保留一个模型启用。",
                )
                self._loading_table = True
                item.setCheckState(Qt.CheckState.Checked)
                self._loading_table = False
                return
        entry["enabled"] = new_enabled
        self.parent._models_registry_dirty = True

    def _add_from_hf(self):
        repo_text, ok = QInputDialog.getText(
            self,
            "从 Hugging Face 添加模型",
            "输入 Hugging Face 仓库 ID 或 URL：",
        )
        if not ok or not repo_text.strip():
            return
        repo_id = self.parent._parse_hf_repo_id(repo_text)
        if not repo_id:
            QMessageBox.warning(self, "无效仓库", "请输入有效的 Hugging Face 仓库 ID 或 URL。")
            return
        default_name = repo_id.split("/", 1)[-1]
        display_name, ok = QInputDialog.getText(
            self,
            "模型名称",
            "显示名称（用于文件夹和下拉菜单）：",
            text=default_name,
        )
        if not ok:
            return
        display_name = (display_name or "").strip() or default_name
        model_name = self.parent._sanitize_model_name(display_name)
        if not model_name:
            QMessageBox.warning(self, "无效名称", "请提供有效的模型名称。")
            return
        _, base_local = self.parent.get_model_dirs()
        if not base_local:
            QMessageBox.warning(self, "模型目录", "模型目录暂不可用。")
            return
        custom_root = os.path.join(base_local, "custom")
        target_dir = os.path.join(custom_root, self.parent._get_model_folder_name(model_name))
        existing_entry = self.parent._find_model_entry(model_name)
        if existing_entry:
            folder_exists = os.path.isdir(target_dir)
            has_model_bin = folder_exists and os.path.isfile(os.path.join(target_dir, "model.bin"))
            has_weights = folder_exists and bool(scan_transformers_weights(target_dir))
            dialog = QMessageBox(self)
            dialog.setWindowTitle("模型已存在")
            dialog.setIcon(QMessageBox.Icon.Warning)
            if has_model_bin:
                dialog.setText(
                    "已存在同名模型且包含 model.bin：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "替换文件夹以重新下载干净副本。"
                )
            elif has_weights:
                dialog.setText(
                    "已存在同名模型但仍需转换：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "立即转换现有文件，或替换文件夹以重新下载。"
                )
            else:
                dialog.setText(
                    "已存在同名模型但文件夹不完整：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "替换文件夹以下载干净副本。"
                )
            convert_button = None
            if has_weights and not has_model_bin:
                convert_button = dialog.addButton("转换现有文件", QMessageBox.ButtonRole.ActionRole)
            replace_button = dialog.addButton("替换文件夹", QMessageBox.ButtonRole.DestructiveRole)
            dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(replace_button)
            dialog.exec()
            clicked = dialog.clickedButton()
            if convert_button and clicked is convert_button:
                self.parent._maybe_convert_transformers_model(target_dir, parent=self)
                return
            if clicked is replace_button:
                registry = self.parent._get_models_registry()
                registry[:] = [entry for entry in registry if entry.get("name") != model_name]
                self.parent._models_registry_dirty = True
                self.parent.save_settings_to_file()
                if folder_exists:
                    try:
                        shutil.rmtree(target_dir)
                    except Exception as exc:
                        QMessageBox.warning(
                            self,
                            "删除失败",
                            f"无法删除现有文件夹：\n{exc}",
                        )
                        return
            else:
                return
        if os.path.exists(target_dir):
            has_model_bin = os.path.isfile(os.path.join(target_dir, "model.bin"))
            has_weights = bool(scan_transformers_weights(target_dir))
            dialog = QMessageBox(self)
            dialog.setWindowTitle("文件夹已存在")
            dialog.setIcon(QMessageBox.Icon.Warning)
            if has_model_bin or has_weights:
                dialog.setText(
                    "该名称的模型文件夹已存在：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "替换以重新下载干净副本（推荐）。"
                    "仅在信任当前文件时使用现有文件。"
                )
            else:
                dialog.setText(
                    "模型文件夹已存在但看起来不完整：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "替换以下载干净副本。"
                )
            use_button = None
            if has_model_bin or has_weights:
                use_button = dialog.addButton("使用现有文件", QMessageBox.ButtonRole.ActionRole)
            delete_button = dialog.addButton("替换文件夹", QMessageBox.ButtonRole.DestructiveRole)
            dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(delete_button)
            dialog.exec()
            clicked = dialog.clickedButton()
            if clicked is delete_button:
                try:
                    shutil.rmtree(target_dir)
                except Exception as exc:
                    QMessageBox.warning(
                        self,
                        "删除失败",
                        f"无法删除现有文件夹：\n{exc}",
                    )
                    return
            elif use_button and clicked is use_button:
                model_bin = os.path.join(target_dir, "model.bin")
                if not os.path.isfile(model_bin) and not scan_transformers_weights(target_dir):
                    QMessageBox.warning(
                        self,
                        "无效模型文件夹",
                        "该文件夹中未找到 model.bin 或 Transformers 权重。\n"
                        "请删除后重新下载。",
                    )
                    return
                self.parent._get_models_registry().append({
                    "name": model_name,
                    "display_name": display_name,
                    "source": "hf",
                    "enabled": True,
                    "root": "custom",
                    "repo_id": repo_id,
                })
                self.parent._models_registry_dirty = True
                self._load_table()
                if not os.path.isfile(model_bin):
                    self.parent._maybe_convert_transformers_model(target_dir, parent=self)
                return
            else:
                return
        confirm = QMessageBox.question(
            self,
            "下载模型",
            f"从 {repo_id} 下载 '{display_name}' 到：\n{target_dir}\n\n继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        dialog = ModelDownloadDialog(
            model_name,
            target_dir,
            parent=self,
            repo_id=repo_id,
            display_name=display_name,
            download_all_files=True,
            auto_convert_transformers=self.parent._should_auto_convert_transformers(),
        )
        result = dialog.exec()
        if result != QDialog.DialogCode.Accepted:
            return
        self.parent._get_models_registry().append({
            "name": model_name,
            "display_name": display_name,
            "source": "hf",
            "enabled": True,
            "root": "custom",
            "repo_id": repo_id,
        })
        self.parent._models_registry_dirty = True
        self._load_table()

    def _import_local_model(self):
        source_dir = QFileDialog.getExistingDirectory(self, "选择 CTranslate2 模型文件夹")
        if not source_dir:
            return
        model_bin = os.path.join(source_dir, "model.bin")
        if not os.path.isfile(model_bin):
            if not self.parent._maybe_convert_transformers_model(source_dir, parent=self):
                QMessageBox.warning(self, "无效模型", "该文件夹中未找到 model.bin。")
                return
        default_name = os.path.basename(source_dir)
        if default_name.startswith(MODEL_DIR_PREFIX):
            default_name = default_name[len(MODEL_DIR_PREFIX):]
        display_name, ok = QInputDialog.getText(
            self,
            "模型名称",
            "显示名称（用于文件夹和下拉菜单）：",
            text=default_name,
        )
        if not ok:
            return
        display_name = (display_name or "").strip() or default_name
        model_name = self.parent._sanitize_model_name(display_name)
        if not model_name:
            QMessageBox.warning(self, "无效名称", "请提供有效的模型名称。")
            return
        _, base_local = self.parent.get_model_dirs()
        if not base_local:
            QMessageBox.warning(self, "模型目录", "模型目录暂不可用。")
            return
        custom_root = os.path.join(base_local, "custom")
        target_dir = os.path.join(custom_root, self.parent._get_model_folder_name(model_name))
        existing_entry = self.parent._find_model_entry(model_name)
        if existing_entry:
            folder_exists = os.path.isdir(target_dir)
            has_model_bin = folder_exists and os.path.isfile(os.path.join(target_dir, "model.bin"))
            has_weights = folder_exists and bool(scan_transformers_weights(target_dir))
            dialog = QMessageBox(self)
            dialog.setWindowTitle("模型已存在")
            dialog.setIcon(QMessageBox.Icon.Warning)
            if has_model_bin:
                dialog.setText(
                    "已存在同名模型且包含 model.bin：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "替换文件夹以重新导入干净副本。"
                )
            elif has_weights:
                dialog.setText(
                    "已存在同名模型但仍需转换：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "立即转换现有文件，或替换文件夹以重新导入。"
                )
            else:
                dialog.setText(
                    "已存在同名模型但文件夹不完整：\n"
                    f"{target_dir}"
                )
                dialog.setInformativeText(
                    "替换文件夹以导入干净副本。"
                )
            convert_button = None
            if has_weights and not has_model_bin:
                convert_button = dialog.addButton("转换现有文件", QMessageBox.ButtonRole.ActionRole)
            replace_button = dialog.addButton("替换文件夹", QMessageBox.ButtonRole.DestructiveRole)
            dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(replace_button)
            dialog.exec()
            clicked = dialog.clickedButton()
            if convert_button and clicked is convert_button:
                self.parent._maybe_convert_transformers_model(target_dir, parent=self)
                return
            if clicked is replace_button:
                registry = self.parent._get_models_registry()
                registry[:] = [entry for entry in registry if entry.get("name") != model_name]
                self.parent._models_registry_dirty = True
                self.parent.save_settings_to_file()
                if folder_exists:
                    try:
                        shutil.rmtree(target_dir)
                    except Exception as exc:
                        QMessageBox.warning(
                            self,
                            "删除失败",
                            f"无法删除现有文件夹：\n{exc}",
                        )
                        return
            else:
                return
        if os.path.exists(target_dir):
            QMessageBox.warning(
                self,
                "文件夹已存在",
                f"文件夹已存在：\n{target_dir}",
            )
            return
        confirm = QMessageBox.question(
            self,
            "导入模型",
            "这将把所选模型文件夹复制到：\n"
            f"{target_dir}\n\n继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            shutil.copytree(source_dir, target_dir)
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", f"复制模型失败：\n{exc}")
            return
        self.parent._get_models_registry().append({
            "name": model_name,
            "display_name": display_name,
            "source": "local",
            "enabled": True,
            "root": "custom",
        })
        self.parent._models_registry_dirty = True
        self._load_table()

    def _rescan_models(self):
        self.parent._sync_models_from_disk()
        self._load_table()

    def _enable_all_models(self):
        entries = self.parent._get_models_registry()
        for entry in entries:
            entry["enabled"] = True
        self.parent._models_registry_dirty = True
        self._load_table()

    def _disable_all_models(self):
        entries = self.parent._get_models_registry()
        if not entries:
            return
        keep_name = self.parent._get_selected_model_name()
        keep_entry = self.parent._find_model_entry(keep_name)
        if not keep_entry and entries:
            keep_entry = entries[0]
        for entry in entries:
            entry["enabled"] = False
        if keep_entry:
            keep_entry["enabled"] = True
        self.parent._models_registry_dirty = True
        self._load_table()

    def _get_selected_table_models(self):
        selected_rows = set()
        for item in self.table.selectedItems():
            selected_rows.add(item.row())
        models = []
        for row in sorted(selected_rows):
            name_item = self.table.item(row, 0)
            if name_item:
                model_name = name_item.data(Qt.ItemDataRole.UserRole)
                if model_name:
                    models.append(model_name)
        return models

    def _verify_selected_model(self):
        model_names = [entry.get("name") for entry in self.parent._get_enabled_model_entries()]
        model_names = [name for name in model_names if name]
        if not model_names:
            QMessageBox.warning(self, "验证模型", "未选择模型。")
            return
        self.parent.verify_model_files(model_names, parent=self)
        self._load_table()

    def _delete_selected_models(self):
        model_names = self._get_selected_table_models()
        if not model_names:
            QMessageBox.warning(self, "删除模型", "未选择模型。")
            return

        custom_names = []
        blocked_names = []
        for name in model_names:
            entry = self.parent._find_model_entry(name)
            if not entry:
                continue
            if entry.get("root") != "custom":
                blocked_names.append(name)
                continue
            custom_names.append(name)

        if blocked_names and not custom_names:
            QMessageBox.information(
                self,
                "删除模型",
                "只能从磁盘中删除自定义模型。",
            )
            return

        if not custom_names:
            QMessageBox.warning(self, "删除模型", "未选择自定义模型。")
            return

        message = (
            "删除选中的自定义模型？\n\n"
            "\u2022 删除文件：从磁盘中移除模型文件夹（推荐以释放空间）\n"
            "\u2022 仅移除：从列表中移除但保留磁盘文件（重新扫描后可能重新出现）\n"
        )
        dialog = QMessageBox(self)
        dialog.setWindowTitle("删除模型")
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setText(message)
        delete_button = dialog.addButton("删除文件", QMessageBox.ButtonRole.DestructiveRole)
        remove_button = dialog.addButton("仅移除", QMessageBox.ButtonRole.ActionRole)
        dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        dialog.exec()
        clicked = dialog.clickedButton()

        if clicked not in (delete_button, remove_button):
            return

        delete_files = clicked is delete_button
        errors = []
        removed = 0

        registry = self.parent._get_models_registry()
        remaining = []
        _, base_local = self.parent.get_model_dirs()
        custom_root = os.path.join(base_local, "custom") if base_local else None

        for entry in registry:
            entry_name = entry.get("name")
            entry_root = entry.get("root")
            if entry_name in custom_names and entry_root == "custom":
                removed += 1
                if delete_files and custom_root:
                    folder = self.parent._get_model_folder_name(entry_name)
                    target_dir = os.path.join(custom_root, folder)
                    if os.path.isdir(target_dir):
                        try:
                            shutil.rmtree(target_dir)
                        except Exception as exc:
                            errors.append(f"{entry_name}: {exc}")
                continue
            remaining.append(entry)

        if removed:
            self.parent.settings["models_registry"] = remaining
            self.parent._models_registry_dirty = True
            self.parent.save_settings_to_file()
            self.parent._models_registry_dirty = False
            self._load_table()
            self.parent._refresh_model_combo(preferred_name=None)

        if errors:
            QMessageBox.warning(
                self,
                "删除模型",
                "部分模型无法删除：\n" + "\n".join(errors),
            )

