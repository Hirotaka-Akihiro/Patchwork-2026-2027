import json

wsl_path = r"\\wsl$\Ubuntu\home\apath\.local\state\goose\logs\llm_request.a4b18dcf-c771-487b-b59c-64299da564e9.jsonl"

thinking_chunks = []
text_chunks = []

with open(wsl_path, "r", encoding="utf-8") as f:
    for idx, line in enumerate(f):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        
        data = d.get("data")
        if isinstance(data, dict):
            for item in data.get("content", []):
                if isinstance(item, dict):
                    t = item.get("type")
                    if t == "thinking":
                        thinking_chunks.append(item.get("thinking", ""))
                    elif t == "text":
                        text_chunks.append(item.get("text", ""))
                    else:
                        print(f"Unknown item type: {t}, item: {item}")

full_thinking = "".join(thinking_chunks)
full_text = "".join(text_chunks)

print(f"Total thinking characters: {len(full_thinking)}")
print(f"Total text characters: {len(full_text)}")

with open("presentation/scripts/qwen_thinking.md", "w", encoding="utf-8") as out:
    out.write(full_thinking)

with open("presentation/scripts/qwen_text.md", "w", encoding="utf-8") as out:
    out.write(full_text)

print("Saved qwen_thinking.md and qwen_text.md successfully.")
