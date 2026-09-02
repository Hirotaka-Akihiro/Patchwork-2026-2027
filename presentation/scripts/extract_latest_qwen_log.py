import os
import json

log_path = "/home/apath/.local/state/goose/logs/llm_request.0.jsonl"
out_thinking = "presentation/scripts/qwen_latest_thinking.md"
out_text = "presentation/scripts/qwen_latest_text.md"

thinking_chunks = []
text_chunks = []

with open(log_path, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
            # Check SSE / chunks format
            if isinstance(entry, dict):
                # Check response.body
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
                                        thinking_chunks.append(delta["thinking"])
                                    elif "reasoning_content" in delta:
                                        thinking_chunks.append(delta["reasoning_content"])
                                    if "content" in delta and delta["content"]:
                                        text_chunks.append(delta["content"])
                            except:
                                pass
        except Exception as e:
            pass

print(f"Extracted {len(thinking_chunks)} thinking chunks, {len(text_chunks)} text chunks.")

full_thinking = "".join(thinking_chunks)
full_text = "".join(text_chunks)

with open(out_thinking, "w", encoding="utf-8") as f:
    f.write(full_thinking)

with open(out_text, "w", encoding="utf-8") as f:
    f.write(full_text)

print(f"Thinking length: {len(full_thinking)} chars")
print(f"Text length: {len(full_text)} chars")
if full_thinking:
    print("\n--- Thinking Preview ---\n", full_thinking[:1000])
if full_text:
    print("\n--- Text Preview ---\n", full_text[:1000])
