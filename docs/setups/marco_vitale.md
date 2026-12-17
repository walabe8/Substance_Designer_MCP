# Marco Vitale: neural networks and meshes inside Designer

My notes, in my own words, from two public pages by the artist (read
2026-12-17), plus a news summary. I have not downloaded or opened any of his
graphs, tools or `.sbsar` files, so nothing here describes his node setups
beyond what the posts say.

Sources:
- ArtStation blog post, "Convolutional Neural Network in Substance 3D Designer"
  (`artstation.com/blogs/marcovitale/Xnn00/...`).
- Blog post "Procedural 3D Meshes in Substance3D Designer", 22 July 2024
  (`marcovitale.artstation.com/blog/YQNBR/...`).
- 80 Level, "Substance 3D Designer Insanity Awards 2023 winners announced"
  (2 Feb 2024): first place for the neural network, shown during Nodevember.
- Not read: his 80 Level breakdown on L-system style organic shapes (the site
  returned an error), the Insanity Awards winners list, and his store pages.

## Who

He describes himself as a lighting designer and Substance 3D Designer
enthusiast. By the 80 Level reference he won first place in the 2023 Insanity
Awards.

## Project 1: VGG16 image recogniser built from Pixel processors

What the post says he did:

- Rebuilt the VGG16 image-classification network layer by layer in a Designer
  graph, with the published pretrained weights, predicting 1000 ImageNet
  classes. He first learned the subject with PyTorch, then challenged himself
  to do it in Designer for Nodevember.
- The graph is about 86,851 x 2,148 px on the canvas; Designer would not draw
  all of it, so he needed a workaround to show it.
- Figures he gives: about 8,500 Pixel processors, about 4,200 Value
  processors, about 138 million weights (about 528 MB), a roughly 595 MB
  `.sbsar`, and about 3.5 seconds to compute.
- A Pixel processor does one convolution: it reads a stack of input feature
  maps and one set of kernel weights and writes one output channel. Repeat per
  output channel.
- **The storage trick:** an image has at most 4 channels, but layers need up to
  512. So the channels are laid out side by side in one texture, and the
  weights are stored in the same kind of layout. Pooling and flattening are
  also Pixel processors. The fully connected layers are vector-times-matrix
  products done by two Pixel processors.
- He planned to publish a set of nodes for building networks and shared the
  `.sbsar` and a class list on a file-sharing link.

## Project 2: MV Mesh Tools (a plugin, July 2024)

- A set of nodes to import, edit and render 3D meshes inside Designer while
  staying procedural, with no baking.
- A mesh is stored as an image: importing an `.obj` makes a bitmap node holding
  the vertex data.
- Nodes named in the post: Input (type vertex, UV, normal and face data),
  Render (turn a scene into a 2D picture), Add (combine scenes), Array (copy
  along x, y, z), Transform (move, rotate, scale), Displace (move vertices by a
  map), Morph (blend two meshes with the same vertex count), Sampler (drive
  position, scale and rotation from textures), UV grid, UV transform, Texture
  mapping and Material mapping.
- Sold through ArtStation and Gumroad.

## What I take from it for this project

- **Images as data.** Both projects treat an image as an array that carries
  numbers: weights in one, vertices in the other. A Pixel processor is the
  general compute step. That matches `src/sd_mcp/fgraph.py`, which already
  builds Pixel processor expressions from the bridge.
- **Scale is possible but needs care.** Thousands of Pixel processors worked
  for him, with trouble showing the whole canvas. For this bridge that means
  paging (`sd_inspect` node paging) matters, and generated graphs should be
  built in code, not by hand.
- **Two routes to a 3D model in Designer**: his image-as-mesh plugin
  (rasterised, third-party) and Designer's own SDF function nodes with the 3D
  viewer (see `sdf_graphs.md`). I have only used the second.
- Not verified: how his nodes are made (the post does not say), and whether
  his plugin works with the bridge. I have not tried it.
