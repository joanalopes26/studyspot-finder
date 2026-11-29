import json

with open("scratch/body_full.json", "r", encoding="utf-8") as f:
    data = json.load(f)

content = data.get("content", [])
print(f"Total elements: {len(content)}")

empty_paragraphs = 0
tables = 0
headings = 0
text_len = 0

for i, el in enumerate(content):
    if "paragraph" in el:
        p = el["paragraph"]
        text = "".join([e.get("textRun", {}).get("content", "") for e in p.get("elements", [])])
        style = p.get("paragraphStyle", {}).get("namedStyleType", "")
        if text.strip() == "":
            empty_paragraphs += 1
        else:
            text_len += len(text)
            if "HEADING" in style or style in ["TITLE", "SUBTITLE"]:
                headings += 1
                print(f"[{i}] {style}: '{text.strip()[:60]}'")
    elif "table" in el:
        tables += 1
        t = el["table"]
        print(f"[{i}] TABLE: {t.get('rows')} rows x {t.get('columns')} cols")

print(f"\nSummary:")
print(f"Empty paragraphs: {empty_paragraphs}")
print(f"Tables: {tables}")
print(f"Headings: {headings}")
print(f"Non-empty text length: {text_len} chars")
