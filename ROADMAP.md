# Roadmap

What exists, and what is still missing for a mature, robust bridge.
Ordered roughly by value.

## Exists (v0.1)

- stdio MCP server with 15 tools: ping, inspect, python, new_package,
  new_graph, new_node, move_node, delete_node, connect, set_param,
  save_package, capture, export_textures, export_sbsar, compare.
- Bridge plugin inside Designer: localhost-only, per-session token, requests
  run on the main thread.
- `sd-mcp bridge install` and `bridge status`.
- Two draft skills and Claude Code plugin manifests.

## Robustness (next)

- **Tests.** Done: 33 tests for the MCP protocol, tool schemas (every tool
  matches a bridge op and its signature), the bridge's token and error
  handling, and the installer. They need no Designer. Still to do: an
  acceptance script that drives a live Designer, and tests for the capture,
  export and compare maths.
- **CI.** Done: GitHub Actions runs the tests on Linux, Windows and macOS with
  Python 3.9 and 3.13. Still to do: lint.
- **Several Designers.** A registry of running sessions instead of one fixed
  port file; choose by id.
- **Jobs.** Long exports and cooks as background jobs with progress, cancel and
  result lookup, so a slow call never blocks the main thread.
- **Busy and errors.** Structured error codes, a "session busy" reply with a
  retry hint, and request size and time limits.
- **Security.** Token rotation, a per-op allow list, and a setting to turn off
  `sd_python`. Today `sd_python` runs arbitrary code with the user's rights.
- **Liveness.** Detect a closed or crashed Designer and say so, instead of a
  socket error.
- **Managed output paths.** One output table, lint for writes outside it, and
  capture cleanup.
- **Receipts.** A log of what the agent changed, to review or undo.
- **Undo.** Group each tool call into one Designer undo step.

## Tool coverage

- Node type search and docs lookup (`sd_node_type`, `sd_docs`).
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
