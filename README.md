# Substance Designer MCP

![Three spheres shaded with materials built with this tool: concrete slabs, stylised stone and a metal panel](docs/images/hero.png)

Let Claude (or any MCP-compatible AI assistant) build materials in Adobe
Substance 3D Designer. You describe the material you want; the assistant adds
the nodes, connects them, tweaks the settings, looks at the result, and saves
the file.

> Not affiliated with or endorsed by Adobe. You need your own Substance 3D
> Designer licence.

## What it can do

- **Look at your graphs:** list packages, graphs, nodes and their settings.
- **Build:** create graphs and nodes, connect them, set parameters and gradients, save.
- **Check its work:** render a node, a 3x3 tiled view to spot seams, or a contact sheet of every output.
- **Export:** write textures (png, tif, exr and more) or an `.sbsar`.
- **Compare:** put a result next to a reference image and describe the differences.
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
   Then try: *"Make a worn metal panel material and show me a contact sheet."*

If something doesn't work, `uvx --from . sd-mcp bridge status` shows whether the
plugin is installed and answering.

## Examples

Materials built entirely through this tool, in [`examples/`](examples/):

| File | What it is |
|---|---|
| `concrete_slabs_study_v6.sbs` | Concrete slabs with pebbles, five outputs |
| `stylised_stone_slab_v2.sbs` | Painterly stone slabs |
| `metal_panel_v2.sbs` | Hard-surface metal panel with edge wear |
| `gear_plate_fdm.sbs` | A gear plate whose height is stepped into print layers |

Each picture is a contact sheet the tool made of the material's outputs
(height, normal, base colour, roughness and so on):

![Concrete slabs, v6](docs/images/concrete_slabs_v6_sheet.png)

![Stylised stone slab, v2](docs/images/stylised_stone_slab_v2_sheet.png)

![Metal panel, v2](docs/images/metal_panel_v2_sheet.png)

Earlier versions of each are kept next to them. The notes in
[`docs/setups/`](docs/setups/) record what Designer's own sample materials and
published artist breakdowns do, in my own words, including a first look at
math, mechanical and 3D-printing ideas.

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
