# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

import sys
from pathlib import Path

from west.commands import WestCommand

_zview_mcp_base = Path(__file__).parent.parent.parent


class ZViewMCPCommand(WestCommand):
    def __init__(self):
        super().__init__(
            "zview-mcp",
            "Serve ZView to an MCP client over stdio",
            "An MCP server for AI agents, on the zview checkout of this workspace. "
            "Add it to a client as `west zview-mcp`, run from the workspace.",
        )

    def do_add_parser(self, parser_adder):
        return parser_adder.add_parser(self.name, help=self.help, description=self.description)

    def do_run(self, args, unknown_args):
        zview = self.manifest.get_projects(["zview"])[0]
        sys.path.insert(0, str(Path(zview.abspath) / "src"))
        sys.path.insert(0, str(_zview_mcp_base / "src"))

        from zview_mcp.server import main

        sys.exit(main())
