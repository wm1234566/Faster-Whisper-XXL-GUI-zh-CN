with open('src/python_whisper_backend.py', 'r', encoding='utf-8') as f:
    content = f.read()
idx = content.find('max_segment_duration=15')
print(repr(content[idx:idx+150]))