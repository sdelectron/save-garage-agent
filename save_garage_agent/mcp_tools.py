
"""MCP tool definitions + dispatch. No external deps; transport wired in Phase 7."""
TOOLS=[
 {"name":"list_saves","description":"List open saves (read-only).","inputSchema":{"type":"object","properties":{}}},
 {"name":"get_save_summary","description":"Money/ammo summary by label (read-only).",
  "inputSchema":{"type":"object","properties":{"slot":{"type":"string"}},"required":["slot"]}},
 {"name":"list_catalog","description":"List vehicles/mods/outfits/garments/properties by name. Mods requires vehicle name + slot.",
  "inputSchema":{"type":"object","properties":{"kind":{"enum":["vehicles","mods","outfits","garments","properties"]},
   "query":{"type":"string"},"vehicle":{"type":"string"},"slot":{"type":"string"}},"required":["kind"]}},
 {"name":"propose_edit","description":"Dry-run edit proposal by NAMES only (raw IDs rejected). Writes nothing. Returns diff + proposal_id.",
  "inputSchema":{"type":"object","properties":{"slot":{"type":"string"},"edits":{"type":"array"},
   "allow_experimental":{"type":"boolean"}},"required":["slot","edits"]}},
 {"name":"apply_edit","description":"Apply an approved proposal. Requires owner approval token bound to proposal hash.",
  "inputSchema":{"type":"object","properties":{"proposal_id":{"type":"string"},"approval_token":{"type":"string"}},
   "required":["proposal_id","approval_token"]}},
 {"name":"xbox_download","description":"Download Xbox cloud saves (owner-present step).","inputSchema":{"type":"object","properties":{}}},
 {"name":"xbox_send","description":"Send edited saves to Xbox. Requires separate owner approval. Success only if verified.",
  "inputSchema":{"type":"object","properties":{"approval_token":{"type":"string"},"change_hash":{"type":"string"}},
   "required":["approval_token","change_hash"]}},
 {"name":"restore_backup","description":"Restore pre-send backup. Requires owner approval.",
  "inputSchema":{"type":"object","properties":{"backup_id":{"type":"string"},"approval_token":{"type":"string"}},
   "required":["backup_id","approval_token"]}},
 {"name":"audit_log","description":"Recent wrapper audit entries (redacted).",
  "inputSchema":{"type":"object","properties":{"limit":{"type":"integer"}}}},
]
def dispatch(service, name, args):
    args=args or {}
    fn=getattr(service,name,None)
    if fn is None or name not in {t["name"] for t in TOOLS}:
        return {"ok":False,"code":"unknown_tool","message":name}
    try: return fn(**args)
    except Exception as e:
        return e.as_dict() if hasattr(e,"as_dict") else {"ok":False,"code":"error","message":str(e)}
