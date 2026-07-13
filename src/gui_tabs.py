"""Tab setup methods for WhisperGUI, extracted as a mixin class.

This module contains all setup_*_tab methods plus create_output_console,
create_button_layout, and handle_all_formats_toggle.
"""

import sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGridLayout,
    QLabel, QComboBox, QPushButton, QCheckBox, QTextEdit, QLineEdit,
    QDoubleSpinBox, QSpinBox, QGroupBox, QScrollArea, QListWidget,
    QAbstractItemView, QSizePolicy, QCompleter, QFrame,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QFontMetrics
from gui_components import (
    FileDropGroupBox, FileDropListWidget,
    LinkDropGroupBox, LinkDropListWidget,
)


class TabSetupMixin:
    """Mixin providing tab-setup methods for WhisperGUI."""

    def setup_file_tab(self, tab):
        layout = QFormLayout(tab)
        input_group = FileDropGroupBox("输入", add_files_callback=self.add_input_files)
        input_layout = QVBoxLayout(input_group)
        input_layout.setContentsMargins(8, 6, 8, 6)
        input_layout.setSpacing(4)

        hint_row = QHBoxLayout()
        hint_row.setContentsMargins(0, 0, 0, 0)
        hint_label = QLabel("拖放文件或文件夹到此处。")
        hint_label.setStyleSheet("color: #a0a0a0;")
        self.file_count_label = QLabel("0 个文件")
        self.file_count_label.setStyleSheet("color: #a0a0a0; font-weight: bold;")
        hint_row.addWidget(hint_label)
        hint_row.addStretch()
        hint_row.addWidget(self.file_count_label)
        input_layout.addLayout(hint_row)

        self.file_list = FileDropListWidget(add_files_callback=self.add_input_files)
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.file_list.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.file_list.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.file_list.setAcceptDrops(True)
        self.file_list.viewport().setAcceptDrops(True)
        self.file_list.setMinimumHeight(92)
        self.file_list.setMaximumHeight(104)
        self.file_list.setFrameShape(QListWidget.Shape.NoFrame)
        input_layout.addWidget(self.file_list)

        file_button_layout = QHBoxLayout()
        self.add_files_btn = QPushButton("添加文件")
        self.add_files_btn.clicked.connect(self.browse_files)
        self.add_folder_btn = QPushButton("添加文件夹")
        self.add_folder_btn.clicked.connect(self.browse_folder)
        self.remove_btn = QPushButton("移除选中")
        self.remove_btn.clicked.connect(self.remove_selected_files)
        self.clear_btn = QPushButton("全部清除")
        self.clear_btn.clicked.connect(self.clear_files)
        file_button_layout.addWidget(self.add_files_btn)
        file_button_layout.addWidget(self.add_folder_btn)
        file_button_layout.addWidget(self.remove_btn)
        file_button_layout.addWidget(self.clear_btn)
        input_layout.addLayout(file_button_layout)
        input_group.setMaximumHeight(190)

        layout.addRow(input_group)

    def setup_youtube_tab(self, tab):
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        link_group = LinkDropGroupBox("链接", add_links_callback=self.add_input_links)
        link_layout = QVBoxLayout(link_group)
        link_layout.setContentsMargins(8, 6, 8, 4)
        link_layout.setSpacing(2)
        hint_row = QHBoxLayout()
        hint_row.setContentsMargins(0, 0, 0, 0)
        hint_label = QLabel("每行粘贴一个链接或拖放 URL。")
        hint_label.setStyleSheet("color: gray;")
        self.link_count_label = QLabel("0 个链接")
        hint_row.addWidget(hint_label)
        hint_row.addStretch()
        hint_row.addWidget(self.link_count_label)
        link_layout.addLayout(hint_row)

        self.link_list = LinkDropListWidget(add_links_callback=self.add_input_links)
        self.link_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.link_list.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.link_list.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.link_list.setAcceptDrops(True)
        self.link_list.viewport().setAcceptDrops(True)
        self.link_list.setMinimumHeight(92)
        self.link_list.setMaximumHeight(104)
        self.link_list.setFrameShape(QListWidget.Shape.NoFrame)
        link_layout.addWidget(self.link_list)

        link_button_layout = QHBoxLayout()
        self.add_link_btn = QPushButton("添加链接")
        self.add_link_btn.clicked.connect(self.prompt_add_links)
        self.paste_links_btn = QPushButton("粘贴链接")
        self.paste_links_btn.clicked.connect(self.paste_links)
        self.remove_link_btn = QPushButton("移除选中")
        self.remove_link_btn.clicked.connect(self.remove_selected_links)
        self.clear_links_btn = QPushButton("全部清除")
        self.clear_links_btn.clicked.connect(self.clear_links)
        link_button_layout.addWidget(self.add_link_btn)
        link_button_layout.addWidget(self.paste_links_btn)
        link_button_layout.addWidget(self.remove_link_btn)
        link_button_layout.addWidget(self.clear_links_btn)
        link_layout.addLayout(link_button_layout)
        link_group.setFixedHeight(190)
        layout.addWidget(link_group)

        options_widget = QWidget()
        options_layout = QVBoxLayout(options_widget)
        options_layout.setContentsMargins(0, 6, 0, 0)
        options_layout.setSpacing(2)

        self.audio_only_checkbox = QCheckBox("仅音频（下载更快）")
        self.audio_only_checkbox.setChecked(True)
        self.audio_only_checkbox.setObjectName("audio_only_checkbox")
        self.audio_only_checkbox.setToolTip("仅下载音频以加快处理速度。")
        options_layout.addWidget(self.audio_only_checkbox)
        self.download_all_checkbox = QCheckBox("先全部下载再转录")
        self.download_all_checkbox.setChecked(False)
        self.download_all_checkbox.setToolTip(
            "启用后，先下载所有项目再转录。"
            "禁用后，项目下载完成后立即转录。"
        )
        options_layout.addWidget(self.download_all_checkbox)
        options_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(options_widget)

    def setup_overrides_tab(self, tab):
        scroll = QScrollArea()
        scroll_widget = QWidget()
        layout = QVBoxLayout(scroll_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        def _compact_path_button(text, tooltip=""):
            button = QPushButton(text)
            if tooltip:
                button.setToolTip(tooltip)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.setMinimumHeight(28)
            button.setMaximumHeight(32)
            metrics = QFontMetrics(button.font())
            width = metrics.horizontalAdvance(text) + 22
            width = max(56, min(width, 100))
            button.setMinimumWidth(width)
            button.setMaximumWidth(width)
            button.setStyleSheet("QPushButton { padding: 4px 8px; }")
            return button

        core_group = QGroupBox("核心路径")
        core_layout = QFormLayout(core_group)
        core_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        core_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.fw_exe_path = QLineEdit()
        self.fw_exe_path.setPlaceholderText("可选覆盖 faster-whisper-xxl 可执行文件路径")
        fw_browse = _compact_path_button("浏览", "浏览可执行文件")
        fw_clear = _compact_path_button("清除", "清除覆盖")
        fw_test = _compact_path_button("测试", "验证可执行文件")
        fw_find = _compact_path_button("查找", "从系统 PATH 查找")
        fw_row = QHBoxLayout()
        fw_row.setSpacing(4)
        fw_row.addWidget(self.fw_exe_path, 1)
        fw_row.addWidget(fw_browse)
        fw_row.addWidget(fw_clear)
        fw_row.addWidget(fw_test)
        fw_row.addWidget(fw_find)
        core_layout.addRow("Whisper XXL EXE：", fw_row)

        self.model_dir_path = QLineEdit()
        self.model_dir_path.setPlaceholderText("可选覆盖模型目录路径")
        self.model_dir_path.setToolTip(
            "支持 CT2 模型（需要 model.bin）。测试视图也可以标记 "
            "Transformers 模型以便排查问题。"
        )
        model_browse = _compact_path_button("浏览", "浏览模型目录")
        model_clear = _compact_path_button("清除", "清除覆盖")
        model_test = _compact_path_button("测试", "验证模型目录")
        model_row = QHBoxLayout()
        model_row.setSpacing(4)
        model_row.addWidget(self.model_dir_path, 1)
        model_row.addWidget(model_browse)
        model_row.addWidget(model_clear)
        model_row.addWidget(model_test)
        model_dir_label = QLabel("模型目录：")
        model_dir_label.setToolTip(
            "支持 CT2 模型（需要 model.bin）。测试视图也可以标记 "
            "Transformers 模型以便排查问题。"
        )
        core_layout.addRow(model_dir_label, model_row)

        layout.addWidget(core_group)

        ytdlp_group = QGroupBox("yt-dlp")
        ytdlp_layout = QFormLayout(ytdlp_group)
        ytdlp_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        ytdlp_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        bundled_label = (
            "使用 Python 模块（当前环境）。"
            if not getattr(sys, "frozen", False)
            else "使用内置 Python 模块。"
        )
        ytdlp_hint = QLabel(bundled_label)
        ytdlp_hint.setStyleSheet("color: #a0a0a0;")
        ytdlp_hint.setWordWrap(True)
        ytdlp_layout.addRow(ytdlp_hint)
        self.ytdlp_source_combo = QComboBox()
        self.ytdlp_source_combo.addItem("Python 模块（当前环境/内置）", "bundled")
        self.ytdlp_source_combo.addItem("EXE（自定义或 PATH）", "path")
        self.ytdlp_source_combo.setToolTip("选择下载使用 Python 模块还是 yt-dlp EXE。")
        ytdlp_layout.addRow("来源：", self.ytdlp_source_combo)

        self.ytdlp_exe_path = QLineEdit()
        self.ytdlp_exe_path.setPlaceholderText("可选覆盖 yt-dlp.exe 路径（手动使用）")
        ytdlp_browse = _compact_path_button("浏览", "浏览 yt-dlp 可执行文件")
        ytdlp_clear = _compact_path_button("清除", "清除覆盖")
        ytdlp_test = _compact_path_button("测试", "验证 yt-dlp 可执行文件")
        ytdlp_find = _compact_path_button("查找", "从系统 PATH 查找")
        ytdlp_row = QHBoxLayout()
        ytdlp_row.setSpacing(4)
        ytdlp_row.addWidget(self.ytdlp_exe_path, 1)
        ytdlp_row.addWidget(ytdlp_browse)
        ytdlp_row.addWidget(ytdlp_clear)
        ytdlp_row.addWidget(ytdlp_test)
        ytdlp_row.addWidget(ytdlp_find)
        ytdlp_layout.addRow("yt-dlp EXE:", ytdlp_row)

        layout.addWidget(ytdlp_group)

        ffmpeg_group = QGroupBox("ffmpeg")
        ffmpeg_layout = QFormLayout(ffmpeg_group)
        ffmpeg_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        ffmpeg_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.ffmpeg_path_input = QLineEdit()
        self.ffmpeg_path_input.setPlaceholderText("可选覆盖 ffmpeg 可执行文件路径")
        ffmpeg_browse = _compact_path_button("浏览", "浏览 ffmpeg 可执行文件")
        ffmpeg_clear = _compact_path_button("清除", "清除覆盖")
        ffmpeg_test = _compact_path_button("测试", "验证 ffmpeg 可执行文件")
        ffmpeg_find = _compact_path_button("查找", "从系统 PATH 查找")
        ffmpeg_row = QHBoxLayout()
        ffmpeg_row.setSpacing(4)
        ffmpeg_row.addWidget(self.ffmpeg_path_input, 1)
        ffmpeg_row.addWidget(ffmpeg_browse)
        ffmpeg_row.addWidget(ffmpeg_clear)
        ffmpeg_row.addWidget(ffmpeg_test)
        ffmpeg_row.addWidget(ffmpeg_find)
        ffmpeg_layout.addRow("FFMPEG EXE:", ffmpeg_row)

        layout.addWidget(ffmpeg_group)

        cli_group = QGroupBox("CLI 覆盖")
        cli_layout = QFormLayout(cli_group)
        cli_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        cli_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.extra_cli_args = QTextEdit()
        self.extra_cli_args.setMaximumHeight(100)
        self.extra_cli_args.setToolTip(
            "额外的 Faster Whisper XXL CLI 参数。这些参数会原样追加到命令中。"
            "使用 --help 查看可执行文件支持的标志。"
        )
        cli_layout.addRow("额外 CLI 参数：", self.extra_cli_args)
        cli_hint = QLabel("提示：使用 --help 运行 Faster Whisper XXL 可执行文件以查看可用标志。")
        cli_hint.setWordWrap(True)
        cli_hint.setStyleSheet("color: #a0a0a0;")
        cli_layout.addRow(cli_hint)

        layout.addWidget(cli_group)
        layout.addStretch()

        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)

        fw_browse.clicked.connect(lambda: self.browse_executable_path(self.fw_exe_path))
        fw_clear.clicked.connect(lambda: self.clear_config_path(self.fw_exe_path))
        fw_test.clicked.connect(self.test_faster_whisper_path)
        fw_find.clicked.connect(self.show_faster_whisper_path_picker)
        model_browse.clicked.connect(lambda: self.browse_directory_path(self.model_dir_path))
        model_clear.clicked.connect(lambda: self.clear_config_path(self.model_dir_path))
        model_test.clicked.connect(self.test_model_dir_path)
        ytdlp_browse.clicked.connect(lambda: self.browse_executable_path(self.ytdlp_exe_path))
        ytdlp_clear.clicked.connect(lambda: self.clear_config_path(self.ytdlp_exe_path))
        ytdlp_test.clicked.connect(self.test_ytdlp_path)
        ytdlp_find.clicked.connect(self.show_ytdlp_path_picker)
        ffmpeg_browse.clicked.connect(lambda: self.browse_executable_path(self.ffmpeg_path_input))
        ffmpeg_clear.clicked.connect(lambda: self.clear_config_path(self.ffmpeg_path_input))
        ffmpeg_test.clicked.connect(self.test_ffmpeg_path)
        ffmpeg_find.clicked.connect(self.show_ffmpeg_path_picker)

        self.fw_exe_path.editingFinished.connect(self.save_config_settings)
        self.model_dir_path.editingFinished.connect(self.save_config_settings)
        self.ytdlp_exe_path.editingFinished.connect(self.save_config_settings)
        self.ffmpeg_path_input.editingFinished.connect(self.save_config_settings)
        self.ytdlp_source_combo.currentIndexChanged.connect(self.save_config_settings)

    def setup_global_settings(self, layout):
        layout.setVerticalSpacing(4)
        layout.setContentsMargins(8, 4, 8, 4)
        output_dir_container = QWidget()
        output_dir_layout = QHBoxLayout(output_dir_container)
        output_dir_layout.setContentsMargins(0, 0, 0, 0)
        self.output_dir = QLineEdit()
        self.output_dir.setPlaceholderText("留空则使用默认 'output' 文件夹")
        self.output_dir.setToolTip(
            "输出文件保存位置。默认为应用文件夹，递归批处理时为媒体文件夹。"
            "使用 '.' 表示当前文件夹，'source' 表示媒体文件夹。"
        )
        output_dir_label = QLabel("输出目录：")
        output_dir_label.setToolTip(
            "输出文件保存位置。默认为应用文件夹，递归批处理时为媒体文件夹。"
            "使用 '.' 表示当前文件夹，'source' 表示媒体文件夹。"
        )
        self.browse_out_btn = QPushButton("浏览")
        self.browse_out_btn.setToolTip("选择输出文件夹。")
        self.browse_out_btn.clicked.connect(self.browse_output_dir)
        output_dir_layout.addWidget(self.output_dir)
        output_dir_layout.addWidget(self.browse_out_btn)
        layout.addRow(output_dir_label, output_dir_container)

        self.output_dir_source_checkbox = QCheckBox("使用源文件夹")
        self.output_dir_source_checkbox.setObjectName("output_dir_source_checkbox")
        self.output_dir_source_checkbox.setToolTip("将输出保存到每个输入文件旁边。")
        layout.addRow("输出位置：", self.output_dir_source_checkbox)

        self.output_name_match_checkbox = QCheckBox("使用输入文件名作为输出名")
        self.output_name_match_checkbox.setObjectName("output_name_match_checkbox")
        self.output_name_match_checkbox.setToolTip(
            "优先使用原始输入名作为输出名。仍可能添加后缀以避免冲突。"
        )
        self.output_name_match_checkbox.setChecked(True)
        layout.addRow("输出名称：", self.output_name_match_checkbox)

        self.model_combo = QComboBox()
        self.model_combo.setToolTip(
            "选择模型。更大的模型更准确，但使用更多资源。"
            "large-v3-turbo 会下载社区 CTranslate2 转换（dropbox-dash）。"
        )
        model_label = QLabel("模型：")
        model_label.setToolTip(
            "选择模型。更大的模型更准确，但使用更多资源。"
            "large-v3-turbo 会下载社区 CTranslate2 转换（dropbox-dash）。"
        )
        self.model_manage_button = QPushButton("管理")
        self.model_manage_button.setToolTip("下载、导入和启用模型。")
        self.model_manage_button.setObjectName("manage_model_button")
        self.model_manage_button.setFixedWidth(90)
        model_row = QHBoxLayout()
        model_row.setContentsMargins(0, 0, 0, 0)
        model_row.setSpacing(6)
        model_row.addWidget(self.model_combo)
        model_row.addWidget(self.model_manage_button)
        layout.addRow(model_label, model_row)
        self.model_manage_button.clicked.connect(self.show_model_manager)
        self.task_combo = QComboBox()
        self.task_combo.addItems(['transcribe', 'translate'])
        self.task_combo.setToolTip("转录保留原始语言；翻译输出英文。")
        task_label = QLabel("任务：")
        task_label.setToolTip("转录保留原始语言；翻译输出英文。")
        layout.addRow(task_label, self.task_combo)
        self.language_combo = QComboBox()
        languages = [
            ("auto", "Auto"),
            ("af", "Afrikaans"), ("am", "Amharic"), ("ar", "Arabic"), ("as", "Assamese"),
            ("az", "Azerbaijani"), ("ba", "Bashkir"), ("be", "Belarusian"), ("bg", "Bulgarian"),
            ("bn", "Bengali"), ("bo", "Tibetan"), ("br", "Breton"), ("bs", "Bosnian"),
            ("ca", "Catalan"), ("cs", "Czech"), ("cy", "Welsh"), ("da", "Danish"),
            ("de", "German"), ("el", "Greek"), ("en", "English"), ("es", "Spanish"),
            ("et", "Estonian"), ("eu", "Basque"), ("fa", "Persian"), ("fi", "Finnish"),
            ("fo", "Faroese"), ("fr", "French"), ("gl", "Galician"), ("gu", "Gujarati"),
            ("ha", "Hausa"), ("haw", "Hawaiian"), ("he", "Hebrew"), ("hi", "Hindi"),
            ("hr", "Croatian"), ("ht", "Haitian Creole"), ("hu", "Hungarian"), ("hy", "Armenian"),
            ("id", "Indonesian"), ("is", "Icelandic"), ("it", "Italian"), ("ja", "Japanese"),
            ("jw", "Javanese"), ("ka", "Georgian"), ("kk", "Kazakh"), ("km", "Khmer"),
            ("kn", "Kannada"), ("ko", "Korean"), ("la", "Latin"), ("lb", "Luxembourgish"),
            ("ln", "Lingala"), ("lo", "Lao"), ("lt", "Lithuanian"), ("lv", "Latvian"),
            ("mg", "Malagasy"), ("mi", "Maori"), ("mk", "Macedonian"), ("ml", "Malayalam"),
            ("mn", "Mongolian"), ("mr", "Marathi"), ("ms", "Malay"), ("mt", "Maltese"),
            ("my", "Burmese"), ("ne", "Nepali"), ("nl", "Dutch"), ("nn", "Nynorsk"),
            ("no", "Norwegian"), ("oc", "Occitan"), ("pa", "Punjabi"), ("pl", "Polish"),
            ("ps", "Pashto"), ("pt", "Portuguese"), ("ro", "Romanian"), ("ru", "Russian"),
            ("sa", "Sanskrit"), ("sd", "Sindhi"), ("si", "Sinhala"), ("sk", "Slovak"),
            ("sl", "Slovenian"), ("sn", "Shona"), ("so", "Somali"), ("sq", "Albanian"),
            ("sr", "Serbian"), ("su", "Sundanese"), ("sv", "Swedish"), ("sw", "Swahili"),
            ("ta", "Tamil"), ("te", "Telugu"), ("tg", "Tajik"), ("th", "Thai"),
            ("tk", "Turkmen"), ("tl", "Tagalog"), ("tr", "Turkish"), ("tt", "Tatar"),
            ("uk", "Ukrainian"), ("ur", "Urdu"), ("uz", "Uzbek"), ("vi", "Vietnamese"),
            ("yi", "Yiddish"), ("yo", "Yoruba"), ("yue", "Cantonese"), ("zh", "Chinese"),
        ]
        for code, name in languages:
            display = f"{name} ({code})"
            self.language_combo.addItem(display, code)
        self.language_combo.setEditable(True)
        self.language_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.language_combo.setToolTip("自动检测或选择语言代码。")
        if line_edit := self.language_combo.lineEdit():
            line_edit.setTextMargins(0, 0, 0, 0)
            line_edit.setContentsMargins(0, 0, 0, 0)
        self.language_combo.setStyleSheet(
            "QComboBox { padding-left: 0px; }"
            "QComboBox QLineEdit { padding-left: 0px; margin-left: 0px; }"
        )
        if completer := self.language_combo.completer():
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        language_label = QLabel("语言：")
        language_label.setToolTip("自动检测或选择语言代码。")
        layout.addRow(language_label, self.language_combo)
        self.compute_combo = QComboBox()
        self.compute_combo.addItems(['default', 'auto', 'int8', 'int8_float16', 'int8_float32', 'int8_bfloat16', 'int16', 'float16', 'float32', 'bfloat16'])
        self.compute_combo.setToolTip(
            "速度与质量设置。精度越低速度越快，占用 GPU 内存越少。"
        )
        compute_label = QLabel("计算类型：")
        compute_label.setToolTip(
            "速度与质量设置。精度越低速度越快，占用 GPU 内存越少。"
        )
        layout.addRow(compute_label, self.compute_combo)
        self.device_combo = QComboBox()
        self.device_combo.addItems(['cuda', 'cpu'])
        self.device_combo.setToolTip(
            "如果可用则使用 GPU (cuda)，否则使用 CPU。"
        )
        device_label = QLabel("设备：")
        device_label.setToolTip(
            "如果可用则使用 GPU (cuda)，否则使用 CPU。"
        )
        layout.addRow(device_label, self.device_combo)
        self.full_console_checkbox = QCheckBox("显示额外控制台详情")
        self.full_console_checkbox.setObjectName("full_console_checkbox")
        self.full_console_checkbox.setToolTip("显示额外状态行（详细模式）。")
        self.full_console_checkbox.setChecked(False)
        console_label = QLabel("控制台输出：")
        console_label.setToolTip("显示额外状态行（详细模式）。")
        layout.addRow(console_label, self.full_console_checkbox)
        output_format_group = QWidget()
        container_layout = QHBoxLayout(output_format_group)
        container_layout.setContentsMargins(0, 4, 0, 0)
        grid_layout = QGridLayout()
        grid_layout.setHorizontalSpacing(40)
        grid_layout.setVerticalSpacing(2)
        formats = ['json', 'vtt', 'srt', 'lrc', 'txt (with timestamps)', 'txt (sentences only)', 'tsv', 'all']
        num_rows = 4
        for i, fmt in enumerate(formats):
            checkbox = QCheckBox(fmt)
            checkbox.setObjectName(f"format_checkbox_{fmt}")
            checkbox.setToolTip("选择一个或多个输出格式。")
            checkbox.setStyleSheet("QCheckBox::indicator { width: 16px; height: 16px; }")
            checkbox.setMinimumHeight(20)
            self.output_format_checkboxes[fmt] = checkbox
            row = i % num_rows
            col = i // num_rows
            grid_layout.addWidget(checkbox, row, col, Qt.AlignmentFlag.AlignLeft)
        container_layout.addLayout(grid_layout)
        container_layout.addStretch()
        self.output_format_checkboxes['all'].toggled.connect(self.handle_all_formats_toggle)
        layout.addRow("输出格式：", output_format_group)

    def create_output_console(self):
        output_group = QGroupBox("控制台输出")
        layout = QVBoxLayout(output_group)
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        font = QFont("Courier New" if sys.platform == "win32" else "Monospace")
        font.setPointSize(10)
        self.output_text.setFont(font)
        layout.addWidget(self.output_text)
        return output_group

    def create_button_layout(self):
        button_layout = QHBoxLayout()
        self.run_btn = QPushButton("运行")
        self.run_btn.setToolTip("根据当前活动标签页运行处理（文件或 yt-dlp）。")
        self.run_btn.clicked.connect(self.start_processing)
        self.run_btn.setMinimumHeight(40)
        self.stop_btn = QPushButton("停止")
        self.stop_btn.clicked.connect(self.stop_processing)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setMinimumHeight(40)
        button_layout.addWidget(self.run_btn)
        button_layout.addWidget(self.stop_btn)
        return button_layout

    def handle_all_formats_toggle(self, checked):
        all_checkbox = self.output_format_checkboxes['all']
        all_checkbox.blockSignals(True)
        for fmt, checkbox in self.output_format_checkboxes.items():
            if fmt != 'all':
                checkbox.setChecked(checked)
        all_checkbox.blockSignals(False)

    def setup_advanced_tab(self, tab):
        scroll = QScrollArea()
        scroll_widget = QWidget()
        scroll_layout = QFormLayout(scroll_widget)
        self.tooltips_checkbox = QCheckBox("显示工具提示")
        self.tooltips_checkbox.setObjectName("show_tooltips_checkbox")
        self.tooltips_checkbox.setToolTip("切换整个应用程序的帮助工具提示。")
        self.tooltips_checkbox.setChecked(True)
        scroll_layout.addRow(self.tooltips_checkbox)
        self.word_timestamps_checkbox = QCheckBox("单词时间戳")
        self.word_timestamps_checkbox.setObjectName("word_timestamps_checkbox")
        self.word_timestamps_checkbox.setToolTip(
            "当输出格式支持时包含单词级时间戳。"
            "对于 SRT/VTT，将自动启用高亮单词。"
        )
        scroll_layout.addRow(self.word_timestamps_checkbox)
        self.highlight_words_checkbox = QCheckBox("高亮单词")
        self.highlight_words_checkbox.setObjectName("highlight_words_checkbox")
        self.highlight_words_checkbox.setToolTip(
            "在朗读时高亮单词（仅限 SRT/VTT）。"
            "渲染 SRT/VTT 中的单词级时间戳需要此功能。"
        )
        scroll_layout.addRow(self.highlight_words_checkbox)
        
        self.skip_existing_subtitles_checkbox = QCheckBox("跳过已有字幕文件")
        self.skip_existing_subtitles_checkbox.setObjectName("skip_existing_subtitles_checkbox")
        self.skip_existing_subtitles_checkbox.setToolTip(
            "如果输出目录中已存在同名字幕文件则跳过，不覆盖。"
            "取消勾选将覆盖现有文件。"
        )
        scroll_layout.addRow(self.skip_existing_subtitles_checkbox)
        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(0.0, 1.0)
        self.temperature.setSingleStep(0.1)
        self.temperature.setDecimals(1)
        self.temperature.setToolTip("值越高随机性越大；值越低结果越一致。")
        scroll_layout.addRow("温度：", self.temperature)
        self.beam_size = QSpinBox()
        self.beam_size.setRange(1, 100)
        self.beam_size.setToolTip("解码使用的束数（温度为 0 时）。")
        scroll_layout.addRow("束大小：", self.beam_size)
        self.best_of = QSpinBox()
        self.best_of.setRange(1, 100)
        self.best_of.setToolTip("温度 > 0 时考虑的候选项数量。")
        scroll_layout.addRow("最佳候选数：", self.best_of)
        self.patience = QDoubleSpinBox()
        self.patience.setRange(0.0, 10.0)
        self.patience.setSingleStep(0.1)
        self.patience.setDecimals(1)
        self.patience.setToolTip("束搜索耐心值；值越高可能提高准确率。")
        scroll_layout.addRow("耐心值：", self.patience)
        self.initial_prompt = QTextEdit()
        self.initial_prompt.setMaximumHeight(80)
        self.initial_prompt.setToolTip("用于引导转录的可选文本。")
        scroll_layout.addRow("初始提示：", self.initial_prompt)
        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        layout = QVBoxLayout(tab)
        layout.addWidget(scroll)

    def setup_vad_tab(self, tab):
        scroll = QScrollArea()
        scroll_widget = QWidget()
        layout = QVBoxLayout(scroll_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        vad_group = QGroupBox("语音活动检测")
        vad_layout = QFormLayout(vad_group)
        vad_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        vad_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        vad_layout.setHorizontalSpacing(10)
        vad_layout.setVerticalSpacing(4)
        vad_layout.setContentsMargins(8, 8, 8, 8)

        self.vad_filter = QCheckBox("启用 VAD 过滤")
        self.vad_filter.setObjectName("vad_filter_checkbox")
        self.vad_filter.setToolTip(
            "启用语音活动检测以过滤非语音。"
        )
        vad_layout.addRow(self.vad_filter)
        vad_hint = QLabel("提示：如果轻声语音丢失，请尝试禁用 VAD 或降低阈值。")
        vad_hint.setWordWrap(True)
        vad_hint.setStyleSheet("color: #a0a0a0;")
        vad_layout.addRow(vad_hint)
        self.vad_method = QComboBox()
        self.vad_method.addItems(['silero_v4_fw', 'silero_v5_fw', 'silero_v3', 'silero_v4', 'silero_v5', 'pyannote_v3', 'pyannote_onnx_v3', 'auditok', 'webrtc'])
        self.vad_method.setToolTip("选择 VAD 后端。")
        vad_layout.addRow("VAD 方法：", self.vad_method)
        self.vad_device = QComboBox()
        self.vad_device.addItems(["Auto", "CUDA", "CPU"])
        self.vad_device.setToolTip("选择 pyannote VAD 的设备。Auto 遵循推荐设置。")
        vad_layout.addRow("VAD 设备：", self.vad_device)
        self.vad_threshold = QDoubleSpinBox()
        self.vad_threshold.setRange(0.0, 1.0)
        self.vad_threshold.setSingleStep(0.01)
        self.vad_threshold.setDecimals(2)
        self.vad_threshold.setToolTip(
            "值越高对语音的判定越严格。"
        )
        self.vad_threshold.setStyleSheet(
            "QDoubleSpinBox { padding-left: 0px; }"
            "QDoubleSpinBox QLineEdit { padding-left: 0px; margin-left: 0px; }"
        )
        vad_layout.addRow("VAD 阈值：", self.vad_threshold)
        self.vad_min_speech = QSpinBox()
        self.vad_min_speech.setRange(0, 10000)
        self.vad_min_speech.setSuffix(" ms")
        self.vad_min_speech.setToolTip(
            "将片段视为语音的最小持续时长。"
        )
        self.vad_min_speech.setStyleSheet(
            "QSpinBox { padding-left: 0px; }"
            "QSpinBox QLineEdit { padding-left: 0px; margin-left: 0px; }"
        )
        vad_layout.addRow("最小语音时长：", self.vad_min_speech)

        layout.addWidget(vad_group)

        engine_group = QGroupBox("转录引擎")
        engine_layout = QVBoxLayout(engine_group)
        engine_layout.setContentsMargins(8, 8, 8, 8)
        engine_layout.setSpacing(6)

        self.use_python_backend_checkbox = QCheckBox("使用 Python 后端（兼容 RTX 50 系列显卡）")
        self.use_python_backend_checkbox.setObjectName("use_python_backend_checkbox")
        self.use_python_backend_checkbox.setToolTip(
            "使用 Python 直接调用 faster-whisper 和 pyannote，而非外部 exe。\n"
            "适用于 RTX 50 系列（Blackwell）显卡。需要已安装 faster-whisper 和 pyannote.audio。\n"
            "勾选后转录、VAD、说话人分离全部使用 Python 库而非 exe。"
        )
        self.use_python_backend_checkbox.toggled.connect(self.save_combo_setting)
        engine_layout.addWidget(self.use_python_backend_checkbox)

        self.max_segment_spin = QSpinBox()
        self.max_segment_spin.setRange(0, 120)
        self.max_segment_spin.setValue(15)
        self.max_segment_spin.setSuffix(" 秒")
        self.max_segment_spin.setToolTip("字幕每段最大时长（秒）。设为 0 则使用 faster-whisper 默认分段。\n超过此时长会在句号处切分，保证每段为完整句子。")
        self.max_segment_spin.setObjectName("max_segment_spin")
        self.max_segment_spin.valueChanged.connect(self.save_combo_setting)
        max_seg_row = QFormLayout()
        max_seg_row.setContentsMargins(0, 4, 0, 0)
        max_seg_row.addRow("最大段长：", self.max_segment_spin)
        engine_layout.addLayout(max_seg_row)
        layout.addWidget(engine_group)

        diarize_group = QGroupBox("说话人分离")
        diarize_layout = QVBoxLayout(diarize_group)
        diarize_layout.setContentsMargins(8, 8, 8, 8)
        diarize_layout.setSpacing(6)

        self.diarize_enable = QCheckBox("启用说话人分离")
        self.diarize_enable.setObjectName("diarize_enable_checkbox")
        self.diarize_enable.setToolTip("识别说话人切换并标记片段。")
        diarize_layout.addWidget(self.diarize_enable)

        diarize_hint = QLabel("提示：说话人分离在 GPU 上可能占用大量内存；如遇 OOM 错误请尝试 CPU。")
        diarize_hint.setWordWrap(True)
        diarize_hint.setStyleSheet("color: #a0a0a0;")
        diarize_layout.addWidget(diarize_hint)

        self.diarize_controls_container = QWidget()
        diarize_controls_layout = QFormLayout(self.diarize_controls_container)
        diarize_controls_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        diarize_controls_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        diarize_controls_layout.setHorizontalSpacing(10)
        diarize_controls_layout.setVerticalSpacing(4)
        diarize_controls_layout.setContentsMargins(0, 6, 0, 0)

        self.diarize_backend = QComboBox()
        self.diarize_backend.addItems(["pyannote_v3.1", "pyannote_v3.0", "reverb_v1", "reverb_v2"])
        self.diarize_backend.setToolTip("选择说话人分离后端。")
        diarize_controls_layout.addRow("后端：", self.diarize_backend)

        self.diarize_device = QComboBox()
        self.diarize_device.addItems(["Auto", "CUDA", "CPU"])
        self.diarize_device.setToolTip("选择说话人分离设备。Auto 遵循后端默认设置。")
        diarize_controls_layout.addRow("设备：", self.diarize_device)

        self.diarize_num_speakers = QSpinBox()
        self.diarize_num_speakers.setRange(0, 30)
        self.diarize_num_speakers.setToolTip("固定说话人数量。设为 0 禁用。")
        diarize_controls_layout.addRow("固定说话人：", self.diarize_num_speakers)

        self.diarize_min_speakers = QSpinBox()
        self.diarize_min_speakers.setRange(0, 30)
        self.diarize_min_speakers.setToolTip("最少说话人数量。设为 0 禁用。")
        diarize_controls_layout.addRow("最少说话人：", self.diarize_min_speakers)

        self.diarize_max_speakers = QSpinBox()
        self.diarize_max_speakers.setRange(0, 30)
        self.diarize_max_speakers.setToolTip("最多说话人数量。设为 0 禁用。")
        diarize_controls_layout.addRow("最多说话人：", self.diarize_max_speakers)

        self.diarize_only_checkbox = QCheckBox("仅说话人分离（跳过转录）")
        self.diarize_only_checkbox.setObjectName("diarize_only_checkbox")
        self.diarize_only_checkbox.setToolTip(
            "运行说话人分离而不输出转录结果。"
        )
        diarize_controls_layout.addRow(self.diarize_only_checkbox)

        self.diarize_return_embeddings_checkbox = QCheckBox("返回嵌入向量")
        self.diarize_return_embeddings_checkbox.setObjectName("diarize_return_embeddings_checkbox")
        self.diarize_return_embeddings_checkbox.setToolTip(
            "在说话人分离输出中包含说话人嵌入向量（高级）。"
        )
        diarize_controls_layout.addRow(self.diarize_return_embeddings_checkbox)

        diarize_layout.addWidget(self.diarize_controls_container)

        self.diarize_review_prompt_checkbox = QCheckBox("说话人分离后提示审核")
        self.diarize_review_prompt_checkbox.setObjectName("diarize_review_prompt_checkbox")
        self.diarize_review_prompt_checkbox.setToolTip(
            "说话人分离完成后显示提示以审核和重命名说话人。"
        )
        self.diarize_review_prompt_checkbox.setChecked(True)
        diarize_layout.addWidget(self.diarize_review_prompt_checkbox)

        self.diarize_review_button = QPushButton("审核说话人分离结果")
        self.diarize_review_button.setToolTip("审核片段并重命名说话人。")
        self.diarize_review_button.setVisible(False)
        self.diarize_review_button.clicked.connect(self.show_diarization_review_dialog)
        diarize_layout.addWidget(self.diarize_review_button)

        layout.addWidget(diarize_group)
        layout.addStretch()

        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)

        self.diarize_enable.toggled.connect(self.update_diarization_controls)
        self.diarize_num_speakers.valueChanged.connect(self.update_diarization_controls)
        self.diarize_min_speakers.valueChanged.connect(self.update_diarization_controls)
        self.diarize_max_speakers.valueChanged.connect(self.update_diarization_controls)
        self.update_diarization_controls(self.diarize_enable.isChecked())

    def setup_audio_tab(self, tab):
        scroll = QScrollArea()
        scroll_widget = QWidget()
        layout = QVBoxLayout(scroll_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        pre_group = QGroupBox("预处理")
        self.audio_pre_group = pre_group
        pre_layout = QFormLayout(pre_group)
        pre_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        pre_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        pre_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        pre_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        pre_layout.setHorizontalSpacing(10)
        pre_layout.setVerticalSpacing(4)
        pre_layout.setContentsMargins(8, 8, 8, 8)

        self.ff_mp3 = QCheckBox("转换为 MP3")
        self.ff_mp3.setObjectName("ff_mp3_checkbox")
        self.ff_mp3.setToolTip("处理前将输入音频转换为 MP3。")
        pre_layout.addRow(self.ff_mp3)

        self.audio_preprocess_enable = QCheckBox("启用音频预处理")
        self.audio_preprocess_enable.setObjectName("audio_preprocess_enable")
        pre_layout.addRow(self.audio_preprocess_enable)

        self.keep_preprocessed_audio = QCheckBox("保留预处理音频文件")
        self.keep_preprocessed_audio.setObjectName("keep_preprocessed_audio_checkbox")
        self.keep_preprocessed_audio.setToolTip("将临时 WAV 文件保留在输出文件夹中。")
        pre_layout.addRow(self.keep_preprocessed_audio)

        self.audio_gain_label = QLabel("增益：")
        self.audio_gain = QDoubleSpinBox()
        self.audio_gain.setRange(-30.0, 30.0)
        self.audio_gain.setSingleStep(0.5)
        self.audio_gain.setDecimals(1)
        self.audio_gain.setSuffix(" dB")
        self.audio_gain.setToolTip("转录前增强或减弱输入音频。")
        self.audio_gain.setValue(0.0)
        pre_layout.addRow(self.audio_gain_label, self.audio_gain)

        layout.addWidget(pre_group)

        norm_group = QGroupBox("标准化")
        self.audio_norm_group = norm_group
        norm_layout = QFormLayout(norm_group)
        norm_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        norm_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        norm_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        norm_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        norm_layout.setHorizontalSpacing(10)
        norm_layout.setVerticalSpacing(4)
        norm_layout.setContentsMargins(8, 8, 8, 8)

        self.audio_normalize = QCheckBox("标准化响度 (LUFS)")
        self.audio_normalize.setObjectName("audio_normalize_checkbox")
        norm_layout.addRow(self.audio_normalize)

        self.audio_lufs_target_label = QLabel("目标 LUFS：")
        self.audio_lufs_target = QDoubleSpinBox()
        self.audio_lufs_target.setRange(-30.0, -10.0)
        self.audio_lufs_target.setSingleStep(0.5)
        self.audio_lufs_target.setDecimals(1)
        self.audio_lufs_target.setSuffix(" LUFS")
        self.audio_lufs_target.setToolTip("标准化的目标响度。")
        self.audio_lufs_target.setValue(-16.0)
        norm_layout.addRow(self.audio_lufs_target_label, self.audio_lufs_target)

        self.audio_true_peak_enable = QCheckBox("限制真峰值")
        self.audio_true_peak_enable.setObjectName("audio_true_peak_checkbox")
        self.audio_true_peak_enable.setChecked(True)
        norm_layout.addRow(self.audio_true_peak_enable)

        self.audio_true_peak_label = QLabel("真峰值：")
        self.audio_true_peak = QDoubleSpinBox()
        self.audio_true_peak.setRange(-6.0, 0.0)
        self.audio_true_peak.setSingleStep(0.1)
        self.audio_true_peak.setDecimals(1)
        self.audio_true_peak.setSuffix(" dBTP")
        self.audio_true_peak.setToolTip("标准化时的真峰上限。")
        self.audio_true_peak.setValue(-1.5)
        norm_layout.addRow(self.audio_true_peak_label, self.audio_true_peak)

        self.audio_lra_label = QLabel("目标 LRA：")
        self.audio_lra = QDoubleSpinBox()
        self.audio_lra.setRange(1.0, 20.0)
        self.audio_lra.setSingleStep(0.5)
        self.audio_lra.setDecimals(1)
        self.audio_lra.setSuffix(" LU")
        self.audio_lra.setToolTip("标准化的响度范围目标。")
        self.audio_lra.setValue(11.0)
        norm_layout.addRow(self.audio_lra_label, self.audio_lra)

        layout.addWidget(norm_group)

        self.audio_analyze_button = QPushButton("分析响度")
        self.audio_analyze_button.clicked.connect(self.analyze_loudness)
        self.audio_analyze_button.setMinimumHeight(28)
        self.audio_analyze_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.audio_analyze_button)
        self.audio_quiet_preset_button = QPushButton("轻声语音预设")
        self.audio_quiet_preset_button.setCheckable(True)
        self.audio_quiet_preset_button.toggled.connect(self.toggle_quiet_speech_preset)
        self.audio_quiet_preset_button.setMinimumHeight(28)
        self.audio_quiet_preset_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.audio_quiet_preset_button)
        layout.addStretch()

        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)

        self.audio_preprocess_enable.toggled.connect(self.update_audio_preprocess_controls)
        self.audio_normalize.toggled.connect(self.update_audio_normalize_controls)
        self.audio_true_peak_enable.toggled.connect(self.update_audio_normalize_controls)
        self.update_audio_preprocess_controls(self.audio_preprocess_enable.isChecked())
        self.update_audio_normalize_controls(self.audio_normalize.isChecked())

