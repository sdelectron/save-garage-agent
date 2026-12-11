# Design (sanitized summary)

This is a cleaned-up summary of the design and the live findings from building
and proving the wrapper. Personal save data, paths, and session details are
omitted.

## Integration point

Save Garage serves a documented local JSON API (`docs/API.md` upstream) from
the same loopback address as its web UI. The wrapper talks HTTP to that API
only; it never imports upstream engine code.

Key API facts the design relies on:

- Engine binds `127.0.0.1` by default with a Host check. The desktop app uses
  a random port plus a per-launch token (`X-SaveGarage-Token` header);
  unauthenticated requests get `403 {"error": "forbidden"}`. The desktop
  discovery file contains only the port, not the token, so attaching to the
  GUI instance is not possible (and extracting the token from the process is
  out of bounds).
- Therefore the wrapper launches its own engine instance from the installed
  build (bundled Python, `engine/main.py --no-browser`, chosen loopback port,
  own locally generated token, shared data folder), only while the GUI is
  closed.
- Long tasks are async jobs; progress and errors surface in `state.job`.
  Refusals write nothing and carry specific error codes.
- One patch endpoint handles edits (`money`, `ammo`, `stats`, `guns`,
  `items`, `outfits`, `garage`, `completion`, `world`). Upstream payloads are
  hash/row-ID based; the wrapper translates names to IDs itself and bans the
  `raw` field entirely.
- Catalogue endpoints expose vehicles (with tags), properties/spots,
  per-model mod lists, items, and garments with character eligibility.

## Safety layer

Names-in/hashes-never; exact catalog resolution with ambiguity refusal;
per-vehicle mod validation; state preconditions re-checked at apply;
schema/range validation; dry-run human diff as a content-hashed expiring
proposal; two single-use approval gates (write, then separate send);
backup-before-edit (refuse if unavailable); post-edit re-read verification
with restore path; experimental labels surfaced with extra confirmation;
cloud-changed check before send and verified read-back after; redacted
append-only audit log; blast-radius limits (one save per proposal, no
delete/key/sign-in/raw/share-import tools).

## Xbox-editor semantics (learned live)

- The Xbox editor session is `localEdit` + multi-slot. Patch stage is
  `local_saved`; the edited save is immediately re-encoded into the
  download's editable tree and validated by decode, so an encrypted edited
  container exists on disk before any send.
- `readyToUpload` is a PS5 send-back flag and is never set for Xbox. The
  Xbox ready signal is `state.xboxCloud.pending > 0` (containers Send to
  Xbox would write).
- Same-session catalogue/item reads reflect the original decrypted copy, not
  the edited one. Edited-state proof requires a fresh engine instance
  reopening the download (which decodes the editable tree).
- Outfit change entries summarize as counts per character, not names.
- Upload performs its own backup, account/game/cloud-revision matching, and
  read-back verification; only `transfer.status == "verified"` is success.
  Never blind-retry an upload whose outcome is unknown.
- The Xbox sign-in broker requires an interactive desktop session; from a
  background session it fails cleanly before any upload. Launch the engine
  in the owner's session (e.g. scheduled task `/it` on Windows) for
  sign-in/confirm/upload. Editing and verification work headless.

## Catalogue quirks

- Duplicate vehicle labels exist; garage targeting needs spot/plate
  qualifiers, never name alone.
- Some owned properties have no human label; some clothing entries have only
  internal names. Garment resolution should use the garments endpoint, not
  the item catalogue alone.
- Bundled outfits go only into empty saved-outfit slots and may add a
  missing garment piece, changing item counts by design; verification must
  track items-added rather than assume counts are unchanged.
- Outfit availability is character-specific; equivalents under the same
  name may not exist for the other character. Resolve per character and
  refuse substitution without owner approval.

## Proven flow

Read-only listing by name → approved catalog-validated edit → backup →
atomic patch → fresh-engine verification → (separate approval) Xbox send
from desktop-session engine → verified read-back. First proven 2026-12-11
against Save Garage 1.57.0.
