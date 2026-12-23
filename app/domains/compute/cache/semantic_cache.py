import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(slots=True)
class CacheEntry:key:str;response:object;expires_at:datetime;lineage_version:str;hit_count:int=0
class SemanticCache:
    def __init__(self):self.e={}
    @staticmethod
    def canonical_key(task_type,payload):return hashlib.sha256(json.dumps({'task_type':task_type,'payload':payload},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    def put(self,key,response,*,ttl_seconds,lineage_version):self.e[key]=CacheEntry(key,response,datetime.now(timezone.utc)+timedelta(seconds=ttl_seconds),lineage_version)
    def get(self,key,*,lineage_version):
        x=self.e.get(key)
        if not x or x.expires_at<=datetime.now(timezone.utc) or x.lineage_version!=lineage_version:self.e.pop(key,None);return None
        x.hit_count+=1;return x.response
