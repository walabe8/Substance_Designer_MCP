# Agent queue

Requests from the owner, in the order given, with what is left. Status: `done`, `open`, `blocked`.
The agent works from the first `open` item. Add new requests at the bottom.

| # | Request | Status |
| --- | --- | --- |
| 1 | Refine the repo, test against a live Designer | done (acceptance script, 178 tests) |
| 2 | Remove every `nscr` copy from repo and history | done |
| 3 | Paging for `sd_inspect` | done |
| 4 | Study the Designer documentation | done (undo, graph objects, main thread) |
| 5 | Frame tools | blocked: owner said stop and "I don't need an API in Designer"; ask before building |
| 6 | Stan Brown-style concrete material | done: `examples/concrete_slabs_study.sbs`; open: sharper gaps and slab edges, small pebbles, tiling check |
| 7 | Study Behance, ArtStation (troglodette, dete), shipped materials, Javier Perez lessons | done: `docs/setups/` |
| 8 | Apply size-inheritance optimisations (16x16 uniforms, 16-pixel gradients) to the concrete study; time before and after | done: the 2 uniforms set to absolute 16x16 gave no gain (52 s before, 54 s after, output identical). The cost is in the noise and slope-blur nodes; a profile of which nodes dominate would be the next step |
| 9 | Acceptance check that instancing one graph inside another works through the bridge | done: `new_node` now takes `graph::<id>` (same package); acceptance script covers it, 30/30 live |
| 10 | Group `sd_jobs` and `sd_python` runs into one undo step; confirm entries in Edit > Undo | done in code, menu text unconfirmed: `python` is now undoable; `export_textures` (the only job that edits the graph) holds one group across its steps. Live acceptance 30/30. Needs the owner to glance at Edit > Undo (no UI access in unattended runs) |
| 11 | Make a second material from the studied methods (stylised stone slab with painterly colour, as in the Lepidora notes) in a new Designer package, save to `examples/` | done: `examples/stylised_stone_slab_v2.sbs` (12 nodes, 4 outputs: tile-generator base, cloud grain, slope blur, quantize, warm 4-stop gradient; sheet checked, tiles). Known: height still reads bright on some slabs; no Kuwahara node in the library; bevel parked |
| 12 | Make a metal panel material following the Lesson 2 recipe (shape patterns, subtract blends, bevel, edge detect) | open: build script at the owner's scratchpad was cut short by a Designer hang (see log 2026-12-16 morning). Plan: plate, inset and three vent slots from `lib::pattern_shape::shape` (Size_xy), subtract blends, bevel, edge detect x grunge for wear, outputs height/normal/baseColor/roughness/metallic |
| 13 | Keep README, ROADMAP and docs/setups in step with what changed | open (every run) |

## Log

- 2026-12-15: queue created. `set_param relative_to` added and verified live (absolute 16x16).
- 2026-12-15 (interactive): item 8 done, no speedup measured. Night agent scheduled (task `designer-mcp-night-agent`, runs at :10 past 22, 23, 0, 1, 2).
- 2026-12-15 (night run 1): item 9 done. Instancing worked through the API (`newInstanceNode`) but `new_node` had no way to ask for it; added `graph::<id>`, self-instance refused, live capture of the instance verified, unit test added (179 tests). Installed plugin copy updated and hot-reloaded. Next: item 10.
- 2026-12-15 (night run 1): item 10 done in code. `python` op wrapped in an undo group; `export_textures` steps run inside one group (closed on cancel). Other jobs wrap already-grouped ops. Edit > Undo labels not seen by eye. Next: item 11.
- 2026-12-15 (night run 1): item 11 started. Cells -> histogram scan (position about 0.2 gives slab-like plateaus; higher goes all white) -> add with cloud grain -> slope blur -> quantize -> normal, gradient colour, levels roughness. Saved as WIP; left open with the to-do list above.
- 2026-12-16 (night run 2): item 11 mostly done live: tile generator base gives real slabs, per-slab luminance, seamless tiling check passed. `save_package` to `_v2.sbs` then hung Designer's main thread (every call times out, likely a modal dialog; file not written). Stopped Designer work. Owner: check Designer for a dialog, then save package 'stylised_stone_slab' as `examples/stylised_stone_slab_v2.sbs`. Not done: Kuwahara (no such node in the library), bevel still parked.
- 2026-12-16 (night run 3): Designer main thread still unresponsive (`ping` timed out), so no Designer items. Item 13 done for this run: ROADMAP undo line updated (jobs/python grouped), README mentions the stylised WIP. 179 tests pass. Next: owner clears the Designer dialog and saves `_v2`; then items 11 and 12.
- 2026-12-16 (night run 4): Designer process is up but its main thread still does not answer (ping timed out after 15 s), so items 11 and 12 were skipped. No code changes needed; docs already in step (item 13). 181 tests pass (1 skipped). Next: owner dismisses the Designer dialog and saves _v2; then items 11 and 12.
- 2026-12-16 (night run 5): Designer main thread still does not answer (ping timed out after 15 s), so items 11 and 12 were skipped. No code changes; docs in step (item 13). Next: owner dismisses the Designer dialog and saves _v2; then items 11 and 12.
- 2026-12-16 (morning, interactive): Designer restarted. Rebuilt the slab v2 from the log recipe and saved `examples/stylised_stone_slab_v2.sbs` (item 11 done). Started the metal panel (item 12) in a new package: `set_param` of the int enum `Pattern` on a `lib::pattern_shape::shape` node in an unsaved graph blocked Designer's main thread for over 6 minutes (UI frozen, near-zero CPU, a double-click on the graph did nothing); `ping` and `jobs` still answer. Same symptom as the night-2 save hang. Cause unknown. Next: restart Designer; set only Size_xy on shapes (leave Pattern at its default, which is the square), and test whether `Pattern` hangs alone. Avoid setting enum ints on shape until understood. Also: Designer's window was on the Home screen after a restart; close it (the bridge toast appears once a graph window is up).
