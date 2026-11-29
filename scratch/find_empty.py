import json

with open("scratch/body_full.json", "r", encoding="utf-8") as f:
    data = json.load(f)

content = data.get("content", [])
for i, el in enumerate(content):
    if "paragraph" in el:
        p = el["paragraph"]
        text = "".join([e.get("textRun", {}).get("content", "") for e in p.get("elements", [])])
        if text.strip() == "":
            print(f"Empty paragraph at element index {i} (start: {el.get('startIndex')}, end: {el.get('endIndex')})")
