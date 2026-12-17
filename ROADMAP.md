# Roadmap

What exists, and what is still missing for a mature, robust bridge.
Ordered roughly by value.

## Exists (v0.1)

- stdio MCP server with 19 tools: ping, inspect, python, new_package,
  new_graph, new_node, move_node, delete_node, connect, set_param,
  save_package, capture, export_textures, export_sbsar, compare, sessions,
  jobs, node_types, node_type.
- Bridge plugin inside Designer: localhost-only, per-session token, requests
  run on the main thread.
- `sd-mcp bridge install` and `bridge status`.
- Two draft skills and Claude Code plugin manifests.

## Robustness (next)

- **Tests.** Done: 152 tests for the MCP protocol, tool schemas (every tool
  matches a bridge op and its signature), the bridge's token and error
  handling, and the installer. They need no Designer. Still to do: an
  acceptance script that drives a live Designer, and tests for the capture
  and export maths. The compare maths is now a pure function
  (`_analyze_rgba`) with its own tests.
- **CI.** Done: GitHub Actions runs the tests on Linux, Windows and macOS with
  Python 3.9 and 3.13. Still to do: lint.
- **Several Designers.** Done: each bridge picks a free port and registers a
  file in `sessions/`; `sd_sessions` lists them and every tool takes `session`.
  With one Designer running nothing needs choosing.
- **Jobs.** Done: `sd_jobs` starts any op in the background and returns a job
  id; `status`, `wait`, `cancel` and `list` follow it. `export_textures` and
  `export_sbsar` run in steps with progress, and a cancel runs their cleanup
  (the graph's size and format are put back). While a job runs, other tools get
  `BUSY` except `sd_ping` and `sd_jobs`. Still to do: step `capture` and
  `compare` too, and cancel inside one long step (a single huge compute cannot
  be interrupted).
- **Busy and errors.** Done: one request runs at a time; a request that
  arrives meanwhile queues for `wait_s` (default 10), then fails with `BUSY`
  and `retry_after_s` without having run. Errors carry a code: `BAD_TOKEN`,
  `BAD_JSON`, `UNKNOWN_OP`, `BAD_ARGS`, `INVALID`, `EXISTS`, `NOT_FOUND`,
  `TIMEOUT`, `TOO_LARGE`, `INTERNAL`. Still to do: per-op time limits.
- **Security.** Done: `policy` decides what may run, on every request, inside
  Designer. `allow_python` turns `sd_python` off, `read_only` allows only ops
  that read, `allowed_ops` is an allow list, and a job is checked against the op
  it would start. Settings come from `config.json` or `SD_MCP_*` variables and
  apply without a restart; a broken config fails closed. Tools the policy would
  refuse are hidden from the tool list. Token rotation (`sd-mcp bridge
  rotate-token`), private session files on POSIX, and an audit log of writes,
  code and denials. Still to do: a per-op approval prompt in Designer, limits
  on where exports may write, and an owner-only ACL for the session files on
  Windows.
- **Liveness.** Partly done: a crashed Designer's session file is detected
  (its port is closed) and removed, and the client says no Designer is
  running. Still to do: tell the agent mid-call when Designer closes.
- **Managed output paths.** One output table, lint for writes outside it, and
  capture cleanup.
- **Graph tidiness.** Frames, comments and pins are how every artist studied in `docs/setups/community_workflows.md` organises a graph; the Designer API supports them (`SDGraphObjectFrame`). On hold until the owner asks for them.
- **Receipts.** A log of what the agent changed, to review or undo.
- **Undo.** Done: each edit tool call (new package, graph or node, move,
  delete, connect, set parameter) is one named undo step, "MCP: <op>", through
  Designer's `SDHistoryUtils.UndoGroup`. `sd_python` runs and `export_textures` are grouped too. Still to do:
  confirm the labels in Edit > Undo by eye.

## Tool coverage

- Node types: done for search and parameters. `sd_node_types` searches the 29
  built-in nodes and about 800 library graphs by label, tags, category and
  description; `sd_node_type` gives inputs, outputs, parameter types, defaults,
  ranges and enum options; `sd_new_node` accepts library ids and `graph::<id>` for instancing a graph of the same package. Still to do:
  function-graph nodes, MDL nodes, and Designer's built-in help text, which the
  API does not expose.
- Function graphs, graph inputs, exposed parameters, frames, comments and
  node colours, so the skills' layout conventions can be applied by tool.
- Instancing subgraphs, MDL and non-compositing graph types.
- Resource and bitmap import, with colour-space handling.
- 3D preview capture, and renders in Blender, Karma or sbsrender.
- Real normal-convention conversion and height-range reporting in exports.
- `sd_compare` on 16-bit data and a tiling-seam metric.

## Skills

- Move the helper-library idea into code: `sd_lib.py`, a graph layout
  organiser, and `bake`, `render` and `sheet` scripts.
- `references/realism.md` and a worked packaging recipe set (Tyvek, frosted
  heat seal, clear PET film, foil, matte carton).
- Verify every Designer API name used in the skills against the installed
  version.

## Packaging and docs

- LICENSE (not chosen yet), CHANGELOG, install check script, README
  per-tool reference, evaluation notes.
- Fix local install via `uvx`, which serves a cached build while developing.
- Windows, macOS and Linux plugin-folder discovery tested on each.
