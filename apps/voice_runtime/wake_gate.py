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
        raw=text.strip()
        for word in self.wake_words:
            # Match on the original string, only at the start of an utterance.
            pattern = r'^["«“]?'+re.escape(word)+r'["»”]?(?=$|[\s,!.?;:—-])'
            m=re.match(pattern,raw,flags=re.IGNORECASE)
            if m:
                return True,raw[m.end():].lstrip(" \t\r\n,!.?;:—-")
        return False,raw
    def accept(self,text,now=None):
        now=time.monotonic() if now is None else now; awakened,clean=self._strip(text)
        if awakened:
            self.active_until=now+self.session_seconds; return WakeResult(True,clean,True)
        if now<self.active_until:
            self.active_until=now+self.session_seconds; return WakeResult(True,clean,False)
        return WakeResult(False,"",False)
