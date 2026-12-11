
import time
from .catalog import resolve_vehicle, resolve_property, resolve_spot, validate_mods, resolve_outfit, resolve_garment
from .errors import WrapperError
from .safety import AuditLog, ApprovalGate, BackupManager, proposal_hash
from .validation import check_amount, check_plate, reject_raw_id
class WrapperService:
    def __init__(self, client, audit=None, approvals=None, backups=None, actor="agent"):
        self.client=client; self.audit=audit or AuditLog(); self.approvals=approvals or ApprovalGate()
        self.backups=backups or BackupManager(); self.actor=actor; self._proposals={}
    # ---- read-only ----
    def list_saves(self):
        st=self.client.get_state()
        return {"ok":True,"selectionId":st.get("selectionId"),"version":st.get("version"),
                "job":(st.get("job") or {}).get("status"),
                "saves":[{"slot":s.get("file"),"title":s.get("subtitle"),"savedAt":s.get("savedAt"),
                          "modified":s.get("modified"),"size":s.get("size")} for s in st.get("slots",[])]}
    def get_save_summary(self, slot):
        st=self.client.get_state(); data=self.client.get_slot(slot)
        return {"ok":True,"slot":slot,"selectionId":st.get("selectionId"),
                "money":[{"label":i.get("kind"),"value":i.get("value"),"max":i.get("max")} for i in data.get("items",[])],
                "ammo":[{"label":a.get("label"),"value":a.get("value"),"full":a.get("full")} for a in data.get("ammo",[])]}
    def list_catalog(self, kind, query=None, vehicle=None, slot=None):
        if kind=="vehicles":
            g=self.client.get_garage(slot)
            items=[{"name":v.get("label"),"class":v.get("class"),"tag":v.get("tag"),
                    "experimental":v.get("tag")!="garage_seen"} for v in g.get("catalogue",[])]
        elif kind=="mods":
            if not vehicle or not slot: raise WrapperError("bad_request","mods catalog needs vehicle name and slot")
            g=self.client.get_garage(slot); v=resolve_vehicle(g,vehicle)
            md=self.client.get_garage_mods(v["model"]); names=md.get("names",{})
            items=[{"slot":s.get("label"),"options":[names.get(o,o) for o in s.get("options",[])],
                    "nullable":s.get("nullable")} for s in md.get("models",{}).get(v["model"],[])]
            return {"ok":True,"kind":kind,"vehicle":v.get("label"),"experimental":True,"items":items}
        elif kind=="outfits":
            gm=self.client.get_garments()
            items=[{"name":o.get("name"),"character":o.get("who"),"experimental":True} for o in gm.get("outfits",[])]
        elif kind=="garments":
            cat=self.client.get_items_catalog()
            items=[{"name":i.get("t") or i.get("n"),"kind":i.get("k"),"category":i.get("cat"),
                    "tags":i.get("tg",[])} for i in cat.get("items",[])]
        elif kind=="properties":
            g=self.client.get_garage(slot)
            items=[{"name":p.get("label"),"kind":p.get("kind"),"owned":p.get("owned"),
                    "experimental":p.get("experimental")} for p in g.get("properties",[])]
        else: raise WrapperError("bad_request",f"unknown catalog kind {kind!r}")
        if query: items=[i for i in items if query.casefold() in str(i.get("name","")).casefold()]
        return {"ok":True,"kind":kind,"items":items}
    # ---- propose (dry-run, writes nothing) ----
    def propose_edit(self, slot, edits, allow_experimental=False):
        if not isinstance(edits,list) or not edits or len(edits)>20:
            raise WrapperError("bad_request","edits must be a list of 1..20 edits")
        st=self.client.get_state()
        if (st.get("job") or {}).get("status")=="running":
            raise WrapperError("precondition_failed","a Save Garage job is running")
        slots={s.get("file"):s for s in st.get("slots",[])}
        if slot not in slots: raise WrapperError("precondition_failed",f"slot {slot!r} is not open")
        patch={"slot":slot}; diff=[]; experimental=[]
        garage_cache={}
        def garage():
            if "g" not in garage_cache: garage_cache["g"]=self.client.get_garage(slot)
            return garage_cache["g"]
        for e in edits:
            kind=e.get("kind")
            if kind=="set_money":
                label=reject_raw_id(e.get("account",""),"account")
                rows=[i for i in slots[slot].get("items",[]) if str(i.get("kind","")).casefold()==label.casefold()]
                if len(rows)!=1: raise WrapperError("unknown_name",f"no money account {label!r}",
                    [i.get("kind") for i in slots[slot].get("items",[])])
                row=rows[0]
                if e.get("stacks"): experimental.append("money stacks")
                maximum=row.get("maxStacks") if e.get("stacks") else row.get("max")
                amount=check_amount(e.get("amount"),maximum,"amount")
                patch.setdefault("money",[]).append({"inv":row["inv"],"idx":row["idx"],
                    "value":row["value"],"newValue":amount,**({"stacks":True} if e.get("stacks") else {})})
                diff.append(f"Money {label}: {row['value']} -> {amount}")
            elif kind=="garage_add":
                g=garage(); v=resolve_vehicle(g,e.get("vehicle",""))
                if v.get("tag")!="garage_seen": experimental.append(f"vehicle {v.get('label')} ({v.get('tag')})")
                add={"model":v["model"]}
                if e.get("spot"): add["spot"]=resolve_spot(g,e["spot"])["id"]
                if e.get("plate"): add["plate"]=check_plate(e["plate"])
                if e.get("mods"):
                    experimental.append("garage mods")
                    add["mods"]=validate_mods(self.client.get_garage_mods(v["model"]),v["model"],e["mods"])
                if g.get("freeSpots",0)<=0 and not e.get("spot"):
                    raise WrapperError("precondition_failed","no free garage spot")
                patch.setdefault("garage",{}).setdefault("add",[]).append(add)
                diff.append(f"Garage: add {v.get('label')}" + (f" at {e['spot']}" if e.get("spot") else " at first free spot")
                            + (f", plate {add['plate']}" if "plate" in add else "")
                            + (f", mods {e['mods']}" if e.get("mods") else ""))
            elif kind=="give_property":
                g=garage(); p=resolve_property(g,e.get("property",""))
                if p.get("owned"): raise WrapperError("precondition_failed",f"{p.get('label')} already owned")
                if p.get("experimental"): experimental.append(f"property {p.get('label')}")
                patch.setdefault("garage",{}).setdefault("properties",{"give":[],"ledger":True})["give"].append(p["id"])
                diff.append(f"Property: give {p.get('label')}")
            elif kind=="add_outfit":
                experimental.append("saved outfits")
                o=resolve_outfit(self.client.get_garments(),e.get("character",""),e.get("outfit",""))
                patch.setdefault("outfits",{}).setdefault(e["character"],[]).append(o["id"])
                diff.append(f"Outfit: add {o.get('name')} for {e['character']}")
            elif kind=="add_garment":
                item=resolve_garment(self.client.get_items_catalog(),e.get("character",""),e.get("garment",""))
                if "edited" in item.get("tg",[]): experimental.append(f"garment {e.get('garment')} (edited-only tag)")
                if "story" in item.get("tg",[]): experimental.append(f"garment {e.get('garment')} (story tag)")
                patch.setdefault("items",{}).setdefault("add",[]).append({"owner":e["character"],"item":item["id"]})
                diff.append(f"Garment: add {e.get('garment')} for {e['character']}")
            else:
                raise WrapperError("bad_request",f"unsupported edit kind {kind!r} in this phase")
        if experimental and not allow_experimental:
            raise WrapperError("experimental_requires_confirmation",
                "proposal contains experimental changes: "+", ".join(sorted(set(experimental))))
        if experimental: patch.setdefault("garage",{})["experimental"]=True
        payload={"slot":slot,"selectionId":st.get("selectionId"),"patch":patch,"diff":diff,
                 "experimental":sorted(set(experimental))}
        h=proposal_hash(payload); pid=h[:16]
        self._proposals[pid]={**payload,"hash":h,"created":time.time()}
        self.audit.record(self.actor,"propose_edit",{"proposal":pid,"slot":slot,"diff":diff,
                                                     "experimental":payload["experimental"]})
        return {"ok":True,"proposal_id":pid,"proposal_hash":h,"diff":diff,
                "experimental":payload["experimental"],"selectionId":st.get("selectionId")}
    # ---- apply / send (approval-gated) ----
    def apply_edit(self, proposal_id, approval_token):
        p=self._proposals.get(proposal_id)
        if p is None: raise WrapperError("unknown_name","unknown or expired proposal")
        self.approvals.consume(approval_token,p["hash"],"write")
        st=self.client.get_state()
        if st.get("selectionId")!=p["selectionId"]:
            raise WrapperError("precondition_failed","open save changed since proposal; re-propose")
        backup=self.backups.backup(p["slot"],"pre-edit")
        result=self.client.patch(p["patch"])
        # verification: re-read state, slot must still exist; changes checked by caller/upstream job in live phases
        st2=self.client.get_state()
        if p["slot"] not in {s.get("file") for s in st2.get("slots",[])}:
            raise WrapperError("verification_failed","slot missing after patch; restore from backup "+str(backup["id"]))
        self.audit.record(self.actor,"apply_edit",{"proposal":proposal_id,"backup":backup["id"],"diff":p["diff"]})
        return {"ok":True,"proposal_id":proposal_id,"backup_id":backup["id"],"upstream":result}
    def xbox_download(self):
        r=self.client.xbox_cloud("download",{})
        self.audit.record(self.actor,"xbox_download",{})
        return {"ok":True,"upstream":r}
    def xbox_send(self, approval_token, change_hash):
        self.approvals.consume(approval_token,change_hash,"send")
        r=self.client.xbox_cloud("upload",{"confirmed":True})
        self.audit.record(self.actor,"xbox_send",{"change_hash":change_hash})
        return {"ok":True,"upstream":r,"note":"success only when transfer.status == verified"}
    def restore_backup(self, backup_id, approval_token):
        self.approvals.consume(approval_token,backup_id,"restore")
        r=self.client.xbox_cloud("restore",{"confirmed":True})
        self.audit.record(self.actor,"restore_backup",{"backup":backup_id})
        return {"ok":True,"upstream":r}
    def audit_log(self, limit=50):
        return {"ok":True,"entries":self.audit.entries[-limit:]}
