# Cino Lai: SDF parts scattered into materials

Notes in my own words from the artist's public ArtStation portfolio
(`artstation.com/cinolai`, 161 artworks). I read the post descriptions and
looked at the images. I did not download any files, and no graphs or
`.sbsar` files were copied. Where the posts show a graph only as a diagram, I
say so.

## What the portfolio is about

Two threads run through it:

1. **Materials built from small 3D parts.** Sequin fabric, rhinestone
   patterns, chains, bead embroidery, beaded and embroidered cloth, laser
   stickers, canned goods, a strawberry. Each starts as a small object made
   inside Designer, which is then repeated over a tile.
2. **Automation around Designer.** Style generators, batch-made variations,
   parametric materials, export to Unreal with displacement, batch USD
   components, a library generated from project parameters. The author calls
   these explorations, not finished products.

## The recurring recipe (the soda can piles and the chains)

The soda can post and the chain post show the same steps:

1. **Model the part as an SDF.** A can is a body, a rim, a neck, a pull tab
   and a recessed top, all from SDF primitives. A chain link is a torus. A
   crushed can is the same model with a deformation applied (twist and fold
   style bends).
2. **Render the part to textures.** The 3D viewer's outputs (height, normal,
   colour and so on) become ordinary images of the part.
3. **Scatter the images with Shape Splatter (v2).** The chain post shows the
   link image going into two splatter nodes, one per layer of links, so
   neighbouring rings interlock. A pile of cans uses the same node with a
   random rotation over 360 degrees.
4. **Combine layers with Height Blend.** Links on one layer pass in front of
   the other.
5. **Finish like any material.** Logo text on the cans (white, worn off at
   the edges), scratches, dirt between the parts, two colour variants (red
   and blue) picked per instance.

The point the author makes: because the parts are real volumes, the pile has
depth and believable overlaps that a flat shape scatter lacks.

## What this means for the MCP

- The `sdf.py` builder from the hard-surface studies already makes the part.
  What is missing is the second half: wiring a viewer's outputs into a Shape
  Splatter v2 node and a Height Blend.
- A recipe for that second half is a good small chunk: **"scatter an SDF
  part into a tile"** (viewer output, splatter, height blend, normal).
- Tiling checks matter here: the cans and links must not be cut at the tile
  edge.

## Built here: `examples/sdf_chain_tile.sbs`

A first working version of the recipe, checked live in Designer 16.1.1
(picture: `docs/images/sdf_chain_tile.png`):

1. A 3D viewer with one `3d_sdf_torus` (major radius 0.5, minor 0.12).
2. Camera: perspective, `camera_uv_pos` [0.5, 0.999] gives a clean top-down
   view (0.9 is tilted; 1.0 renders only background). Helpers off.
3. Viewer `output` = Depth (enum 5). A Levels node maps depth 0..0.15 to 1..0,
   which turns the dark-near depth into a height with a black background.
4. Two `shape_splatter` nodes, 5x5 cells, shape scale 1.7, `shape_size`
   [1, 0.65] to stretch the ring into a link, full random rotation. The second
   takes the first as `background_height`, with another random seed and a
   half-cell offset, so the links overlap and interlock.

The result tiles, because the splatter does. It is a height map only.

Findings:
- Orthographic camera mode rendered only background for a scene; use
  perspective.
- Viewer `output` = Material ID (enum 7) hung Designer for minutes. Avoid it.
- A `height_to_normal_world_units_2` node on the splatter result stalled the
  bridge for over two minutes at 512 px; I left the normal out.
- Light-and-dark layer separation needs per-layer height scale (0.5 and 0.8
  here); equal scales saturate to white where links overlap.

## Soda can attempt (not finished)

Started a can from a cylinder body, a recessed lid (cylinder subtraction)
and a torus rim. Things learned:

- `3d_sdf_transform_rotate` `angle` is in **turns**, not degrees or radians:
  0.25 is a quarter turn. 90 does nothing (a whole number of turns).
- A can rotated to lie down rendered only half of itself from the straight
  top-down camera (0.999) but whole from 0.9. I did not find out why, so the
  can pile is not built yet. Suspect: depth output or camera degeneracy at the
  pole. Next step: try a small tilt such as [0.5, 0.97] and correct for it.

## Not yet confirmed

- How the author bakes the viewer output into the splatter input (capture
  size, bounding frame, orthographic or perspective). The posts show the
  result, not the settings.
- The crushed-can deformation nodes. I can guess `twist` and `rotate` on
  slices, but I have not tested it.
- The rhinestone generator and the Painter-side tools (Ribbon, Path, Warp
  Projection) are outside what I can test.
- The "Meet Mat 5" breakdown and the embroidery workflow need images read
  one by one; I read only their descriptions.

## Source posts (public)

SDF Sequin fabric; SDF Rhinestone Pattern Generator; Chains; Soda can
(100% by Ds SDF); Canned goods; Ds_SDF_Strawberry; Ds SDF Exercise;
Substance Automation Pipeline; Texture design pipeline in the Substance 3D
ecosystem.
