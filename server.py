"""GHL Agency Assistant: an MCP server that answers agency questions about a GoHighLevel account."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

# Load .env from this folder, even when Claude starts the server from somewhere else
load_dotenv(Path(__file__).with_name(".env"))

mcp = MCPServer("GHL Agency Assistant")


@mcp.tool()
def ping() -> str:
    """Check that the GHL Agency Assistant is running."""
    return "GHL Agency Assistant is connected and running."


@mcp.tool()
def check_ghl_connection() -> str:
    """Check that the GoHighLevel token and location ID work."""
    response = httpx.get(
        "https://services.leadconnectorhq.com/contacts/",
        params={"locationId": os.environ["GHL_LOCATION_ID"], "limit": 1},
        headers={"Authorization": f"Bearer {os.environ['GHL_TOKEN']}", "Version": "2021-07-28"},
        timeout=20,
    )
    if response.status_code != 200:
        return f"GoHighLevel connection failed ({response.status_code}): {response.text[:200]}"
    total = response.json().get("meta", {}).get("total", "unknown")
    return f"Connected to GoHighLevel. This sub-account has {total} contacts."


if __name__ == "__main__":
    mcp.run()
