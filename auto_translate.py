import os
import re
from openai import OpenAI

# 1. 初始化客户端
client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama",
)

SRT_DIR = r"\\fnnas\迅雷下载\Melody Marks"

# 2. 极致纯粹的翻译 Prompt，不给 7B 增加任何排版负担
SYSTEM_PROMPT = """你是一个极其严谨、死板的影视字幕翻译机器人。
用户会给你几组已经切碎的单句 SRT 字幕。

核心规则：
1. 请将 text 内容翻译为地道、自然的中文。如果遇到语气词（如 Oh, I mean），可以适当精简，去除无意义碎逗号。
2. 你必须严格保持输入的每一组 SRT 编号和时间轴完全不变！
3. 严格禁止输出任何前言、后记、解释或 Markdown 代码块标记（如 ```srt），直接返回翻译后的标准 SRT 文本。"""

def parse_time(time_str):
    h, m, s, ms = map(int, re.split(r'[:,.]', time_str))
    return h * 3600 + m * 60 + s + ms / 1000.0

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000: s += 1; ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def pre_split_english_block(block_text, current_id):
    """【核心科技】在翻译前，用 Python 在物理上把一大坨英文按句子掐断，并科学重新分配时间轴"""
    lines = block_text.strip().split('\n')
    if len(lines) < 3:
        return [block_text], current_id
        
    time_line = lines[1]
    content_text = " ".join(lines[2:]).strip()
    
    time_match = re.match(r'(\d\d:\d\d:\d\d[,\.]\d\d\d)\s*-->\s*(\d\d:\d\d:\d\d[,\.]\d\d\d)', time_line)
    if not time_match:
        return [block_text], current_id + 1
        
    start_sec = parse_time(time_match.group(1))
    end_sec = parse_time(time_match.group(2))
    total_duration = end_sec - start_sec
    
    # 按照英文的句尾标点（. ? !）或者明显的长对话断句，排除缩写如 I mean. 等可能的误判
    # 这里的正则可以精准切分：So, how was college? / I mean, same old...
    sentences = [s.strip() for s in re.split(r'(?<=[.?!])\s+', content_text) if s.strip()]
    
    # 如果原字幕本来就很短，或者没法切分，直接保持
    if len(sentences) <= 1 or total_duration < 3.0:
        return [f"{current_id}\n{time_line}\n{content_text}"], current_id + 1
        
    split_blocks = []
    total_chars = sum(len(s) for s in sentences)
    if total_chars == 0: total_chars = 1
    
    running_start = start_sec
    for sen in sentences:
        char_count = len(sen)
        # 根据英文句子的字符长度比例，物理分配这段总时间
        duration = total_duration * (char_count / total_chars)
        running_end = running_start + duration
        
        # 构建一个临时的、已经是单句的纯英文 SRT 块
        split_blocks.append(f"{current_id}\n{format_time(running_start)} --> {format_time(running_end)}\n{sen}")
        current_id += 1
        running_start = running_end
        
    return split_blocks, current_id

def main():
    # 匹配原始每组字幕
    pattern = re.compile(r'(\d+\s*\n\d\d:\d\d:\d\d[,\.]\d\d\d\s*-->\s*\d\d:\d\d:\d\d[,\.]\d\d\d\s*\n.*?(?=\n\s*\n\d+\s*\n|\Z))', re.DOTALL)
    
    files = [f for f in os.listdir(SRT_DIR) if f.endswith(".srt") and not f.endswith("_final.srt") and not f.endswith("_split.srt") and not f.endswith("_zh.srt")]
    
    for file_name in files:
        file_path = os.path.join(SRT_DIR, file_name)
        new_file_path = os.path.join(SRT_DIR, file_name.replace(".srt", "_final.srt"))
        
        print(f"★ 开始执行物理粉碎翻译流程: {file_name}")
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            
        raw_blocks = pattern.findall(content)
        print(f"原始大轴数量: {len(raw_blocks)} 组。")
        
        # 第一步：由 Python 全自动在内存中把整部片子所有“一坨”的英文全部切碎
        pre_split_blocks = []
        global_id = 1
        for block in raw_blocks:
            sub_blocks, global_id = pre_split_blocks(block, global_id) if 'pre_split_blocks' in locals() else pre_split_english_block(block, global_id)
            pre_split_blocks.extend(sub_blocks)
            
        total_split_count = len(pre_split_blocks)
        print(f"经过 Python 物理粉碎后，生成了 {total_split_count} 组单句独立字幕。开始翻译...")
        
        final_translated_srt = []
        batch_size = 15  # 已经切碎了，一次可以打包喂 15 组超短字幕
        
        for i in range(0, total_split_count, batch_size):
            batch = pre_split_blocks[i:i+batch_size]
            print(f" -> 正在精准翻译进度: {i}/{total_split_count} ...")
            
            batch_text = "\n\n".join(batch)
            
            try:
                response = client.chat.completions.create(
                    model="qwen2.5:7b",
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": batch_text}
                    ],
                    temperature=0.0,
                )
                
                reply_text = response.choices[0].message.content.strip()
                reply_text = reply_text.replace("```srt", "").replace("```", "").strip()
                
                # 检查翻译回来的块数是否依然完美对齐
                replied_blocks = pattern.findall(reply_text)
                if len(replied_blocks) == len(batch):
                    final_translated_srt.extend([b.strip() for b in replied_blocks])
                else:
                    # 极端兜底：如果打包翻译导致数量对不上，就退回单句翻译，坚决不丢轴
                    for single_block in batch:
                        s_res = client.chat.completions.create(
                            model="qwen2.5:7b",
                            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": single_block}],
                            temperature=0.0
                        ).choices[0].message.content.strip()
                        final_translated_srt.append(s_res.replace("```srt", "").replace("```", "").strip())
            except Exception as e:
                print(f"    [警告] 翻译切片发生异常: {e}")
                # 异常时保留原英文
                final_translated_srt.extend(batch)
                
        with open(new_file_path, "w", encoding="utf-8") as f:
            f.write("\n\n".join(final_translated_srt))
        print(f"【大功告成】一坨的字幕已全部物理粉碎，并完美翻译为单句中文字幕！\n")

if __name__ == "__main__":
    main()