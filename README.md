# substance-designer-mcp

Drive Adobe Substance 3D Designer from an MCP client, with the
`substance-designer-artist` and `image-to-substance` skills. It has
a stdio MCP server, a bridge plugin that starts inside
Designer, and a Claude Code plugin manifest.

```
MCP client --stdio--> sd-mcp --127.0.0.1 + token--> sd_bridge (inside Designer)
                                  (one bridge per running Designer)
```

## Install

1. Install the Designer side once. Designer loads everything in
   `python/sduserplugins` at startup, so the bridge starts with Designer:

   ```sh
   uvx --from . sd-mcp bridge install --dry-run   # shows where it will write
   uvx --from . sd-mcp bridge install
   ```

   Then restart Designer. `sd-mcp bridge status` shows what is installed and
   whether the bridge answers. Set `SD_MCP_AUTOSTART=0` to stop the bridge
   from starting.

2. Add the server to your client, either as a Claude Code plugin
   (`.claude-plugin/`, which also brings the skills) or by hand:

   ```json
   { "mcpServers": { "substance-designer": { "command": "uvx", "args": ["--from", "<path to this folder>", "sd-mcp"] } } }
   ```

3. Start Designer, then your client, and ask for `sd_ping`.

## Notes

- Requests run on Designer's main thread. `server.py` changes need a Designer
  restart; `handlers.py` changes can be hot-reloaded with `sd_python`:
  `importlib.reload(sd_bridge.handlers)`.
- `uvx` caches local builds; when editing the source, run
  `PYTHONPATH=src python -m sd_mcp ...` instead.
- `sd_capture` and `sd_export_textures` / `sd_export_sbsar` exist. `sd_compare` does too.

## Several Designers, busy and errors

- Each running Designer registers a session in `~/.sd_bridge/sessions/`
  (override the folder with `SD_MCP_STATE_DIR`). `sd_sessions` lists them. With
  one running, tools use it; with several, pass `session`.
- One request runs at a time. Another that arrives waits up to `wait_s`
  seconds (default 10), then fails with `BUSY` and a `retry_after_s` hint. It
  has not run, so retrying is safe.
- Errors have a code (`BAD_ARGS`, `INVALID`, `NOT_FOUND`, `EXISTS`, `BUSY`,
  `TIMEOUT`, `INTERNAL` and others) and a message.
- After upgrading, restart Designer and run `sd-mcp bridge install`. A newer
  `sd-mcp` cannot see an older bridge, which used a different port file.

## Tests

No Designer needed. From this folder:

```sh
python -m unittest discover -s tests -t .
```

Tests use a throwaway `SD_MCP_STATE_DIR`, so they never touch the token of a
running Designer.
