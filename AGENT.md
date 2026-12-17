# Working agent protocol

How an unattended Claude session works on this repository. Read this, then
[docs/AGENT_QUEUE.md](docs/AGENT_QUEUE.md), then do the first open item.

## Each run

1. `git status`; branch must be `more-tests-fixes` or a branch cut from it. Never work on `main`.
2. Check Designer: call `sd_ping` (or the Python client in `src/sd_mcp/client.py`). If it is not running, skip Designer items and do code, tests and docs only. Do not launch or kill Designer.
3. Take the first `open` item in the queue. Do it in small steps. Mark it `done`, `blocked: <why>` or leave it `open` with a note.
4. After each finished item: run `python -m unittest discover -s tests -t .` (all must pass), commit with a message saying what changed and why, push the branch. Add the attribution line the session prompt asks for.
5. Stop when the queue has no open items, a run has lasted about 50 minutes, or tests will not pass.
6. End by editing the queue's "Log" with one line per item touched.

## Designer files

- New material = new scratch package: `sd_new_package`, then `sd_new_graph`. Name graphs after the material.
- Save with `sd_save_package` to `examples/<name>.sbs`. It never overwrites, so save under a new name (`_v2`) for a new version; delete only files this agent made.
- Tag outputs with `sd_set_output`. Check results with `sd_capture` (sheet at size 900, about a minute) before saving.
- The bridge cannot find a node type that does not exist without stalling, so look ids up with `sd_node_types` first.
- Reload changed handler code with `importlib.reload(sd_bridge.handlers)` through `sd_python`; changes to `server.py` need the user to restart Designer, so note them instead.
- `tools/list` must stay under 16000 bytes (a test enforces it); shorten descriptions rather than raising the limit.

## Limits

- Do not merge pull requests, force-push, rewrite history, or touch `main`.
- Do not build frame/comment/pin tools: the owner put them on hold. Ask first.
- Do not copy anyone's published graph or text. Notes are in your own words with sources named.
- Do not enter credentials, download files, or contact anyone. Reading public pages for the queue's research items is fine, in the built-in browser.
- Keep private information (names, emails, paths outside the repo) out of anything published or sent outside.
- `~/.nscr-houdini-mcp` belongs to a different project; leave it alone.

## Known hazard (fixed)

Designer's `SDValueEnum.sFromValue` / `sFromValueId` can block the main thread for minutes. The bridge no longer calls them: enum properties are set with a plain int (`SDValueInt`), which takes about 0.05 s. `set_param` on an enum takes the number; a name is refused with the list of choices. If a new `sFromValue`-style call is ever needed, time it alone first.
