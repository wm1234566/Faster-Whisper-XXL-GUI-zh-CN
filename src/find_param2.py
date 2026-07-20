with open('src/python_whisper_backend.py', 'r', encoding='utf-8') as f:
    content = f.read()
idx = content.find('word_timestamps=True')
print(repr(content[idx:idx+80]))