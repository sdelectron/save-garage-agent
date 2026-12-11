
import re
from .errors import WrapperError
RAW_ID=re.compile(r"^(0x)?[0-9a-fA-F]{8}$")
GUID=re.compile(r"^[0-9a-fA-F]{16}$")
def reject_raw_id(value, field="name"):
    if not isinstance(value,str) or not value.strip():
        raise WrapperError("bad_request", f"{field} must be a non-empty name")
    v=value.strip()
    if RAW_ID.match(v) or GUID.match(v) or ":" in v:
        raise WrapperError("raw_id_rejected", f"{field} must be a human name, not a raw id: {value!r}")
    return v
def resolve_by_name(items, query, field="name", label_keys=("label","name")):
    q=reject_raw_id(query,field).casefold()
    exact=[i for i in items if any(str(i.get(k,"")).casefold()==q for k in label_keys)]
    if len(exact)==1: return exact[0]
    if len(exact)>1:
        raise WrapperError("ambiguous_name", f"{field} {query!r} matches multiple entries",
            [i.get("label") or i.get("name") for i in exact])
    partial=[i for i in items if any(q in str(i.get(k,"")).casefold() for k in label_keys)]
    raise WrapperError("unknown_name", f"no {field} named {query!r}",
        [i.get("label") or i.get("name") for i in partial[:10]])
def check_amount(amount, maximum, field="amount"):
    if isinstance(amount,bool) or not isinstance(amount,int):
        raise WrapperError("bad_request", f"{field} must be an integer")
    if amount<0 or (maximum is not None and amount>maximum):
        raise WrapperError("out_of_range", f"{field} {amount} outside 0..{maximum}")
    return amount
def check_plate(plate):
    if not isinstance(plate,str): raise WrapperError("bad_request","plate must be text")
    p=plate.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{1,3}( {1,2}[A-Z0-9]{1,3})?|[A-Z0-9]{7,8}", p):
        raise WrapperError("bad_plate", f"plate {plate!r} does not match game plate layout")
    if p.replace(" ","") in ("BOB","RU","BOBRU"):
        raise WrapperError("bad_plate","placeholder plate refused")
    return p
