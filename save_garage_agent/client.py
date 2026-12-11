
import json, urllib.request, urllib.error
from .errors import ApiError
class SaveGarageClient:
    """HTTP client for Save Garage engine. Transport injectable for tests.
    transport(method, url, headers, body_bytes) -> (status, json_or_None)"""
    def __init__(self, base_url="http://127.0.0.1:7283", token=None, transport=None):
        if not base_url.startswith("http://127.0.0.1:") and not base_url.startswith("http://localhost:"):
            raise ValueError("base_url must be loopback")
        self.base_url=base_url.rstrip("/"); self._token=token; self.transport=transport or self._http
    def _http(self, method, url, headers, body):
        req=urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw=r.read(); return r.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            raw=e.read()
            try: data=json.loads(raw) if raw else None
            except Exception: data=None
            return e.code, data
    def request(self, method, path, body=None):
        headers={"Host": self.base_url.split("//",1)[1], "Accept":"application/json"}
        if self._token: headers["X-SaveGarage-Token"]=self._token
        data=None
        if body is not None:
            headers["Content-Type"]="application/json"; data=json.dumps(body).encode()
        status, payload=self.transport(method, self.base_url+path, headers, data)
        if status>=400:
            code=(payload or {}).get("error","http_error"); detail=(payload or {}).get("detail","")
            raise ApiError(code, detail, status)
        return payload
    def get_state(self): return self.request("GET","/api/state")
    def get_slot(self,file): return self.request("GET",f"/api/slot?file={file}")
    def get_garage(self,file): return self.request("GET",f"/api/garage?file={file}")
    def get_garage_mods(self,model_hash): return self.request("GET",f"/api/garage/mods?model={model_hash}")
    def get_items_catalog(self): return self.request("GET","/api/items/catalog")
    def get_items(self,file): return self.request("GET",f"/api/items?file={file}")
    def get_garments(self): return self.request("GET","/api/garments")
    def get_completion(self,file): return self.request("GET",f"/api/completion?file={file}")
    def get_stats(self,file): return self.request("GET",f"/api/stats?file={file}")
    def preview(self,body): return self.request("POST","/api/preview",body)
    def patch(self,body): return self.request("POST","/api/patch",body)
    def restore(self,body=None): return self.request("POST","/api/restore",body or {})
    def outfit_check(self,file,edit): return self.request("POST","/api/outfit-editor/check",{"file":file,"edit":edit})
    def xbox_cloud(self,action,body=None): return self.request("POST",f"/api/xbox-cloud/{action}",body or {})
