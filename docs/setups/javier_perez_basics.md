# Substance Designer Basics lessons (Javier Perez)

Four lesson archives were studied. Only the three `.sbs` files were read, with
`scripts/sbs_summary.py` (text parsing, never opened in Designer). The rest of
the archives (cobblestone, sidewalk and street TGA outputs, a 115 MB
`Reference.pur`, Marmoset scenes, FBX planes, an Unreal project) are renders and
engine assets, not setups, so they were listed and left alone. Descriptions
below are mine, from the graph structure only; there is no lesson text or video.

## Lesson 1: nodes and patterns

Graphs: Unique_Bricks (70 nodes), Tile_Sampler (88), Types_Of_Nodes (34, 8
connections) and Types_Of_Nodes_Demo (56).

- Types_Of_Nodes is a catalogue graph: nodes laid out almost unconnected, with 9
  comments and 9 pins explaining node families (atomic vs library, tile
  sampler vs tile generator, shape, polygon, height blend, HBAO).
- Unique_Bricks and Tile_Sampler show two ways to make a brick wall: cube 3D
  patterns with multi-directional warp, versus the tile sampler with flood fill
  to gradient for per-brick variation. Both finish with Perlin noise, slope
  blur and levels.
- Every graph has the same six outputs: basecolor, normal, roughness, metallic,
  height, ambient occlusion.

## Lesson 2: hard-surface metal panels

Graphs: Metal_Panel, Vent_01, Inset_01 (height only), Metal_Panel_02 and
Metal_Panel_03 (177 nodes, longest chain 49).

- The height is built from many `shape` patterns, each transformed and mirrored
  (`mirror_grayscale`), then combined mostly with **subtract** blends (12 of 22
  in the first panel, 19 of 49 in the third) to cut grooves and insets.
- Bevel and edge detect give the raised edges; the third panel adds histogram
  scans for masks, HBAO and invert nodes.
- Vent and Inset are small sub-graphs (15 and 29 nodes) used as parts. Panel 3
  exposes two parameters, Cable_Switch and Panel_Chipping.
- Progression: 97, 74, 177 nodes. The same recipe grows by adding detail passes.

## Lesson 3: a street scene (cobblestone, sidewalk, street)

Seven graphs: Street (72 nodes), Cobblestone (268), Sidewalk (286), Cracks (35),
Metal_Grating (141), rock_a (21), grass_a (43).

- **Compose small graphs into a big one.** Street instances Sidewalk and
  Cobblestone, and Cobblestone instances rock_a, so one scene is assembled from
  materials built separately, joined with `height_blend` and `material_transform`.
- **Rock as a reusable part.** rock_a (cube 3D, polygon, clouds, auto levels,
  warp) exposes Sides, Scale, intensity and orientation, and outputs normal,
  height and a mask, which is what lets the cobblestone repeat it.
- **Cracks as a part.** Cracks exposes x_amount, y_amount and edge_width and is
  built from tile generator, flood fills, distance and a directional warp.
- **Extra outputs.** Materials carry a `fuzz` output (tagged metallic or mask)
  and a mask output, so a game material can blend moss or grass on top. Grass
  patches come from splatter circular and gradients.
- **Heavy use of passthrough (dot) nodes:** 94 in Cobblestone and 60 in
  Sidewalk. They are routing points that keep long wires readable.
- **Annotated:** 30 comments in Cobblestone, 21 in Sidewalk, 13 in Metal_Grating.
  In the file format frames and comments are the same GUI object type
  (`COMMENT`), alongside `PIN`s.
- Blend usage is the usual mix: many `copy`, then subtract, multiply, add.
  Sidewalk uses `hsl` nodes seven times for colour variation.

## Takeaways for the MCP

- Passthrough nodes, comments and pins are everywhere in real teaching graphs.
  An agent that builds graphs through `sd_connect` alone produces wiring that is
  hard to read. This supports the frames, comments and pins tools already noted
  in the roadmap (on hold; ask before building).
- A "catalogue" graph with pins is a good pattern for documenting a node set.
- Instancing one graph inside another is central to the street scene. The
  bridge creates nodes from library ids (`lib::...`) but has no test of
  instancing a graph from the same package; worth an acceptance check.
