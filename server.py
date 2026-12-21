"""GHL Agency Assistant: an MCP server that answers agency questions about a GoHighLevel account."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

# Load .env from this folder, even when Claude starts the server from somewhere else
load_dotenv(Path(__file__).with_name(".env"))

API = "https://services.leadconnectorhq.com"
LOCATION_ID = os.environ["GHL_LOCATION_ID"]
TZ = ZoneInfo(os.environ.get("GHL_TIMEZONE", "America/Chicago"))
READ_ONLY = os.environ.get("READ_ONLY", "false").lower() == "true"
LOG_FILE = Path(__file__).with_name("actions.log")

mcp = MCPServer("GHL Agency Assistant")


def ghl(path: str, version: str = "2021-07-28", body: dict | None = None, **params) -> dict:
    """Call a GoHighLevel API path (GET, or POST when body is given) and return the JSON."""
    response = httpx.request(
        "POST" if body is not None else "GET",
        API + path,
        params=params,
        json=body,
        headers={"Authorization": f"Bearer {os.environ['GHL_TOKEN']}", "Version": version},
        timeout=30,
    )
    if response.status_code not in (200, 201):
        raise RuntimeError(f"GoHighLevel error {response.status_code} on {path}: {response.text[:200]}")
    return response.json()


def parse_time(value: str) -> datetime:
    """GHL returns ISO times like 2026-12-01T10:00:00.000Z; times with no zone are business time."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=TZ)


def open_opportunities(max_pages: int = 10) -> list[dict]:
    """All open opportunities, up to max_pages x 100."""
    # ponytail: caps at 1,000 opportunities; raise max_pages for bigger accounts
    results, extra = [], {}
    for _ in range(max_pages):
        data = ghl("/opportunities/search", location_id=LOCATION_ID, status="open", limit=100, **extra)
        results += data.get("opportunities", [])
        meta = data.get("meta", {})
        if not meta.get("nextPage"):
            break
        extra = {"startAfter": meta["startAfter"], "startAfterId": meta["startAfterId"]}
    return results


def stage_names() -> dict[str, tuple[str, str]]:
    """Map stage id -> (pipeline name, stage name)."""
    names = {}
    for pipeline in ghl("/opportunities/pipelines", locationId=LOCATION_ID).get("pipelines", []):
        for stage in pipeline.get("stages", []):
            names[stage["id"]] = (pipeline["name"], stage["name"])
    return names


def log_action(action: str, details: dict) -> None:
    """Append one line per change to actions.log, so every write can be audited."""
    entry = {"time": datetime.now(TZ).isoformat(timespec="seconds"), "action": action, **details}
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def stale_opportunities(days: int) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stale = [o for o in open_opportunities() if parse_time(o["updatedAt"]) < cutoff]
    return sorted(stale, key=lambda o: o["updatedAt"])


@mcp.tool()
def ping() -> str:
    """Check that the GHL Agency Assistant is running."""
    return "GHL Agency Assistant is connected and running."


@mcp.tool()
def check_ghl_connection() -> str:
    """Check that the GoHighLevel token and location ID work."""
    total = ghl("/contacts/", locationId=LOCATION_ID, limit=1).get("meta", {}).get("total", "unknown")
    return f"Connected to GoHighLevel. This sub-account has {total} contacts."


@mcp.tool()
def stale_leads(days: int = 7) -> str:
    """List open opportunities with no update in the last `days` days, oldest first."""
    stages = stage_names()
    stale = stale_opportunities(days)
    if not stale:
        return f"No stale leads. Every open opportunity was updated in the last {days} days."
    lines = [f"{len(stale)} open opportunities have not been updated in {days}+ days:"]
    for o in stale[:50]:
        idle = (datetime.now(timezone.utc) - parse_time(o["updatedAt"])).days
        pipeline, stage = stages.get(o.get("pipelineStageId"), ("?", "?"))
        contact = o.get("contact") or {}
        lines.append(
            f"- {o.get('name') or contact.get('name', 'No name')} | {pipeline} > {stage} | "
            f"${o.get('monetaryValue') or 0:,.0f} | idle {idle} days | {contact.get('phone') or contact.get('email') or ''}"
        )
    return "\n".join(lines)


@mcp.tool()
def pipeline_summary() -> str:
    """Count and total value of open opportunities in each pipeline stage."""
    stages = stage_names()
    totals: dict[tuple[str, str], list] = {}
    for o in open_opportunities():
        key = stages.get(o.get("pipelineStageId"), ("Unknown pipeline", "Unknown stage"))
        count_value = totals.setdefault(key, [0, 0.0])
        count_value[0] += 1
        count_value[1] += o.get("monetaryValue") or 0
    if not totals:
        return "There are no open opportunities."
    lines = ["Open opportunities by stage:"]
    for (pipeline, stage), (count, value) in sorted(totals.items()):
        lines.append(f"- {pipeline} > {stage}: {count} deals, ${value:,.0f}")
    all_count = sum(c for c, _ in totals.values())
    all_value = sum(v for _, v in totals.values())
    lines.append(f"Total: {all_count} open deals worth ${all_value:,.0f}")
    return "\n".join(lines)


@mcp.tool()
def speed_to_lead(days: int = 7) -> str:
    """For contacts added in the last `days` days, how long until the first outbound reply."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    contacts = ghl("/contacts/", locationId=LOCATION_ID, limit=100).get("contacts", [])
    new = [c for c in contacts if parse_time(c["dateAdded"]) >= cutoff][:20]
    # ponytail: checks the 20 newest contacts only, one API call each; add paging if needed
    if not new:
        return f"No new contacts in the last {days} days."
    lines, minutes = [], []
    for c in new:
        name = c.get("contactName") or c.get("firstName") or c.get("phone") or "No name"
        added = parse_time(c["dateAdded"])
        conv = ghl("/conversations/search", "2021-04-15", locationId=LOCATION_ID, contactId=c["id"]).get("conversations", [])
        first_out = None
        if conv:
            msgs = ghl(f"/conversations/{conv[0]['id']}/messages", "2021-04-15", limit=100).get("messages", {}).get("messages", [])
            out_times = [parse_time(m["dateAdded"]) for m in msgs if m.get("direction") == "outbound"]
            first_out = min(out_times) if out_times else None
        if first_out:
            mins = max(0, (first_out - added).total_seconds() / 60)
            minutes.append(mins)
            lines.append(f"- {name}: first reply after {mins:.0f} min")
        else:
            lines.append(f"- {name}: NO REPLY YET (added {added.astimezone(TZ):%b %d %I:%M %p})")
    summary = f"{len(new)} new contacts in the last {days} days. "
    if minutes:
        minutes.sort()
        summary += f"Median first reply: {minutes[len(minutes) // 2]:.0f} min. "
    summary += f"Not replied to: {len(new) - len(minutes)}."
    return summary + "\n" + "\n".join(lines)


@mcp.tool()
def todays_appointments() -> str:
    """List today's appointments across all calendars, in the business timezone."""
    now = datetime.now(TZ)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    calendars = ghl("/calendars/", "2021-04-15", locationId=LOCATION_ID).get("calendars", [])
    events = []
    for cal in calendars:
        data = ghl(
            "/calendars/events", "2021-04-15", locationId=LOCATION_ID, calendarId=cal["id"],
            startTime=int(start.timestamp() * 1000), endTime=int(end.timestamp() * 1000),
        )
        for e in data.get("events", []):
            if e.get("appointmentStatus") != "cancelled":
                events.append((parse_time(e["startTime"]), cal["name"], e))
    if not events:
        return f"No appointments today ({start:%A %b %d})."
    events.sort(key=lambda x: x[0])
    lines = [f"{len(events)} appointments today ({start:%A %b %d}):"]
    for when, cal_name, e in events:
        lines.append(f"- {when.astimezone(TZ):%I:%M %p} | {e.get('title') or 'No title'} | {cal_name} | {e.get('appointmentStatus', '')}")
    return "\n".join(lines)


@mcp.tool()
def create_follow_up_tasks(days: int = 7, confirm: bool = False) -> str:
    """Create a follow-up task (due tomorrow) on each stale lead's contact.
    First call with confirm=false to get a preview. Only call with confirm=true after the user approves the preview."""
    stale = [o for o in stale_opportunities(days) if (o.get("contact") or {}).get("id")][:25]
    # ponytail: max 25 tasks per run, so one mistake can't flood the account
    if not stale:
        return f"No stale leads older than {days} days, so no tasks to create."
    names = [o.get("name") or o["contact"].get("name", "No name") for o in stale]
    if not confirm:
        return (f"PREVIEW ONLY, nothing created. This would create {len(stale)} follow-up tasks due tomorrow:\n- "
                + "\n- ".join(names) + "\nAsk the user to approve, then call again with confirm=true.")
    if READ_ONLY:
        return "READ_ONLY mode is on, so no tasks were created. Set READ_ONLY=false in .env to allow changes."
    due = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    done = []
    for o, name in zip(stale, names):
        idle = (datetime.now(timezone.utc) - parse_time(o["updatedAt"])).days
        task = ghl(f"/contacts/{o['contact']['id']}/tasks", body={
            "title": f"Follow up: {name}",
            "body": f"No update for {idle} days. Created by GHL Agency Assistant.",
            "dueDate": due,
            "completed": False,
        })
        log_action("create_task", {"contact_id": o["contact"]["id"], "name": name, "task_id": task.get("task", {}).get("id")})
        done.append(name)
    return f"Created {len(done)} follow-up tasks due tomorrow:\n- " + "\n- ".join(done)


@mcp.tool()
def add_note(contact: str, note: str, confirm: bool = False) -> str:
    """Add a note to one contact, found by name, email or phone.
    First call with confirm=false to get a preview. Only call with confirm=true after the user approves the preview."""
    matches = ghl("/contacts/", locationId=LOCATION_ID, query=contact, limit=5).get("contacts", [])
    if len(matches) != 1:
        found = ", ".join(m.get("contactName") or m.get("email") or m.get("phone") or m["id"] for m in matches)
        return f"Found {len(matches)} contacts for '{contact}'{': ' + found if found else ''}. Ask the user for a more exact name, email or phone."
    c = matches[0]
    name = c.get("contactName") or c.get("email") or c.get("phone")
    if not confirm:
        return f"PREVIEW ONLY, nothing saved. This would add this note to {name}:\n\"{note}\"\nAsk the user to approve, then call again with confirm=true."
    if READ_ONLY:
        return "READ_ONLY mode is on, so the note was not added. Set READ_ONLY=false in .env to allow changes."
    result = ghl(f"/contacts/{c['id']}/notes", body={"body": note})
    log_action("add_note", {"contact_id": c["id"], "name": name, "note_id": result.get("note", {}).get("id")})
    return f"Note added to {name}."


if __name__ == "__main__":
    mcp.run()
