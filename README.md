# save-garage-agent

An unofficial agent layer on top of [Save Garage](https://github.com/NotHGM/save-garage) that lets AI agents (via MCP tool definitions or a CLI) inspect and edit GTA VI story-mode saves through Save Garage's documented local JSON API — with a safety layer designed so an agent **cannot** make a raw, unvalidated change.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

Support the original: https://savegarage.dev/support

> **Unofficial.** This is not Save Garage, not a modified build of it, and not made, checked, or supported by NotHGM. It contains no Save Garage code, no game files, and no keys. You need your own installed copy of Save Garage; this wrapper only talks to its local API on `127.0.0.1`.

## Status

Proven end to end on Windows with Save Garage 1.57.0 (2026-12-11): read-only save/catalog listing, catalog-validated outfit edits on an Xbox cloud download, post-edit verification, and send back to Xbox cloud with the app's read-back verification passing (`transfer.status == "verified"`). Two outfit batches were edited, sent, verified, and confirmed in game on a real Xbox console the same day.

## Why a safety layer?

Upstream edits are hash/row-ID based internally. One wrong number from an agent could put the wrong car in a garage, the wrong mod on a car, or corrupt a save. This wrapper sits in front of the API and enforces:

- **Names in, hashes never.** Agents pick vehicles, mods, outfits, and garments by human name from Save Garage's own catalogues. Raw numeric/hex IDs from agents are rejected at the wrapper API.
- **Exact catalog resolution.** Ambiguous names (duplicate labels exist) are refused, not guessed; targeting needs qualifiers such as spot/plate where relevant.
- **Per-vehicle mod validation** against that model's valid mod slot/part list.
- **State preconditions re-checked at apply time**: free spot, property ownership, inventory/vehicle limits, character eligibility, expected current values, selection identity.
- **Dry-run diff + approval gates.** Every edit first produces a plain-English, content-hashed, expiring proposal. Applying needs a single-use owner approval token bound to that exact proposal; sending to Xbox needs a *separate* approval.
- **Backup before edit, verify after, restore on failure.** Writes are refused if no backup can be taken. Post-edit state is re-read and checked; failure triggers the restore path.
- **Experimental labels surfaced.** Edits Save Garage marks experimental (garage, mods, bundled outfits, Xbox cloud) require extra confirmation.
- **Audit log** of every agent action, with secret redaction.
- **Blast-radius limits:** one save per proposal; no raw-patch, delete, key, sign-in, or share-import tools exposed to agents.

## Architecture

- The desktop Save Garage app runs its engine on a random loopback port with a per-launch token that is not stored in a discovery file, so the wrapper **launches its own engine instance** from the installed build: bundled Python + `engine/main.py --no-browser`, fixed loopback port (default 7283), its own token generated locally and never printed, sharing the real Save Garage data folder. Run it only while the desktop GUI is closed so the two never fight over saves.
- Editing and verification work headless from a background session.
- **Xbox cloud sign-in/send needs the engine in the owner's interactive desktop session** — the sign-in broker borrows the Xbox app sign-in and fails with no logon session otherwise. On Windows, launch the engine via a scheduled task with `/it` for the send step.
- Xbox-editor verification signals differ from PS5: `readyToUpload` is PS5-only. For Xbox, the ready signal is `state.xboxCloud.pending > 0`; the edited container is re-encoded into the download's editable tree immediately and validated by decode; same-session `/api/items` reads the original copy, so edited-state proof needs a fresh engine read. See [DESIGN.md](DESIGN.md).

## Usage

Requirements: Python 3.10+, an installed copy of Save Garage, and (for Xbox) Windows with the Xbox app signed in.

Run the tests (mocked API, no Save Garage needed):

```text
python3 -m unittest discover -s tests -v
```

CLI (needs a wrapper-launched engine running; token via environment):

```text
SAVEGARAGE_TOKEN=<token> python3 -m save_garage_agent.cli list-saves
```

MCP: `save_garage_agent/mcp_tools.py` defines the tool surface (`list_saves`, `get_save_summary`, `list_catalog`, `propose_edit`, `apply_edit`, `xbox_download`, `xbox_send`, `restore_backup`, `audit_log`) and a dispatch function to wire into your MCP server of choice. Approval tokens are minted out-of-band by the owner; agents cannot approve their own proposals.

`examples/launch_engine_example.py` shows launching a headless engine instance with a locally generated token and probing `/api/state` read-only. Adapt paths via environment variables for your install.

## Limitations

- Xbox cloud support in Save Garage is experimental and unsupported by Microsoft; replacing cloud saves may stop working and carries account risk. Use at your own risk, on your own account, with backups.
- Bundled outfits only go into empty saved-outfit slots; slot counts and inventory limits apply.
- No dedicated trophies endpoint exists in the local API; trophy progress rides through completion/stats.
- Some catalogue entries have only internal names, duplicate labels, or no human label; the wrapper refuses ambiguous resolution rather than guessing.
- This wrapper does not download game files, extract keys, or bypass any platform protection. It drives the same local API the Save Garage UI uses.

## License and credits

GPL-3.0 (see [LICENSE](LICENSE)), with the additional terms in [NOTICE.md](NOTICE.md).

Save Garage is by NotHGM, building on gta6-save-editor by CoreyLyu76 and other credited work; see the upstream repository for full credits. GTA VI is a trademark of Rockstar Games / Take-Two Interactive; this fan-made tool is not made, approved, or endorsed by them.
