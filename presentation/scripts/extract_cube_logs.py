import glob
import json
import os

log_files = sorted(glob.glob("/home/apath/.local/state/goose/logs/llm_request.*.jsonl"), key=os.path.getmtime, reverse=True)[:5]

print("Scanning log files:", log_files)

all_thinking = []
all_text = []

for log_file in log_files:
    print(f"Reading {log_file}...")
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                if isinstance(entry, dict):
                    # Check body
                    body = entry.get("response", {}).get("body", "")
                    if body and isinstance(body, str):
                        for subline in body.splitlines():
                            if subline.startswith("data: "):
                                data_str = subline[6:].strip()
                                if data_str == "[DONE]":
                                    continue
                                try:
                                    d = json.loads(data_str)
                                    choices = d.get("choices", [])
                                    for c in choices:
                                        delta = c.get("delta", {})
                                        if "thinking" in delta:
                                            all_thinking.append(delta["thinking"])
                                        elif "reasoning_content" in delta:
                                            all_thinking.append(delta["reasoning_content"])
                                        if "content" in delta and delta["content"]:
                                            all_text.append(delta["content"])
                                except:
                                    pass
            except Exception as e:
                pass

thinking_str = "".join(all_thinking)
text_str = "".join(all_text)

print(f"Total thinking extracted: {len(thinking_str)} chars")
print(f"Total text extracted: {len(text_str)} chars")

with open("presentation/scripts/qwen_cube_thinking.md", "w", encoding="utf-8") as f:
    f.write(thinking_str)

with open("presentation/scripts/qwen_cube_text.md", "w", encoding="utf-8") as f:
    f.write(text_str)

if thinking_str:
    print("\n--- Thinking Sample ---\n", thinking_str[:2500])
if text_str:
    print("\n--- Text Sample ---\n", text_str[:2500])
