"""Transparent headline evidence, not a trained news-to-return model."""
import re
POS = r'\b(profit growth|profit rises|profit jumps|wins order|order win|raises guidance|upgrade[ds]?|record revenue)\b'
NEG = r'\b(profit falls|profit drops|net loss|cuts guidance|downgrade[ds]?|fraud|default|regulatory penalty)\b'

def classify(title):
    if re.search(r'\b(?:profit|revenue|earnings|pat) (?:rises|jumps|grows|surges|climbs|increases)\b.*\b(?:cuts?|lowers?|slashes?|reduces?) (?:eps|guidance|outlook|estimates?)\b',title,re.I):return 'uncertain'
    if re.search(r'\b(?:tax demand|penalty order|court order|show cause|restraining order|order to pay|failed to|might|reportedly|rumor)\b',title,re.I):return 'uncertain'
    if re.search(r'\b(not|denies|denied|rumour|may|could|expected|forecast|likely)\b',title,re.I):return 'uncertain'
    if re.search(r'\b(?:cancelled|terminated|rejected|proposed|seeks|plans to|in talks|subject to|denial|unconfirmed)\b',title,re.I) and re.search(r'\b(?:signs|signed|bags|wins|secures)\b',title,re.I):return 'uncertain'
    title=re.sub(r'\b(signs|signed) (?:[\w₹,.]+\s+){0,6}contract\b','wins order',title,flags=re.I)
    title=re.sub(r'\b(net profit|revenue|earnings|profit) (surges|rallies|climbs|grows|soars|increases|rises|jumps)\b','profit rises',title,flags=re.I)
    title=re.sub(r'\b(net profit|revenue|earnings|profit) (declines|slumps|slides|plunges|shrinks|dips|drops|falls)\b','profit falls',title,flags=re.I)
    title=re.sub(r'\b(secures?|bags?|wins?|receives?) (?:[\w₹,.]+\s+){0,7}(?:contract|orders?|deal)\b','wins order',title,flags=re.I)
    title=re.sub(r'\b(order cancelled|order cancellation|loses contract|revenue warning|credit downgrade|profit warning|penalty imposed|imposes penalty|loan default|cuts outlook)\b','cuts guidance',title,flags=re.I)
    p=bool(re.search(POS,title,re.I)); n=bool(re.search(NEG,title,re.I))
    return 'positive' if p and not n else 'negative' if n and not p else 'uncertain'

def evidence(symbol):
    from live_research import research
    data=research(symbol)
    name=re.sub(r'\b(limited|ltd|private)\b','',data['name'],flags=re.I).strip()
    seen=set(); rows=[]
    for item in data['news']:
        title=item.get('title') or ''; key=title.lower().strip()
        if key in seen or not name or not re.search(r'\b'+re.escape(name)+r'\b',title,re.I):continue
        if re.search(r'share price.*(chart|live)|top \d+ stocks|shopping',title,re.I):continue
        seen.add(key); rows.append(dict(item,impact=classify(title)))
    data['news']=rows
    data['impact_counts']={k:sum(x['impact']==k for x in rows) for k in ('positive','negative','uncertain')}
    data['method']='Conservative headline rules; not verified events or price probabilities.'
    return data
