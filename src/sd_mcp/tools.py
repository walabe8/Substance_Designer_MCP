"""Tool definitions. Each maps one-to-one onto a bridge op."""

PKG = {"type": ["integer", "string"], "description": "Package index or file path. Optional when one package is open."}
GRAPH = {"type": "string", "description": "Graph identifier. Optional when the package has one graph."}

# Bridge ops with no MCP tool on purpose: an agent has no use for them.
CLI_ONLY_OPS = frozenset({"rotate_token"})

# Added to every tool that talks to a Designer.
COMMON = {
    "session": {"type": "string", "description": "Session id from sd_sessions. Only needed when several Designers are running."},
    "wait_s": {"type": "number", "description": "How long to queue behind another request before failing with BUSY. Default 10."},
}


def _t(name, op, description, props=None, required=None):
    return {
        "name": name,
        "op": op,
        "description": description,
        "inputSchema": {"type": "object", "properties": props or {}, "required": required or []},
    }

TOOLS = [
    _t("sd_sessions", None,
       "List the running Designers and what each reports: session id, version, how many packages are open. Use the id as `session` on any other tool when more than one Designer is running."),
    _t("sd_ping", "ping", "Which Designer is connected: version, Python version. Fails clearly if Designer is not running."),
    _t("sd_inspect", "inspect",
       "List open packages and graphs with parameters. With include_nodes, also nodes, connections and output usages, in pages: node_limit (default 200, max 1000) from node_offset; a truncated graph returns next_offset. Pass package and graph to page through one large graph. summary adds a count of nodes per definition, a cheap way to size up a big graph first.",
       {"include_nodes": {"type": "boolean"}, "node_limit": {"type": "integer"}, "node_offset": {"type": "integer"},
        "summary": {"type": "boolean"}, "package": PKG, "graph": GRAPH}),
    _t("sd_python", "python",
       "Run Python inside Designer with `sd` and `app` in scope. Assign `result` to return a value. Use for anything the other tools do not cover.",
       {"code": {"type": "string"}}, ["code"]),
    _t("sd_new_package", "new_package", "Create an empty unsaved package."),
    _t("sd_new_graph", "new_graph", "Create an empty compositing graph in a package.",
       {"package": PKG, "identifier": {"type": "string"}}),
    _t("sd_new_node", "new_node", "Add a node. definition is an atomic id such as sbs::compositing::blend, or a library id such as lib::noise_perlin_noise::perlin_noise. Find ids with sd_node_types.",
       {"definition": {"type": "string"}, "package": PKG, "graph": GRAPH,
        "x": {"type": "number"}, "y": {"type": "number"}}, ["definition"]),
    _t("sd_move_node", "move_node", "Move a node.",
       {"node": {"type": "string"}, "x": {"type": "number"}, "y": {"type": "number"}, "package": PKG, "graph": GRAPH},
       ["node", "x", "y"]),
    _t("sd_delete_node", "delete_node", "Delete a node.",
       {"node": {"type": "string"}, "package": PKG, "graph": GRAPH}, ["node"]),
    _t("sd_connect", "connect",
       "Connect an output of one node to an input of another. Defaults to the first output and first connectable input.",
       {"from_node": {"type": "string"}, "to_node": {"type": "string"},
        "from_output": {"type": "string"}, "to_input": {"type": "string"}, "package": PKG, "graph": GRAPH},
       ["from_node", "to_node"]),
    _t("sd_set_param", "set_param",
       "Set a property. Omit node to set a graph parameter such as $randomseed. Colours and vectors are lists of numbers.",
       {"id": {"type": "string"}, "value": {}, "node": {"type": "string"},
        "category": {"type": "string", "enum": ["input", "annotation"]}, "package": PKG, "graph": GRAPH},
       ["id", "value"]),
    _t("sd_save_package", "save_package",
       "Save a package to a new .sbs path. Refuses to overwrite: save an increment instead.",
       {"path": {"type": "string"}, "package": PKG}, ["path"]),
    _t("sd_capture", "capture",
       "Render images of the graph and return them. mode 'single': one node's output; 'tiled': one node's output repeated tile x tile to check seams; 'sheet': every output node in a labelled contact sheet. Temporarily adds then removes an output node.",
       {"mode": {"type": "string", "enum": ["single", "tiled", "sheet"]}, "node": {"type": "string"},
        "output": {"type": "string", "description": "Node output id; defaults to the first."},
        "size": {"type": "integer"}, "tile": {"type": "integer"}, "package": PKG, "graph": GRAPH}),
    _t("sd_export_textures", "export_textures",
       "Export every output node of a graph as images plus meta.json, at a chosen resolution and bit depth. path must be a new or empty folder. The graph's size and format settings are restored afterwards. tile_size_cm, height_range_mm and normal_convention are recorded as given, not computed.",
       {"path": {"type": "string"}, "name": {"type": "string"},
        "resolution": {"type": "integer", "description": "Power of two, 16 to 8192. Default 1024."},
        "bit_depth": {"type": "string", "enum": ["8", "16", "16f", "32f"]},
        "file_format": {"type": "string", "enum": ["png", "tif", "exr", "tga", "hdr", "jpg"]},
        "tile_size_cm": {"type": "number"}, "height_range_mm": {"type": "number"},
        "normal_convention": {"type": "string", "enum": ["opengl", "directx"]}, "notes": {"type": "string"},
        "package": PKG, "graph": GRAPH}, ["path"]),
    _t("sd_export_sbsar", "export_sbsar",
       "Cook a saved package to .sbsar with sbscooker. The package must be saved to disk first.",
       {"path": {"type": "string", "description": "Output folder."}, "package": PKG}, ["path"]),
    _t("sd_compare", "compare",
       "Put a candidate image beside a reference image and measure the differences. Candidate is an image path, or give node (with package and graph) to render that node first. Returns numbers and the three largest differences in plain words, and writes reference, candidate, difference and sheet images plus metrics.json to a folder. Compares 8-bit look after scaling, not physical accuracy.",
       {"reference": {"type": "string", "description": "Path to the reference image."},
        "candidate": {"type": "string", "description": "Path to the candidate image."},
        "node": {"type": "string"}, "output": {"type": "string"}, "size": {"type": "integer"},
        "out_dir": {"type": "string"}, "package": PKG, "graph": GRAPH}, ["reference"]),
    _t("sd_jobs", "jobs",
       "Run a slow op in the background and watch it. action 'start' runs `target` (for example export_textures, export_sbsar) with `args` and returns a job id at once; 'status' and 'wait' (up to for_s seconds, max 120) return progress and, when done, the result or error; 'cancel' stops it and cleans up; 'list' shows recent jobs. While a job runs, other tools fail with BUSY except sd_ping and sd_jobs.",
       {"action": {"type": "string", "enum": ["start", "status", "wait", "cancel", "list"]},
        "job": {"type": "string", "description": "Job id. Defaults to the most recent job."},
        "target": {"type": "string", "description": "For start: the op name, such as export_textures."},
        "args": {"type": "object", "description": "For start: that op's arguments."},
        "for_s": {"type": "number", "description": "For wait: seconds to wait for the job to finish."}},
       ["action"]),
    _t("sd_node_types", "node_types",
       "Search the node types you can add: Designer's built-in (atomic) nodes and its node library (noises, generators, filters). Matches words in the id, label, tags, category and description. Use the returned id with sd_new_node. Call this instead of guessing node names.",
       {"query": {"type": "string", "description": "Words to look for, for example 'perlin noise' or 'edge wear'. Omit to browse."},
        "kind": {"type": "string", "enum": ["all", "atomic", "library"]},
        "category": {"type": "string", "description": "Library category, such as Generator or Filter."},
        "limit": {"type": "integer"}, "include_hidden": {"type": "boolean", "description": "Include helper nodes hidden in Designer's library. Default true."}}),
    _t("sd_node_type", "node_type",
       "Describe one node type by id: its inputs, outputs and parameters with types, defaults, ranges and enum options. Read this before setting a node's parameters.",
       {"id": {"type": "string"}}, ["id"]),
]
