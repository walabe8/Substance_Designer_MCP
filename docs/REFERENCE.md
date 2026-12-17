# Reference

Details that the [README](../README.md) leaves out.

## Developer notes

- Requests run on Designer's main thread. `server.py` changes need a Designer
  restart; `handlers.py` changes can be hot-reloaded with `sd_python`:
  `importlib.reload(sd_bridge.handlers)`.
- `uvx` caches local builds; when editing the source, run
  `PYTHONPATH=src python -m sd_mcp ...` instead.
- `sd_capture` and `sd_export_textures` / `sd_export_sbsar` exist. `sd_compare` does too.
- `sd_inspect` with `params` reads each node's own parameter values back; `sd_set_gradient` sets gradient stops and `sd_set_output` names an output and tags its usage (baseColor, normal, roughness and so on).
- `examples/concrete_slabs_study_v6.sbs` (3x3 slabs and pebbles on tile-generator nodes, HBAO and world-units normal, 62 nodes; earlier versions are kept) is a concrete slab material built entirely through these tools; `examples/stylised_stone_slab_v2.sbs` is a stylised stone slab on a tile-generator base (`_wip` is its first pass); `examples/metal_panel_v2.sbs` is a hard-surface metal panel with five outputs and edge-only wear (`metal_panel.sbs` is the first pass). `scripts/sbs_summary.py` summarises any .sbs, and `docs/setups/` records what the shipped materials and published artist breakdowns do.

## Several Designers, busy and errors

- Each running Designer registers a session in `~/.sd_bridge/sessions/`
  (override the folder with `SD_MCP_STATE_DIR`). `sd_sessions` lists them. With
  one running, tools use it; with several, pass `session`.
- One request runs at a time. Another that arrives waits up to `wait_s`
  seconds (default 10), then fails with `BUSY` and a `retry_after_s` hint. It
  has not run, so retrying is safe.
- Errors have a code (`BAD_ARGS`, `INVALID`, `NOT_FOUND`, `EXISTS`, `BUSY`,
  `TIMEOUT`, `INTERNAL` and others) and a message.
- After upgrading, restart Designer and run `sd-mcp bridge install`. A newer
  `sd-mcp` cannot see an older bridge, which used a different port file.

## Long jobs

Slow work, such as a large export or a cook, can run as a background job with
`sd_jobs`:

- `action: "start"`, `target: "export_textures"`, `args: {...}` returns a job id
  at once.
- `action: "wait"` with `for_s` (up to 120) returns when the job finishes, or
  its progress if it does not. `status` does not wait. `list` shows recent jobs.
- `action: "cancel"` stops it between steps and runs its cleanup, so a
  cancelled export puts the graph's size and format back. One long single step,
  such as a very large compute, cannot be interrupted until it ends.
- A job holds the one-request slot, so other tools fail with `BUSY` until it
  ends. `sd_ping` and `sd_jobs` still work.
- Finished jobs are kept for a while (the last 50).

## Security

The bridge runs inside Designer with your rights, and `sd_python` runs any
Python you send it. Treat a connected assistant like a person with your
keyboard, and narrow what it may do:

```sh
sd-mcp security show
sd-mcp security set --no-python            # turn sd_python off
sd-mcp security set --read-only            # allow only ops that read
sd-mcp security set --allowed-ops inspect,capture,compare
sd-mcp security set --allow-python --writable --allowed-ops all   # back to default
```

- Rules live in `~/.sd_bridge/config.json` and are checked inside Designer
  on every request, so they apply at once and hold whichever client asks. The
  environment variables `SD_MCP_ALLOW_PYTHON`, `SD_MCP_READ_ONLY` and
  `SD_MCP_ALLOWED_OPS` override the file.
- Refused calls fail with `DENIED` and say how to change the rule. Tools that
  would be refused are hidden from the tool list.
- A config file that cannot be read fails closed: python off, read only.
- Writes, code and refused calls are logged to `audit.log` next to the config
  (code is cut to 200 characters). Plain reads are not.
- The bridge listens on 127.0.0.1 only and needs the per-session token in
  `sessions/`. `sd-mcp bridge rotate-token` gives a running bridge a new one.
  Anything running as you can read that file, so this stops other users and
  other machines, not other programs of yours.

## Tests

No Designer needed for the unit tests. From this folder:

```sh
python -m unittest discover -s tests -t .
```

Tests use a throwaway `SD_MCP_STATE_DIR`, so they never touch the token of a
running Designer.

With Designer running and the bridge installed, `python scripts/acceptance.py`
drives a live session (build, capture, export, save, job) and prints one line
per step. It leaves one unsaved scratch package open in Designer.
