"""Conservative company disambiguation. These rules do not verify the facts of a story."""
import re
OFF=re.compile(r"\b(?:NBA|Milwaukee Bucks|Gary Trent|Trent Alexander|Trent Bridge|Nottingham Trent|Trent University|Trent Boult|Premier League|IPL auction|cricket score|SMNS/CAD|Siemens AG CDR)\b",re.I)
FIN=re.compile(r"\b(?:shares?|stocks?|BSE|NSE|rupees?|crore|profit|dividend|revenue|earnings|results|quarter|Q[1-4]|guidance|margin|EBITDA|PAT|contract|board|stake|SEBI)\b|₹",re.I)
RULES={
'TRENT':r'\b(?:Trent (?:Ltd|Limited|shares?|stock|profit|results|Q[1-4])|Westside|Zudio|Tata Group|NSE:? *Trent)\b',
'TCS':r'\b(?:Tata Consultancy|TCS)\b',
'ITC':r'\bITC\b',
'IDEA':r'\bVodafone Idea\b',
'OIL':r'\bOil India\b',
'BEL':r'\bBharat Electronics\b|\bBEL (?:shares?|stock|profit|Q[1-4]|wins|secures|bags|receives|gets|orders?|results|earnings)\b|\bNSE:? *BEL\b',
'BSE':r'\bBSE (?:Ltd|Limited|shares?|stock|profit|results)\b',
'SAIL':r'\b(?:Steel Authority|SAIL (?:shares?|stock|profit|results|Ltd))\b',
'HAL':r'\b(?:Hindustan Aeronautics|HAL (?:shares?|stock|profit|results|wins|secures))\b',
'SIEMENS':r'\b(?:Siemens (?:India|Ltd|Limited)|NSE:? *Siemens)\b'}
def eligible(sym,title):
    s=sym.split('.')[0]
    t=title.rsplit(' - ',1)[0]
    if s=='TCS' and re.search(r'\b(?:Tecsys|Container Store|TCS\s*:\s*(?:CA|US)|TCS\.(?:TO|L)|(?:TSX|TSXV|NYSE|NASDAQ|LSE)\s*:\s*TCS)\b',title,re.I):return False
    if OFF.search(t):return False
    if s=='BEL' and re.search(r'\bBEL (?:Fuse|Group|Canada)\b',t,re.I):return False
    if s=='TITAN' and re.search(r'\btitan (?:minerals|international|machinery|pharmaceuticals)\b',t,re.I):return False
    if s=='TCS' and re.search(r'\b(?:tax collected at source|TDS|LRS|foreign remittance|income tax)\b',t,re.I) and 'Tata Consultancy' not in t:return False
    if s=='SBIN' and re.search(r'\bSBI (?:life|mf|mutual|cards?|general|securities|funds|ETF)\b',t,re.I) and not re.search('State Bank of India',t,re.I):return False
    if s in RULES and not re.search(RULES[s],t,re.I):return False
    if s in {'TRENT','SAIL','HAL','SIEMENS','BSE'} and not FIN.search(t):return False
    return True
