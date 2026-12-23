import re,time
from dataclasses import dataclass
@dataclass
class WakeResult:
    accepted: bool
    text: str
    awakened: bool
class WakeGate:
    def __init__(self,wake_words=("фима","fima"),session_seconds=45):
        self.wake_words=tuple(x.casefold() for x in wake_words); self.session_seconds=session_seconds; self.active_until=0.0
    def _strip(self,text):
        raw=text.strip(); folded=raw.casefold()
        for word in self.wake_words:
            m=re.search(rf"(^|[\s,!.?;:—-]){re.escape(word)}([\s,!.?;:—-]|$)",folded)
            if m:
                a,b=m.span(); return True,(raw[:a]+" "+raw[b:]).strip(" \t\r\n,!.?;:—-")
        return False,raw
    def accept(self,text,now=None):
        now=time.monotonic() if now is None else now; awakened,clean=self._strip(text)
        if awakened:
            self.active_until=now+self.session_seconds; return WakeResult(True,clean,True)
        if now<self.active_until:
            self.active_until=now+self.session_seconds; return WakeResult(True,clean,False)
        return WakeResult(False,"",False)
