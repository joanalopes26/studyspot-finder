import json

with open("scratch/body.json", "r", encoding="utf-8") as f:
    data = json.load(f)

for i, el in enumerate(data.get('content', [])):
    p_el = el.get('paragraph', {})
    text = ''.join([e.get('textRun', {}).get('content', '') for e in p_el.get('elements', [])]).strip()
    style = p_el.get('paragraphStyle', {}).get('namedStyleType', '')
    if any(k in text for k in ['3.1', '3.2', 'Goal 4', 'To evaluate', 'Table 2', 'References']):
        print(f"{i}: [{style}] '{text[:60]}' (start: {el.get('startIndex')}, end: {el.get('endIndex')})")
