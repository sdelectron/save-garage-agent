
import hashlib, json, time, uuid
from pathlib import Path
from .errors import WrapperError
REDACT=("token","key","secret","password","cookie","auth","sas")
def _clean(obj):
    if isinstance(obj,dict):
        return {k:_clean(v) for k,v in obj.items() if not any(r in k.casefold() for r in REDACT)}
    if isinstance(obj,list): return [_clean(x) for x in obj]
    return obj
class AuditLog:
    def __init__(self, path=None): self.path=Path(path) if path else None; self.entries=[]
    def record(self, actor, tool, detail):
        e={"at":time.time(),"actor":actor,"tool":tool,"detail":_clean(detail)}
        self.entries.append(e)
        if self.path:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with self.path.open("a",encoding="utf-8") as f: f.write(json.dumps(e)+"\n")
        return e
class ApprovalGate:
    """Single-use approvals bound to a proposal hash. the owner approves out-of-band;
    the service only accepts a token minted for that exact hash."""
    def __init__(self, ttl=900): self.ttl=ttl; self._pending={}
    def mint(self, proposal_hash, scope):
        token=uuid.uuid4().hex
        self._pending[token]=(proposal_hash,scope,time.time()+self.ttl)
        return token
    def consume(self, token, proposal_hash, scope):
        rec=self._pending.pop(token,None)
        if rec is None: raise WrapperError("approval_required","no valid approval for this action")
        h,s,exp=rec
        if time.time()>exp: raise WrapperError("proposal_expired","approval expired; re-propose")
        if h!=proposal_hash or s!=scope:
            raise WrapperError("approval_mismatch","approval does not match this exact proposal/scope")
        return True
def proposal_hash(payload):
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
class BackupManager:
    """Scaffolding: records backup intents; real copy wired in Phase 4.
    backup_fn(slot)->backup_id is injected (upstream backup endpoint or file copy)."""
    def __init__(self, backup_fn=None): self.backup_fn=backup_fn; self.records=[]
    def backup(self, slot, reason):
        if self.backup_fn is None:
            raise WrapperError("backup_unavailable","no backup mechanism wired; refusing to write")
        bid=self.backup_fn(slot,reason)
        if not bid: raise WrapperError("backup_failed","backup failed; refusing to write")
        rec={"id":bid,"slot":slot,"reason":reason,"at":time.time()}; self.records.append(rec); return rec
