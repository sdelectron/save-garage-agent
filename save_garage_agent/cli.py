
import argparse, json, os, sys
from .client import SaveGarageClient
from .service import WrapperService
def main(argv=None):
    ap=argparse.ArgumentParser(prog="save-garage-agent")
    ap.add_argument("--base-url",default="http://127.0.0.1:7283")
    ap.add_argument("--token-env",default="SAVEGARAGE_TOKEN")
    sub=ap.add_subparsers(dest="cmd",required=True)
    sub.add_parser("list-saves")
    c=sub.add_parser("catalog"); c.add_argument("kind"); c.add_argument("--query"); c.add_argument("--vehicle"); c.add_argument("--slot")
    p=sub.add_parser("propose"); p.add_argument("--slot",required=True); p.add_argument("--file",required=True)
    p.add_argument("--allow-experimental",action="store_true")
    sub.add_parser("audit")
    a=ap.parse_args(argv)
    svc=WrapperService(SaveGarageClient(a.base_url, token=os.environ.get(a.token_env)))
    if a.cmd=="list-saves": out=svc.list_saves()
    elif a.cmd=="catalog": out=svc.list_catalog(a.kind,a.query,a.vehicle,a.slot)
    elif a.cmd=="propose":
        edits=json.load(open(a.file,encoding="utf-8"))
        out=svc.propose_edit(a.slot,edits,allow_experimental=a.allow_experimental)
    else: out=svc.audit_log()
    print(json.dumps(out,indent=2)); return 0
if __name__=="__main__": sys.exit(main())
