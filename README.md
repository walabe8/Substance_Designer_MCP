# Substance Designer MCP

![Three spheres shaded with study materials built with this tool: concrete slabs, stylised stone and a metal panel](docs/images/hero.png)

An MCP server that lets an AI assistant (Claude or any MCP client) work inside
Adobe Substance 3D Designer. It is meant as a helper for the tedious or
confusing parts of the job, not as a replacement for the artist: the assistant
can look at your graph, answer "how do I set up X?", build or adjust a small
group of nodes, render the result so you can check it, and save the file.

It does not make finished, art-directed materials on its own. The examples
below are blockouts and study pieces; they show that the tool works, not that
it can match a hand-made material.

> Not affiliated with or endorsed by Adobe. You need your own Substance 3D
> Designer licence.

## What it is good for

- **Unblocking you:** find a node's parameter names, see what a graph does, explain a setup.
- **Tedious steps:** rename or retype many settings, wire repeated chains, set up outputs, export textures (png, tif, exr, `.sbsar`).
- **Small node groups:** a bevel with ambient occlusion, a tile scatter, height quantised to print layers. Short chunks work best.
- **Checking its work:** render any node, a 3x3 tiled view to spot seams, a contact sheet of every output, or a side-by-side with a reference image.
- **Anything else:** run Python inside Designer.

## Install

You need Substance 3D Designer, Python 3.9 or newer, and [`uv`](https://docs.astral.sh/uv/).

1. **Install the Designer side** (once), from this folder, then restart Designer:

   ```sh
   uvx --from . sd-mcp bridge install
   ```

   Designer shows a small message when the bridge is ready and again when an
   assistant first connects.

2. **Add the server to your assistant.** For Claude Code, use the plugin in
   `.claude-plugin/`. For other clients, add this to the MCP settings:

   ```json
   { "mcpServers": { "substance-designer": { "command": "uvx", "args": ["--from", "<path to this folder>", "sd-mcp"] } } }
   ```

3. **Try it.** Open Designer, start your assistant, and ask it to run `sd_ping`.
   Then try: *"List the nodes in my graph and tell me which setting controls the bevel width."*

If something doesn't work, `uvx --from . sd-mcp bridge status` shows whether the
plugin is installed and answering.

## Examples

Study pieces built through this tool, in [`examples/`](examples/). Treat them as blockouts:

| File | What it is |
|---|---|
| `concrete_slabs_study_v6.sbs` | Concrete slabs with pebbles, five outputs |
| `stylised_stone_slab_v2.sbs` | Painterly stone slabs |
| `metal_panel_v2.sbs` | Hard-surface metal panel with edge wear |
| `gear_plate_fdm.sbs` | A gear plate whose height is stepped into print layers |
| `sdf_hex_bolt.sbs`, `sdf_enclosure_tray.sbs`, `sdf_flange_housing.sbs` | Study: hard-surface parts (a flanged housing, an open enclosure with standoffs, a threaded hex bolt) built from Designer's SDF function nodes and shown in the 3D viewer (`src/sd_mcp/sdf.py`) |
| `sdf_shapes.sbs`, `sdf_raymarch_study.sbs`, `iterated_swirl_study.sbs`, `julia_orbit_trap_study.sbs` | Studies: equations in a Pixel processor's function graph (2D distance shapes, a raymarched sphere and box, an iterated-warp swirl, a Julia set; notes on the built-in reaction-diffusion filter); see [`docs/setups/sdf_graphs.md`](docs/setups/sdf_graphs.md) and `src/sd_mcp/fgraph.py` |

Each picture is a contact sheet the tool made of the material's outputs
(height, normal, base colour, roughness and so on):

![Concrete slabs, v6](docs/images/concrete_slabs_v6_sheet.png)

![Stylised stone slab, v2](docs/images/stylised_stone_slab_v2_sheet.png)

![Metal panel, v2](docs/images/metal_panel_v2_sheet.png)

Earlier versions of each are kept next to them. The notes in
[`docs/setups/`](docs/setups/) record what Designer's own sample materials and
published artist breakdowns do, in my own words, including a first look at
math, mechanical, 3D-printing and SDF ideas and one artist's neural-network and mesh tools.

## Good to know

- One request runs at a time, so a long job makes other calls wait or report "busy".
- The bridge only listens on your own computer and needs a private token.
- **An assistant connected here can run Python with your rights.** To limit it:

  ```sh
  sd-mcp security set --read-only     # can look but not change anything
  sd-mcp security set --no-python     # turn Python off
  ```

More detail (security rules, several Designers, background jobs, error codes,
developer notes) is in [`docs/REFERENCE.md`](docs/REFERENCE.md).

## Tests

No Designer needed:

```sh
python -m unittest discover -s tests -t .
```

## Work in progress

[`ROADMAP.md`](ROADMAP.md) lists what is planned. [`AGENT.md`](AGENT.md) and
[`docs/AGENT_QUEUE.md`](docs/AGENT_QUEUE.md) describe the unattended agent that
works through that list.
