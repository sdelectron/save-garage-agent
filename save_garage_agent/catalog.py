
from .errors import WrapperError
from .validation import resolve_by_name, reject_raw_id
def resolve_vehicle(garage, name):
    v=resolve_by_name(garage.get("catalogue",[]), name, "vehicle")
    if v.get("heldBack") or v.get("tag")=="held_back":
        raise WrapperError("model_held_back", f"{name} is held back upstream and never offered")
    return v
def resolve_property(garage, name):
    return resolve_by_name(garage.get("properties",[]), name, "property")
def resolve_spot(garage, spot_label):
    # spot_label is human label like "Vespucci Garage spot 2" as listed; exact match on label+index forms
    spots=garage.get("spots",[])
    q=reject_raw_id(spot_label,"spot").casefold()
    matches=[]
    for s in spots:
        forms=[str(s.get("label","")), f"{s.get('label','')} spot {s.get('index',0)+1}"]
        if any(f.casefold()==q for f in forms): matches.append(s)
    if len(matches)==1:
        s=matches[0]
        if not s.get("free"): raise WrapperError("precondition_failed", f"spot {spot_label!r} is not free")
        return s
    if len(matches)>1: raise WrapperError("ambiguous_name", f"spot {spot_label!r} is ambiguous")
    raise WrapperError("unknown_name", f"no spot named {spot_label!r}",
        [f"{s.get('label')} spot {s.get('index',0)+1}" for s in spots if s.get("free")][:10])
def validate_mods(mods_data, model_hash, requested):
    """requested: {slot_label: part_name|None}. Returns {slot_suffix: part_hex|None}."""
    models=mods_data.get("models",{}); names=mods_data.get("names",{})
    slots=models.get(model_hash)
    if slots is None: raise WrapperError("precondition_failed","no mod data for this vehicle model")
    out={}
    for slot_label, part_name in (requested or {}).items():
        reject_raw_id(slot_label,"mod slot")
        slot=[s for s in slots if str(s.get("label","")).casefold()==slot_label.casefold()
              or str(s.get("slot","")).casefold()==slot_label.casefold()]
        if len(slot)!=1:
            raise WrapperError("mod_unknown_slot", f"no mod slot {slot_label!r} for this vehicle",
                [s.get("label") for s in slots])
        s=slot[0]
        if part_name is None:
            if not s.get("nullable"): raise WrapperError("mod_no_stock", f"slot {slot_label!r} has no stock option")
            out[s["slot"]]=None; continue
        reject_raw_id(part_name,"mod part")
        options=s.get("options",[])
        matches=[o for o in options if str(names.get(o,"")).casefold()==part_name.casefold()]
        if len(matches)!=1:
            raise WrapperError("mod_unknown_part",
                f"part {part_name!r} is not a valid {slot_label} option for this vehicle",
                [names.get(o,o) for o in options][:20])
        out[s["slot"]]=matches[0]
    return out
def resolve_outfit(garments, character, name):
    if character not in ("lucia","jason"): raise WrapperError("bad_request","character must be lucia or jason")
    pool=[o for o in garments.get("outfits",[]) if o.get("who")==character]
    return resolve_by_name(pool, name, "outfit", label_keys=("name",))
def resolve_garment(items_catalog, character, name):
    if character not in ("lucia","jason"): raise WrapperError("bad_request","character must be lucia or jason")
    want="L" if character=="lucia" else "J"
    pool=[i for i in items_catalog.get("items",[]) if want in str(i.get("c",""))]
    # catalogue items carry name in n and game text in t
    return resolve_by_name(pool, name, "garment", label_keys=("t","n"))
