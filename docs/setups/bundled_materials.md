# Bundled Designer materials: how they are built

Generated with `python scripts/sbs_summary.py` from the .sbs files in Designer's `resources/packages` and `resources/templates`. Counts are nodes per graph; the blend line lists how many blends use each mode.

## pbr_base_material

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph pbr_base_material (Base material): 46 nodes, 41 connections, longest chain 6
  outputs: diffuse[diffuse], basecolor[baseColor], normal[normal], specular[specular], glossiness[glossiness], roughness[roughness], metallic[metallic], height[height], ambientOcclusion[ambientOcclusion]
  exposed: pbr_workflow, material_preset, diffuse_input, basecolor_input, normal_input, basecolor, metallic, diffuse_color, specular, specular_presets, specular_range, roughness, roughness_grunge_amount, glossiness, glossiness_grunge_amount, grunge_tiling, grunge_custom_input, normal_from_height_intensity, height_position, height_range, user_diffuse, user_basecolor, user_normal, specular_input, glossiness_input, roughness_input, metallic_input, user_specular, user_glossiness, user_roughness
  most used nodes: atomic:blend x13, input:input x10, output:output x9, atomic:uniform x7, library:histogram_range (histogram_range.sbs) x3, library:bnw_spots_2 (bnw_spots_2.sbs) x1, atomic:normal x1, atomic:levels x1, library:safe_transform_grayscale (safe_transform.sbs) x1
  blend modes: switch x12, copy x1
```

## metal_weathering

```
package metal_weathering (format 1.1.0.202601), 1 graph(s)

graph metal_weathering (Metal weathering): 146 nodes, 200 connections, longest chain 31
  outputs: Diffuse[diffuse], Normal[normal], Specular[specular], Ambient_Occlusion[ambientOcclusion]
  exposed: Diffuse, Specular, Height, Normal_High_Poly, Normal_Wold_Space, AO, Curvature, Dust, Dirtiness, Edges_Wearing, Paint_Peeling, Rust, Rust_Peeling, Rust_Verdigris, Paint_Cracks_Scale, Paint_Cracks_Warp_Intensity, Sharp_Edges_Scratches_Scale, Sharp_Edges_Scratches_Warp_Intensity, Edges_Details, Raw_Metal_Desaturation, Raw_Metal_Brightness, Pre_Lighting, Substance_Normal_Intensity, Substance_AO_Intensity
  most used nodes: atomic:blend x49, atomic:levels x21, atomic:gradient x16, atomic:grayscaleconversion x13, input:input x7, atomic:transformation x5, output:output x4, atomic:warp x4, atomic:directionalwarp x4, library:highpass_grayscale (highpass.sbs) x3, library:white_noise (white_noise.sbs) x2, atomic:blur x2
  blend modes: multiply x14, add_sub x8, add x8, max x6, copy x6, subtract x5, min x2
```

## painted_metal_weathering_material

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph painted_metal_weathering (Metal weathering): 170 nodes, 250 connections, longest chain 27
  outputs: diffuse[diffuse], basecolor[baseColor], normal[normal], Specular[specular], glossiness[glossiness], roughness[roughness], metallic[metallic], height[height], ambient_occlusion[ambientOcclusion]
  exposed: Diffuse, basecolor_1, Normal_High_Poly_1, Specular, Input, Input_1, Input_2, Height, Input_3, Normal_Wold_Space, diffuse, basecolor, normal, specular, glossiness, roughness, metallic, height, ambient_occlusion, normal_format, mask, dust, dirtiness, edges_wearing, paint_peeling, rust, rust_peeling, rust_verdigris, paint_cracks_scale, paint_cracks_warp_intensity
  most used nodes: atomic:blend x73, atomic:levels x20, atomic:gradient x12, input:input x12, output:output x9, atomic:uniform x6, atomic:transformation x5, atomic:warp x4, atomic:directionalwarp x4, library:highpass_grayscale (highpass.sbs) x3, atomic:grayscaleconversion x3, atomic:emboss x3
  blend modes: switch x19, multiply x13, copy x13, add x12, max x10, subtract x4, min x2
```

## fabric_weathering

```
package fabric_weathering (format 1.1.0.202601), 1 graph(s)

graph fabric_weathering (Fabric weathering): 164 nodes, 222 connections, longest chain 35
  outputs: Diffuse[diffuse], Normal[normal], Specular[specular], Ambient_Occlusion[ambientOcclusion]
  exposed: Diffuse, Specular, Height, Normal_High_Poly, Normal_Wold_Space, AO, Curvature, Dust, Dirtiness, Edges_Wearing, Used, Age, Age_Threshlod, Creases, Sharp_Edges_Scratches_Scale, Sharp_Edges_Scratches_Warp_Intensity, Edges_Details, Old_Fabric_Desaturation, Old_Fabric_Brightness, Pre_Lighting, Substance_Normal_Intensity, Substance_AO_Intensity
  most used nodes: atomic:blend x56, atomic:levels x26, atomic:gradient x14, atomic:grayscaleconversion x12, atomic:transformation x7, input:input x7, atomic:blur x5, output:output x4, atomic:warp x4, library:highpass_grayscale (highpass.sbs) x3, library:noise_upscale_1 (noise_upscale_1.sbs) x3, atomic:emboss x2
  blend modes: multiply x14, copy x10, add_sub x9, add x8, subtract x7, max x6, min x2
```

## fabric_weathering_material

```
package leather_weathering (format 1.1.0.202601), 1 graph(s)

graph fabric_weathering (Fabric weathering): 182 nodes, 262 connections, longest chain 30
  outputs: diffuse[diffuse], basecolor[baseColor], normal[normal], specular[specular], glossiness[glossiness], roughness[roughness], metallic[metallic], height[height], ambient_occlusion[ambientOcclusion]
  exposed: Diffuse_1, diffuse, basecolor, normal, specular, glossiness, roughness, metallic, height, ambient_occlusion, normal_format, mask, basecolor_1, Input, Specular_1, Input_1, Input_3, Input_4, Height_1, Input_2, AO, Normal_Wold_Space, Input_12, Dust, Dirtiness, Edges_Wearing, Used, Age, Age_Threshlod, Age_Creases
  most used nodes: atomic:blend x72, atomic:levels x29, input:input x12, output:output x9, atomic:gradient x8, atomic:grayscaleconversion x7, atomic:transformation x7, atomic:blur x5, atomic:warp x4, library:highpass_grayscale (highpass.sbs) x3, atomic:emboss x3, library:noise_upscale_1 (noise_upscale_1.sbs) x3
  blend modes: switch x17, copy x16, subtract x15, add x8, max x6, multiply x6, min x3, add_sub x1
```

## leather_weathering_material

```
package leather_weathering (format 1.1.0.202601), 1 graph(s)

graph leather_weathering (Leather weathering): 182 nodes, 264 connections, longest chain 32
  outputs: diffuse[diffuse], basecolor[baseColor], normal[normal], specular[specular], glossiness[glossiness], roughness[roughness], metallic[metallic], height[height], ambient_occlusion[ambientOcclusion]
  exposed: Diffuse_1, diffuse, basecolor, normal, specular, glossiness, roughness, metallic, height, ambient_occlusion, normal_format, mask, Dust, Dirtiness, Edges_Wearing, Used, Age, Age_Threshlod, Cracks_Scale, Cracks_Warp_Intensity, Sharp_Edges_Scratches_Scale, Sharp_Edges_Scratches_Warp_Intensity, Used_Leather_Desaturation, Used_Leather_Brightness, basecolor_1, Input, Specular_1, Input_1, Input_3, Input_4
  most used nodes: atomic:blend x71, atomic:levels x28, input:input x12, atomic:gradient x9, output:output x9, atomic:grayscaleconversion x7, atomic:transformation x6, atomic:emboss x6, atomic:blur x5, atomic:warp x4, library:highpass_grayscale (highpass.sbs) x3, library:noise_upscale_1 (noise_upscale_1.sbs) x3
  blend modes: switch x17, copy x15, add x12, subtract x12, multiply x6, max x5, min x3, add_sub x1
```

## cracks_weathering_material

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph cracks_weathering (Cracks weathering): 88 nodes, 124 connections, longest chain 23
  outputs: Diffuse_1[diffuse], basecolor[baseColor], Normal[normal], Specular[specular], Glossiness[glossiness], Roughness[roughness], Metallic[metallic], Height[height], ambient_occlusion[ambientOcclusion]
  exposed: diffuse, basecolor, normal, specular, glossiness, roughness, metallic, height, ambient_occlusion, normal_format, mask, cracks_propagation, cracks_depth, diffuse_intensity, basecolor_intensity, normal_intensity, specular_intensity, glossiness_intensity, Input_9, Input_13, Input_6, Input, Input_8, Input_11, Input_12, Input_14, Input_2, Input_4, Input_10, roughness_intensity
  most used nodes: atomic:blend x34, input:input x12, output:output x9, atomic:levels x6, atomic:warp x5, library:non_uniform_blur_grayscale (non_uniform_blur.sbs) x2, atomic:transformation x2, atomic:gradient x2, atomic:directionalwarp x2, library:blur_hq_grayscale (blur_hq.sbs) x2, library:cells_1 (cells_1.sbs) x2, atomic:normal x2
  blend modes: switch x17, multiply x8, copy x4, add x3, add_sub x2
```

## moss_weathering_material

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph moss_weathering (Moss weathering): 162 nodes, 232 connections, longest chain 26
  outputs: diffuse[diffuse], basecolor[baseColor], normal[normal], specular[specular], glossiness[glossiness], roughness[roughness], metallic[metallic], ambient_Oolusion[ambientOcclusion], height[height]
  exposed: diffuse, basecolor, normal, specular, glossiness, roughness, metallic, height, ambient_occlusion, normal_format, mask, moss_propagation, Input_2, Input_5, Input, Input_7, Input_6, Input_8, Input_9, Input_11, Input_10, Input_3, Input_4, Moss_Color, Input_12, diffuse_intensity, basecolor_intensity, normal_intensity, specular_intensity, glossiness_intensity
  most used nodes: atomic:blend x57, atomic:levels x24, atomic:gradient x14, input:input x12, output:output x9, library:blend (blend.sbs) x6, library:histogram_scan (histogram_scan.sbs) x5, atomic:grayscaleconversion x4, library:non_uniform_blur_grayscale (non_uniform_blur.sbs) x3, atomic:transformation x3, atomic:hsl x2, library:contrast_luminosity (contrast_luminosity.sbs) x2
  blend modes: switch x17, multiply x11, subtract x10, copy x8, add x7, add_sub x2, max x2
```

## mg_metal_edge_wear

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph mg_metal_edge_wear (Metal edge wear): 29 nodes, 34 connections, longest chain 15
  outputs: mask[-]
  exposed: wear_level, wear_contrast, edges_smoothness, grunge_amount, grunge_scale, ao_masking, curvature_weight, use_custom_grunge, ambient_occlusion, curvature, position, normalWS, input, mask, triplanar, triplanar_blending
  most used nodes: atomic:blend x10, input:input x6, library:histogram_scan (histogram_scan.sbs) x2, atomic:levels x2, atomic:bitmap x2, output:output x1, library:blur_hq_grayscale (blur_hq.sbs) x1, library:make_it_tile_patch_grayscale (make_it_tile_patch_grayscale.sbs) x1, atomic:uniform x1, atomic:sharpen x1, library:safe_transform_grayscale (safe_transform.sbs) x1, library:triplanar_grayscale (triplanar.sbs) x1
  blend modes: switch x4, multiply x3, add_sub x1, add x1, copy x1
```

## mg_leather_wear

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph mg_leather_wear (Leather wear): 19 nodes, 22 connections, longest chain 10
  outputs: mask[-]
  exposed: wear_level, wear_contrast, grunge_amount, ao_masking, curvature_weight, use_custom_grunge, ambient_occlusion, curvature, input, mask
  most used nodes: atomic:blend x7, input:input x4, library:histogram_scan (histogram_scan.sbs) x2, atomic:levels x2, output:output x1, atomic:uniform x1, atomic:bitmap x1, atomic:transformation x1
  blend modes: switch x3, multiply x2, add_sub x1, subtract x1
```

## grunge_concrete

```
package Unsaved Package (format 1.1.0.202601), 1 graph(s)

graph grunge_concrete (Grunge concrete): 102 nodes, 119 connections, longest chain 25
  outputs: output[-]
  exposed: balance, contrast, invert, non_square_expansion, base_noisiness, dirt_specks_opacity, invert_dirt, scratches_opacity, sharpen, large_variation_intensity
  most used nodes: atomic:blend x34, atomic:transformation x11, atomic:levels x8, library:auto_levels (auto_levels.sbs) x7, library:tile_generator (pattern_tile_generator.sbs) x5, library:clouds_2 (noise_clouds_2.sbs) x3, atomic:directionalwarp x2, library:safe_transform_grayscale (safe_transform.sbs) x2, atomic:warp x2, atomic:blur x2, library:bnw_spots_3 (noise_bnw_spots_3.sbs) x2, library:fractal_sum_base_2 (noise_fractal_sum_base.sbs) x2
  blend modes: subtract x9, multiply x6, max x6, copy x3, overlay x3, add x3, min x2, add_sub x2
```

## brick_generator

```
package brick_generator (format 1.1.0.202601), 1 graph(s)

graph brick_generator (Brick generator (Legacy)): 66 nodes, 89 connections, longest chain 14
  outputs: Bricks_Generator[-]
  exposed: Bricks, Bevel, Keep_Ratio, Gap, Middle_Size, Height, Slope, Offset
  most used nodes: atomic:blend x24, atomic:levels x15, atomic:gradient x5, atomic:uniform x5, library:resources/Tile (?himself) x5, atomic:dirmotionblur x4, atomic:transformation x4, library:contrast_luminosity_grayscale (contrast_luminosity.sbs) x3, output:output x1
  blend modes: copy x7, multiply x7, switch x5, min x3, add x1, subtract x1
```

## 05_01_material_samples

```
package Unsaved Package (format 1.1.0.202601), 10 graph(s)

graph wood (Wood): 68 nodes, 82 connections, longest chain 17
  outputs: normal[normal], specular_roughness[specularRoughness/roughness], base_metalness[metalness/metallic], base_color[baseColor]
  most used nodes: atomic:blend x19, atomic:levels x6, atomic:passthrough x5, atomic:dyngradient x4, output:output x4, library:normal_color (normal_color.sbs) x3, library:anisotropic_noise (noise_anisotropic_noise.sbs) x2, atomic:normal x2, library:gradient_linear_1 (gradient_linear_1.sbs) x2, atomic:blur x2, atomic:uniform x2, atomic:gradient x2
  blend modes: copy x4, multiply x4, add_sub x3, subtract x3, overlay x2, screen x2, add x1

graph metal (Metal): 53 nodes, 61 connections, longest chain 20
  outputs: normal[normal], specular_roughness[specularRoughness/roughness], base_metalness[metalness/metallic], base_color[baseColor]
  exposed: basecolor, roughness, dirt_amount
  most used nodes: atomic:blend x10, atomic:directionalwarp x6, atomic:passthrough x4, output:output x4, atomic:uniform x3, library:safe_transform_grayscale (safe_transform.sbs) x3, atomic:levels x3, library:fractal_sum_base (noise_fractal_sum_base_v2.sbs) x2, atomic:blur x2, atomic:sharpen x2, atomic:normal x1, library:scratches_generator_normal (pattern_scratches_generator.sbs) x1
  blend modes: subtract x4, overlay x2, add x2, add_sub x1, min x1

graph brick_wall (Brick wall): 95 nodes, 116 connections, longest chain 27
  outputs: normal[normal], height[height], ambientocclusion[ambientOcclusion], specular_roughness[specularRoughness/roughness], base_metalness[metalness/metallic], base_color[baseColor]
  most used nodes: atomic:blend x30, atomic:passthrough x10, atomic:levels x7, output:output x6, atomic:uniform x5, library:clouds_2 (noise_clouds_2_v2.sbs) x3, library:histogram_scan (histogram_scan.sbs) x3, library:slope_blur_grayscale_2 (slope_blur.sbs) x3, library:voronoi_fractal (noise_voronoi.sbs) x2, library:flood_fill_to_gradient_2 (flood_fill_2.sbs) x2, library:moisture_noise_2 (noise_moisture_noise_2.sbs) x2, library:dirt_3 (noise_dirt_3_v2.sbs) x2
  blend modes: subtract x12, add x6, multiply x3, copy x3, min x2, max x1, screen x1, soft_light x1, overlay x1

graph recycled_plastic (Recycled plastic): 46 nodes, 46 connections, longest chain 8
  outputs: normal[normal], height[height], ambientocclusion[ambientOcclusion], specular_roughness[specularRoughness/roughness], base_metalness[metalness/metallic], base_color[baseColor]
  most used nodes: output:output x6, atomic:uniform x4, atomic:blend x4, atomic:levels x3, library:create_color_palette_16colors (quantize_color.sbs) x3, library:view_color_palette (quantize_color.sbs) x3, library:dirt_2 (noise_dirt_2_v2.sbs) x2, library:fractal_sum_base (noise_fractal_sum_base_v2.sbs) x2, atomic:directionalwarp x2, atomic:normal x1, library:tile_generator (pattern_tile_generator.sbs) x1, atomic:gradient x1
  blend modes: copy x2, add x1, overlay x1

graph stylized_mosaic (Stylized mosaic): 148 nodes, 201 connections, longest chain 37
  outputs: normal[normal], height[height], ambientocclusion[ambientOcclusion], base_metalness[metalness/metallic], specular_roughness[specularRoughness/roughness], base_color[baseColor]
  most used nodes: atomic:blend x28, atomic:passthrough x14, atomic:transformation x10, atomic:uniform x9, output:output x6, atomic:levels x6, library:tile_generator (pattern_tile_generator.sbs) x6, library:flood_fill (flood_fill_2.sbs) x5, library:spline_2dtransform (spline_tools.sbs) x4, atomic:distance x4, library:shape (pattern_shape.sbs) x3, library:flood_fill_to_color (flood_fill_2.sbs) x3
  blend modes: copy x11, max x5, multiply x4, subtract x4, add x2, overlay x2

graph stone_ground (Stone ground): 155 nodes, 202 connections, longest chain 40
  outputs: normal[normal], height[height], ambientocclusion[ambientOcclusion], specular_roughness[specularRoughness/roughness], specular_weight[specularWeight], base_metalness[metalness/metallic], base_color[baseColor]
  most used nodes: atomic:blend x41, atomic:passthrough x19, atomic:levels x13, library:slope_blur_grayscale_2 (slope_blur.sbs) x8, output:output x7, atomic:uniform x6, atomic:gradient x6, library:fractal_sum_base (noise_fractal_sum_base_v2.sbs) x5, library:perlin_noise (noise_perlin_noise_v2.sbs) x4, atomic:grayscaleconversion x4, library:histogram_range (histogram_range.sbs) x4, library:threshold (threshold.sbs) x3
  blend modes: copy x13, subtract x9, min x4, multiply x4, add x4, max x2, add_sub x2, divide x1, screen x1, soft_light x1

graph leather (Leather): 74 nodes, 91 connections, longest chain 32
  outputs: normal[normal], height[height], ambientocclusion[ambientOcclusion], base_color[baseColor], specular_roughness[specularRoughness/roughness], specular_weight[specularWeight], base_metalness[metalness/metallic]
  most used nodes: atomic:blend x16, atomic:levels x10, library:blur_hq_grayscale (blur_hq.sbs) x8, output:output x7, atomic:passthrough x7, atomic:uniform x4, atomic:warp x4, library:tile_generator (pattern_tile_generator.sbs) x2, library:histogram_select (histogram_select.sbs) x2, library:highpass_grayscale (highpass.sbs) x2, atomic:normal x1, library:starburst (starburst.sbs) x1
  blend modes: multiply x4, copy x4, max x2, add x2, screen x2, subtract x1, add_sub x1

graph quilted_satin (Quilted satin): 110 nodes, 140 connections, longest chain 24
  outputs: normal[normal], height[height], ambientocclusion[ambientOcclusion], base_color[baseColor], base_metalness[metalness/metallic], specular_roughness[specularRoughness/roughness]
  most used nodes: atomic:blend x15, atomic:levels x9, atomic:uniform x8, output:output x6, library:tile_generator (pattern_tile_generator.sbs) x6, atomic:normal x6, library:blur_hq_grayscale (blur_hq.sbs) x6, atomic:transformation x5, library:normal_combine (normal_combine.sbs) x5, library:non_uniform_blur_grayscale (non_uniform_blur.sbs) x5, atomic:passthrough x5, atomic:curve x3
  blend modes: multiply x4, copy x4, max x2, add_sub x2, subtract x1, min x1, add x1

graph abstract_fabric (Abstract fabric): 70 nodes, 79 connections, longest chain 19
  outputs: normal[normal], base_color[baseColor], specular_roughness[specularRoughness/roughness], base_metalness[metalness/metallic]
  most used nodes: atomic:blend x15, atomic:uniform x8, atomic:transformation x6, output:output x4, library:tile_generator (pattern_tile_generator.sbs) x4, library:multi_directional_warp_grayscale (multi_directional_warp.sbs) x4, atomic:levels x3, atomic:passthrough x3, atomic:normal x2, library:height_blend (height_blend.sbs) x2, library:highpass_grayscale (highpass.sbs) x2, library:blur_hq_grayscale (blur_hq.sbs) x2
  blend modes: copy x5, multiply x4, subtract x2, max x2, overlay x1, add x1

graph rusty_bolts (Rusty bolts): 119 nodes, 152 connections, longest chain 16
  outputs: base_color[baseColor], base_metalness[metalness/metallic], specular_roughness[specularRoughness/roughness], height[height], normal[normal], ambient_occlusion[ambientOcclusion]
  most used nodes: atomic:blend x21, atomic:levels x14, atomic:passthrough x13, atomic:uniform x9, atomic:transformation x8, output:output x6, atomic:normal x3, library:non_uniform_blur_grayscale (non_uniform_blur.sbs) x3, library:hbao (hbao_2.sbs) x2, library:directional_noise_1 (noise_directional_noise_1_v2.sbs) x2, library:tile_generator (pattern_tile_generator.sbs) x2, atomic:directionalwarp x2
  blend modes: subtract x8, copy x5, multiply x4, add x4
```

## 09_02_advanced_samples

```
package Unsaved Package (format 1.1.0.202601), 4 graph(s)

graph convolution (Convolution): 4 nodes, 3 connections, longest chain 3
  outputs: output[-]
  most used nodes: atomic:pixelprocessor x1, library:gradient_linear_1 (gradient_linear_1.sbs) x1, output:output x1, library:shape (pattern_shape.sbs) x1

graph loop (Loop): 3 nodes, 2 connections, longest chain 3
  outputs: output[-]
  most used nodes: output:output x1, library:shape (pattern_shape.sbs) x1, atomic:pixelprocessor x1

graph grid (Grid): 2 nodes, 1 connections, longest chain 2
  outputs: output[-]
  exposed: x_amount, y_amount
  most used nodes: atomic:fxmaps x1, output:output x1

graph noise (Noise): 2 nodes, 1 connections, longest chain 2
  outputs: output[-]
  most used nodes: atomic:fxmaps x1, output:output x1
```
