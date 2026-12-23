import re
URL=re.compile(r"https?://\S+|www\.\S+",re.I); CODE=re.compile(r"```.*?```",re.S); INLINE=re.compile(r"`([^`]+)`"); LINK=re.compile(r"\[([^\]]+)\]\([^)]+\)")
def render_for_speech(text):
    s=text or ""; s=CODE.sub(" ",s); s=LINK.sub(r"\1",s); s=URL.sub("ссылка",s); s=INLINE.sub(r"\1",s)
    s=re.sub(r"(?m)^\s{0,3}#{1,6}\s*","",s); s=re.sub(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+","",s); s=re.sub(r"[*_~]{1,3}","",s)
    s=s.replace("→"," затем ").replace("=>"," затем ").replace("&"," и ")
    s=re.sub(r"\bAPI\b","эй-пи-ай",s,flags=re.I); s=re.sub(r"\bURL\b","ю-ар-эл",s,flags=re.I); s=re.sub(r"\bUI\b","интерфейс",s,flags=re.I); s=re.sub(r"\bLLM\b","модель",s,flags=re.I)
    s=re.sub(r"[ \t]{2,}"," ",s); s=re.sub(r"\n{2,}",". ",s); s=re.sub(r"\s+([,.;!?])",r"\1",s); s=re.sub(r"([,.;!?])(?=\S)",r"\1 ",s)
    return s.strip()
