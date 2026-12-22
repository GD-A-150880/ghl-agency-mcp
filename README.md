# GHL Agency Assistant (MCP Server for GoHighLevel)

[![CI](https://github.com/GD-A-150880/ghl-agency-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/GD-A-150880/ghl-agency-mcp/actions/workflows/ci.yml)

An MCP server that lets Claude (or any MCP client) answer the questions a GoHighLevel agency asks every day, in plain English:

- "Which leads have gone cold this week?"
- "How much is in my pipeline, stage by stage?"
- "How fast are we replying to new leads?"
- "What appointments do we have today?"
- "Create follow-up tasks for every stale lead."

It talks to the GoHighLevel API v2 with a Private Integration token. Write actions always show a preview first and only run after you approve.

It runs locally for Claude Desktop, Claude Code and the MCP Inspector, or online (for example on Railway) as a remote connector that works in Claude on the web, desktop and mobile with nothing to install.

## Tools

| Tool | Type | What it does |
|---|---|---|
| `ping` | check | Confirms the server is running |
| `check_ghl_connection` | check | Confirms the token and location ID work and shows the contact count |
| `stale_leads` | read | Open opportunities with no update in X days (default 7), oldest first, with stage, value and phone |
| `pipeline_summary` | read | Number of open deals and total value in each pipeline stage |
| `speed_to_lead` | read | For contacts added in the last X days: minutes until the first outbound reply, the median, and who has had no reply |
| `todays_appointments` | read | Today's appointments across all calendars, in the business timezone |
| `create_follow_up_tasks` | write | Adds a "Follow up" task due tomorrow to every stale lead (max 25 per run) |
| `add_note` | write | Adds a note to one contact, found by name, email or phone |

## Safety

This server can change a live CRM, so writes are guarded:

1. **Preview first.** Write tools return a preview by default. Nothing changes until the tool is called again with `confirm=true`, after the user approves.
2. **READ_ONLY mode.** Set `READ_ONLY=true` in `.env` and every write is blocked.
3. **Audit log.** Every change is written to `actions.log` (time, action, contact, created ID).
4. **Limits.** At most 25 tasks per run. `add_note` refuses to act if the search matches more than one contact.

## Setup

### 1. GoHighLevel Private Integration

In your sub-account: **Settings → Private Integrations → Create new integration**. Give it these scopes:

`contacts.readonly`, `contacts.write`, `opportunities.readonly`, `calendars.readonly`, `calendars/events.readonly`, `conversations.readonly`, `conversations/message.readonly`

Copy the token. Your location ID is in **Settings → Business Profile**.

### 2. Install

```bash
git clone https://github.com/GD-A-150880/ghl-agency-mcp.git
cd ghl-agency-mcp
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your values:

```
GHL_TOKEN=your-private-integration-token
GHL_LOCATION_ID=your-location-id
GHL_TIMEZONE=America/Chicago
READ_ONLY=false
```

Never commit `.env`. It is already in `.gitignore`.

### 3. Connect a client

**MCP Inspector (quickest test):**

```bash
npx @modelcontextprotocol/inspector@latest venv/Scripts/python.exe -u server.py
```

**Claude Code:**

```bash
claude mcp add ghl-agency-assistant -- C:\path\to\ghl-agency-mcp\venv\Scripts\python.exe C:\path\to\ghl-agency-mcp\server.py
```

**Claude Desktop** (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "ghl-agency-assistant": {
      "command": "C:\\path\\to\\ghl-agency-mcp\\venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\ghl-agency-mcp\\server.py"]
    }
  }
}
```

### 4. Run it online (Railway)

The same code runs as a remote MCP server when a `PORT` variable is set. Deploy the repo on Railway (it uses the included Dockerfile) and add these variables:

| Variable | Value |
|---|---|
| `GHL_TOKEN` | your Private Integration token |
| `GHL_LOCATION_ID` | your location ID |
| `GHL_TIMEZONE` | e.g. `America/Chicago` |
| `READ_ONLY` | `true` for a demo, `false` to allow writes |
| `MCP_SECRET` | a long random string |

Generate a domain in Railway. The home page shows the server status and tools. Then in Claude, go to **Settings → Add custom connector** and use:

```
https://YOUR-DOMAIN/mcp/YOUR-MCP_SECRET
```

Anyone with this URL can use the server, so keep it private. For client use, add OAuth sign-in.

## Tests

The tests replace the GHL API with fake data, so they never touch a real account. GitHub Actions runs them on every push.

```bash
pytest -v
```

They check stale-lead detection, pipeline totals, that preview mode writes nothing, and that READ_ONLY mode blocks writes.

## How it differs from HighLevel's official MCP server

HighLevel's official MCP server gives an AI general access to the API: it searches operations and calls them. This project is narrower on purpose. Each tool answers one agency question with a ready-made, readable answer, and writes go through preview, confirmation, READ_ONLY mode and an audit log.

## Built with

Python, the official MCP Python SDK, httpx, GoHighLevel API v2, Docker, Railway, pytest, GitHub Actions.

## Author

Muhammad Hisham Akram, HighLevel Certified Admin and Make.com Level 5 certified automation developer.
[LinkedIn](https://www.linkedin.com/in/muhammad-hisham-akram-a33071188/) · [YouTube](https://www.youtube.com/@MuhammadHishamAkram)
