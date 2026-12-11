
class WrapperError(Exception):
    def __init__(self, code, message, candidates=None):
        super().__init__(message); self.code=code; self.message=message; self.candidates=candidates or []
    def as_dict(self): return {"ok":False,"code":self.code,"message":self.message,"candidates":self.candidates}
class ApiError(WrapperError):
    def __init__(self, code, detail="", status=None):
        super().__init__(f"upstream_refused:{code}", detail or code); self.upstream_code=code; self.status=status
