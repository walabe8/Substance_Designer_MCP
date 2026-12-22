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
