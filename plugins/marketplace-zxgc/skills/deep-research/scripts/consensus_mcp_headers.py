#!/usr/bin/env python3
"""headersHelper for the Consensus MCP server (https://mcp.consensus.app/mcp).

Claude Code runs this at connect time and reads a JSON object of HTTP headers from
stdout. The key is looked up on each run (env CONSENSUS_API_KEY, else the
`CONSENSUS-APIKEY = "..."` line in ~/.config/deep-research/consensus.env), so it is never copied into
~/.claude.json. Prints nothing but the header JSON; exits 1 without output on a missing key.
"""
import importlib.util
import json
import sys
from pathlib import Path

SEARCH_SCRIPT = Path(__file__).with_name('consensus_search.py')


def main():
    spec = importlib.util.spec_from_file_location('consensus_search', SEARCH_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    key = module.load_key('~/.config/deep-research/consensus.env')
    if not key:
        print('Consensus key not found (env CONSENSUS_API_KEY or ~/.config/deep-research/consensus.env)', file=sys.stderr)
        return 1
    print(json.dumps({'Authorization': 'Bearer ' + key}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
