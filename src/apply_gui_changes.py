import py_compile

with open('src/gui_main.py', 'r', encoding='utf-8') as f:
    content = f.read()

old1 = 'self.diarize_max_speakers.valueChanged.connect(self.save_spinbox_setting)'
new1 = old1 + '\n        if getattr(self, "max_segment_spin", None):\n            self.max_segment_spin.valueChanged.connect(self.save_spinbox_setting)'
content = content.replace(old1, new1)

old2 = 'self.settings["diarize_max_speakers"] = self.diarize_max_speakers.value()\n        self.save_settings_to_file()'
new2 = 'self.settings["diarize_max_speakers"] = self.diarize_max_speakers.value()\n        if getattr(self, "max_segment_spin", None):\n            self.settings["max_segment_duration"] = self.max_segment_spin.value()\n        self.save_settings_to_file()'
content = content.replace(old2, new2)

old3 = 'self.diarize_max_speakers.setValue(self.settings.get("diarize_max_speakers", 0))'
new3 = old3 + '\n        if getattr(self, "max_segment_spin", None):\n            self.max_segment_spin.setValue(self.settings.get("max_segment_duration", 8))'
content = content.replace(old3, new3)

old4 = '"output_formats": selected_formats,\n        }'
new4 = '"output_formats": selected_formats,\n            "max_segment_duration": getattr(self, "max_segment_spin", None) and self.max_segment_spin.value() or 8,\n            "word_timestamps": getattr(self, "word_timestamps_checkbox", None) and self.word_timestamps_checkbox.isChecked(),\n        }'
content = content.replace(old4, new4)

with open('src/gui_main.py', 'w', encoding='utf-8') as f:
    f.write(content)

py_compile.compile('src/gui_main.py', doraise=True)
print('gui_main OK')