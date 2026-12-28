# Arcade Cloud worker — acta-probata-mcp

Thin worker for [Arcade](https://arcade.dev): the eight deterministic tools of `acta-probata-mcp`
(version 1.1.3, PyPI) exposed through `arcade_mcp_server.MCPApp`. Read-only, idempotent, closed
world: no `requires_auth`, no `requires_secrets`, no network call inside a tool.

    # local (stdio)
    python src/acta_probata_arcade/server.py

    # deploy (free tier)
    export ARCADE_URL=https://cloud.arcade.dev
    export ARCADE_API_KEY=...
    arcade deploy --entrypoint src/acta_probata_arcade/server.py

The PyPI package `acta-probata-mcp` does not depend on `arcade-mcp-server`: this directory has its
own `pyproject.toml` and is never included in the published wheel or sdist.
