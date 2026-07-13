"""Info / diagnostic dialog methods for WhisperGUI, extracted as a mixin.

Contains: show_info_dialog, open_wiki_page, show_debug_log_dialog,
show_hardware_info, show_software_information, diagnose_gpu_detection.
"""

import logging
import os
import platform
import sys
import webbrowser

from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QVBoxLayout,
)
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices

from config import APP_VERSION
from utils import format_path_for_display, detect_faster_whisper_binary_version, get_app_directory
from python_utils import (
    enumerate_python_runtimes, get_execution_environment,
    get_executable_fallback_path, get_python_probe_log,
)
from ytdlp_utils import (
    get_python_update_plan, evaluate_yt_dlp_version_status,
    get_ytdlp_installation_info, set_ytdlp_debug_logging_enabled,
)
from gui_components import (
    show_setup_information, show_setup_critical, show_setup_warning,
    set_model_download_logging_enabled, get_model_download_log_path,
)
from gpu_utils import detect_hardware_capabilities
from converter_utils import get_converter_bundle_dir, get_converter_python_path


class InfoDialogsMixin:
    """Mixin providing info/diagnostic dialog methods for WhisperGUI."""

    def show_info_dialog(self, title, message, min_width=520, min_height=180):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setMinimumSize(min_width, min_height)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(10)

        label = QLabel(message)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(label)

        close_button = QPushButton("关闭")
        close_button.clicked.connect(dialog.accept)
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

        dialog.exec()

    def open_wiki_page(self):
        """Open the project wiki in the default browser."""
        try:
            webbrowser.open("https://github.com/cbro33/Faster-Whisper-XXL-GUI/wiki")
        except Exception as e:
            logging.error(f"Error opening wiki page: {e}")

    def show_debug_log_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("调试日志")
        dialog.setModal(True)
        dialog.setMinimumSize(560, 300)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 14, 22, 22)
        layout.setSpacing(14)

        title_label = QLabel("调试日志记录")
        title_label.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title_label)

        info_label = QLabel(
            "<div>启用调试并将日志写入 <b>debug_log.txt</b>。</div>"
            "<div style='margin-top:10px;'>日志包含：</div>"
            "<ul style='margin-top:8px; margin-bottom:0;'>"
            "<li>模型下载生命周期（开始、取消、完成）</li>"
            "<li>模型大小检测来源（HEAD/API/header）</li>"
            "<li>运行参数（模型、任务、设备、计算类型）</li>"
            "<li>输出格式和高级开关（VAD、词级时间戳、MP3）</li>"
            "</ul>"
        )
        info_label.setWordWrap(True)
        info_label.setTextFormat(Qt.TextFormat.RichText)
        info_label.setStyleSheet("font-size: 14px; line-height: 1.25;")
        layout.addWidget(info_label)
        layout.addSpacing(10)

        enabled_checkbox = QCheckBox("启用调试日志")
        enabled_checkbox.setChecked(self.settings.get("debug_model_download_logging", False))
        enabled_checkbox.setStyleSheet("margin-top: 6px; margin-bottom: 8px; font-size: 14px;")
        layout.addWidget(enabled_checkbox)

        button_row = QHBoxLayout()
        open_button = QPushButton("打开日志")
        clear_button = QPushButton("清除日志")
        close_button = QPushButton("关闭")
        for button in (open_button, clear_button, close_button):
            button.setMinimumWidth(110)
            button.setMinimumHeight(34)
        button_row.addWidget(open_button)
        button_row.addWidget(clear_button)
        button_row.addStretch()
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

        def on_toggle():
            enabled = enabled_checkbox.isChecked()
            self.settings["debug_model_download_logging"] = enabled
            self.save_settings_to_file()
            set_model_download_logging_enabled(enabled)
            set_ytdlp_debug_logging_enabled(enabled)

        enabled_checkbox.toggled.connect(on_toggle)

        def on_open():
            log_path = get_model_download_log_path()
            if not os.path.exists(log_path) or os.path.getsize(log_path) == 0:
                QMessageBox.information(self, "调试日志", "未找到调试日志。")
                return
            QDesktopServices.openUrl(QUrl.fromLocalFile(log_path))

        def on_clear():
            log_path = get_model_download_log_path()
            try:
                if not os.path.exists(log_path) or os.path.getsize(log_path) == 0:
                    QMessageBox.information(self, "调试日志", "没有要清除的调试日志。")
                    return
                with open(log_path, "w", encoding="utf-8"):
                    pass
                QMessageBox.information(self, "调试日志", "调试日志已清除。")
            except Exception as exc:
                QMessageBox.warning(self, "调试日志", f"无法清除日志文件：\n{exc}")

        open_button.clicked.connect(on_open)
        clear_button.clicked.connect(on_clear)
        close_button.clicked.connect(dialog.accept)

        dialog.exec()

    def show_hardware_info(self):
        """ Show current hardware information """
        try:
            hardware_info = detect_hardware_capabilities()
            info_text = "当前硬件信息：\n\n"

            if hardware_info["has_cuda"]:
                info_text += f"GPU：{hardware_info['gpu_name']}（{hardware_info['gpu_memory_gb']:.1f}GB VRAM）\n"
                info_text += f"CUDA 版本：{hardware_info['cuda_version']}\n"
            else:
                info_text += "GPU：未检测到兼容 CUDA 的 GPU\n"

            info_text += f"系统内存：{hardware_info['ram_gb']:.1f}GB\n"
            info_text += f"CPU 核心数：{hardware_info['cpu_cores']}\n"
            info_text += f"平台：{hardware_info['os_platform']}\n\n"

            if self.settings.get("hardware_optimized", False):
                info_text += "硬件优化：已应用\n"
                applied = self.settings.get("optimization_applied", {})
                if applied:
                    info_text += f"当前设置：\n"
                    info_text += f"• 设备：{applied.get('device', 'N/A')}\n"
                    info_text += f"• 模型：{applied.get('model', 'N/A')}\n"
                    info_text += f"• 计算类型：{applied.get('compute_type', 'N/A')}\n"
            else:
                info_text += "硬件优化：未应用\n"

            show_setup_information(self, "硬件信息", info_text)

        except Exception as e:
            logging.error(f"Error showing hardware info: {e}")
            show_setup_critical(self, "错误", f"无法获取硬件信息：{e}")

    def show_software_information(self):
        """Display detected versions, interpreters, and module paths"""
        try:
            info_lines = []
            execution_env = get_execution_environment()
            mode = "独立可执行文件" if getattr(sys, 'frozen', False) else "源代码（Python）"
            info_lines.append(f"应用程序模式：{mode}")
            info_lines.append(f"执行环境：{execution_env}")
            info_lines.append(f"应用版本：{APP_VERSION}")
            info_lines.append(f"应用目录：{format_path_for_display(get_app_directory())}")
            info_lines.append("")

            info_lines.append("当前 Python 进程：")
            info_lines.append(f"• 版本：{platform.python_version()} ({platform.python_implementation()})")
            info_lines.append(f"• 可执行文件：{format_path_for_display(get_executable_fallback_path())}")

            runtimes = enumerate_python_runtimes()
            info_lines.append("")
            bundle_dir = get_converter_bundle_dir()
            bundle_python = get_converter_python_path(bundle_dir)
            info_lines.append("转换器组件：")
            info_lines.append(f"• 组件目录：{format_path_for_display(bundle_dir)}")
            if bundle_python:
                info_lines.append(f"• Python：{format_path_for_display(bundle_python)}")
            else:
                info_lines.append("• Python：未找到（组件未安装）")
            info_lines.append("")
            info_lines.append("已检测到的 Python 解释器：")
            if runtimes:
                for runtime in runtimes:
                    pip_state = "pip 可用" if runtime.get("has_pip") else "pip 缺失"
                    commands = runtime.get("commands") or []
                    if commands:
                        cmd_summary = ", ".join(commands[:2])
                        if len(commands) > 2:
                            cmd_summary += " …"
                        cmd_summary = f" 通过 {cmd_summary}"
                    else:
                        cmd_summary = ""
                    info_lines.append(
                        f"• Python {runtime.get('version', 'unknown')}（{pip_state}{cmd_summary}）"
                    )
                    display_path = format_path_for_display(runtime.get("executable"))
                    if display_path:
                        info_lines.append(f"  可执行文件：{display_path}")
            else:
                info_lines.append("• 未检测到")

            source = self.settings.get("yt_dlp_source", "bundled")
            plan = get_python_update_plan()
            info_lines.append("")
            info_lines.append("yt-dlp 更新计划器：")
            if source == "path":
                info_lines.append("• 来源：EXE（自定义或 PATH）")
                info_lines.append("• 更新方法：手动（下载新的 yt-dlp.exe）")
            else:
                info_lines.append("• 来源：Python 模块（内置/当前环境）")
                info_lines.append(f"• 状态：{plan.get('status')}")
                if plan.get("status_detail"):
                    info_lines.append(f"• 详情：{plan['status_detail']}")
                python_info = plan.get("python_info")
                if python_info:
                    info_lines.append(
                        f"• 已选解释器：{python_info.get('display_name')} (Python {python_info.get('version')})"
                    )
                if plan.get("target_directory"):
                    info_lines.append(f"• 目标目录：{format_path_for_display(plan['target_directory'])}")

            probe_log = get_python_probe_log()
            failures = [e for e in probe_log if e.get("status") not in ("success",)]
            if plan.get("status") != "ready" and failures:
                info_lines.append("")
                info_lines.append("Python 探测诊断（失败的命令）：")
                for entry in failures[:5]:
                    detail = entry.get("detail")
                    if detail and len(detail) > 200:
                        detail = detail[:200] + "…"
                    cmd_label = " ".join(entry.get("command", [])) or "（未知）"
                    info_lines.append(
                        f"• {cmd_label}：{entry.get('status')}" + (f"（{detail}）" if detail else "")
                    )

            info_lines.append("")
            if source == "path":
                exe_version, exe_path, exe_error = self.get_ytdlp_exe_version()
                info_lines.append("yt-dlp EXE：")
                info_lines.append(f"• 版本：{exe_version or '未知'}")
                info_lines.append(f"• 位置：{format_path_for_display(exe_path) or '未知'}")
                if exe_error:
                    info_lines.append(f"• 状态：{exe_error}")
                version_status = evaluate_yt_dlp_version_status(exe_version)
            else:
                ytdlp_info = get_ytdlp_installation_info()
                info_lines.append("yt-dlp 模块：")
                info_lines.append(f"• 版本：{ytdlp_info.get('version') or '未找到'}")
                info_lines.append(f"• 位置：{format_path_for_display(ytdlp_info.get('path')) or '未知'}")
                info_lines.append(f"• 来源：{ytdlp_info.get('installation_type')}")
                version_status = evaluate_yt_dlp_version_status(ytdlp_info.get('version'))
            latest = version_status.get("latest_version")
            if latest:
                info_lines.append(f"• 最新版本：{latest}")
            status_label = version_status.get("status")
            if status_label == "up_to_date":
                info_lines.append("• 上游状态：已是最新")
            elif status_label == "behind" and version_status.get("releases_behind"):
                releases_behind = version_status["releases_behind"]
                plural = "s" if releases_behind != 1 else ""
                info_lines.append(
                    f"• 上游状态：落后 {releases_behind} 个版本"
                )
            elif status_label == "unknown":
                info_lines.append("• 上游状态：无法确定（版本不在发布列表中）")

            info_lines.append("")
            info_lines.append("Faster Whisper XXL GUI：")
            info_lines.append(f"• GUI 版本：{APP_VERSION}")
            if self.executable_path and os.path.exists(self.executable_path):
                fw_version = detect_faster_whisper_binary_version(self.executable_path)
                info_lines.append(f"• 后端二进制文件：{format_path_for_display(self.executable_path)}")
                info_lines.append(f"• 后端二进制版本：{fw_version or '未报告'}")
            else:
                info_lines.append("• 后端二进制文件：尚未初始化")

            info_text = "\n".join(info_lines)
            show_setup_information(self, "软件信息", info_text)
        except Exception as e:
            logging.error(f"Error showing software info: {e}")
            show_setup_warning(self, "软件信息", f"无法收集软件信息：\n{e}")

    def diagnose_gpu_detection(self):
        """ Run comprehensive GPU detection diagnostics """
        try:
            hardware_info = detect_hardware_capabilities()
            diag_text = "GPU 检测诊断\n\n"

            if hardware_info["has_cuda"]:
                diag_text += f"✅ 成功：通过 {hardware_info.get('detection_method', 'unknown')} 检测到 GPU\n\n"
                diag_text += f"GPU 名称：{hardware_info['gpu_name']}\n"
                diag_text += f"VRAM：{hardware_info['gpu_memory_gb']:.1f}GB\n"
                diag_text += f"CUDA 版本：{hardware_info['cuda_version']}\n\n"
                diag_text += "您的 GPU 已正确检测，CUDA 加速可用。"
            else:
                diag_text += "❌ 失败：未检测到兼容 CUDA 的 GPU\n\n"
                if hardware_info.get("detection_details"):
                    diag_text += "检测尝试：\n"
                    for detail in hardware_info["detection_details"]:
                        diag_text += f"• {detail}\n"
                    diag_text += "\n"

                diag_text += "排查步骤：\n"
                diag_text += "1. 安装支持 CUDA 的 PyTorch：\n"
                diag_text += "   pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121\n\n"
                diag_text += "2. 从 nvidia.com 更新 NVIDIA 驱动程序\n\n"
                diag_text += "3. 验证 Windows 是否检测到 NVIDIA GPU：\n"
                diag_text += "   - 打开设备管理器\n"
                diag_text += "   - 查看「显示适配器」部分\n"
                diag_text += "   - 寻找 NVIDIA GPU（无黄色警告图标）\n\n"
                diag_text += "4. 测试 nvidia-smi 命令：\n"
                diag_text += "   - 打开命令提示符\n"
                diag_text += "   - 运行：nvidia-smi\n"
                diag_text += "   - 应显示 GPU 信息\n\n"
                diag_text += "5. 安装驱动程序后重启计算机\n\n"
                diag_text += "在 GPU 正确检测之前将使用 CPU 模式。"

            show_setup_information(self, "GPU 检测诊断", diag_text)

        except Exception as e:
            logging.error(f"Error in GPU diagnostics: {e}")
            show_setup_critical(self, "诊断错误", f"无法运行 GPU 诊断：{e}")
