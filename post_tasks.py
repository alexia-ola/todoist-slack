import json
import os
import sys
from datetime import date

import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

TODOIST_TOKEN = os.environ["TODOIST_TOKEN"]
SLACK_TOKEN = os.environ["SLACK_TOKEN"]
SLACK_CHANNEL_IDS = [c.strip() for c in os.environ["SLACK_CHANNEL_IDS"].split(",")]
STATE_FILE = os.path.join(os.path.dirname(__file__), "state.json")


def fetch_todays_tasks():
    today = date.today().isoformat()
    resp = requests.get(
        "https://api.todoist.com/api/v1/tasks",
        headers={"Authorization": f"Bearer {TODOIST_TOKEN}"},
    )
    resp.raise_for_status()
    all_tasks = {t["id"]: t for t in resp.json()["results"]}

    due_today = {id: t for id, t in all_tasks.items()
                 if t.get("due") and t["due"]["date"] <= today}

    # Include parent tasks as section headers when only their subtasks are due
    headers = {}
    for t in list(due_today.values()):
        pid = t["parent_id"]
        if pid and pid not in due_today and pid in all_tasks:
            headers[pid] = all_tasks[pid]

    return due_today, headers


def format_message(tasks):
    """Build Slack message from a flat list of task dicts with parent_id/done/header fields."""
    today = date.today().strftime("%A, %B %-d")
    lines = [f"*To-dos for {today}*"]

    if not tasks:
        lines.append("_Nothing due today!_")
        return "\n".join(lines)

    task_map = {t["id"]: t for t in tasks}

    children = {}
    for t in tasks:
        pid = t["parent_id"]
        if pid and pid in task_map:
            children.setdefault(pid, []).append(t)

    roots = [t for t in tasks if not t["parent_id"] or t["parent_id"] not in task_map]

    def walk(task, depth):
        indent = "    " * depth
        bullet = "•" if depth == 0 else "◦"
        content = task["content"]
        if task["done"]:
            content = f"~{content}~"
        if task.get("header"):
            content = f"_{content}_"
        lines.append(f"{indent}{bullet} {content}")
        for child in children.get(task["id"], []):
            walk(child, depth + 1)

    for root in roots:
        walk(root, 0)

    return "\n".join(lines)


def post_to_slack(channel_id, text):
    resp = requests.post(
        "https://slack.com/api/chat.postMessage",
        headers={"Authorization": f"Bearer {SLACK_TOKEN}"},
        json={"channel": channel_id, "text": text},
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        print(f"Slack error ({channel_id}): {data.get('error')}", file=sys.stderr)
        sys.exit(1)
    return data["ts"]


def update_slack(channel_id, ts, text):
    resp = requests.post(
        "https://slack.com/api/chat.update",
        headers={"Authorization": f"Bearer {SLACK_TOKEN}"},
        json={"channel": channel_id, "ts": ts, "text": text},
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        print(f"Slack error ({channel_id}): {data.get('error')}", file=sys.stderr)
        sys.exit(1)


def main():
    due_today, headers = fetch_todays_tasks()
    today = date.today().isoformat()

    # Load existing state to preserve completed tasks and message timestamps
    existing_messages = {}
    prev_tasks = {}
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            existing_state = json.load(f)
        if existing_state.get("date") == today:
            existing_messages = {m["channel_id"]: m["ts"] for m in existing_state.get("messages", [])}
            prev_tasks = {t["id"]: t for t in existing_state.get("tasks", [])}

    # Build task list from active tasks, preserving done status from previous state
    active_ids = set(due_today.keys()) | set(headers.keys())
    tasks = [
        {
            "id": t["id"],
            "content": t["content"],
            "parent_id": t["parent_id"],
            "done": prev_tasks.get(t["id"], {}).get("done", False),
            "header": t["id"] in headers,
        }
        for t in {**due_today, **headers}.values()
    ]

    # Re-add tasks that were completed since last run (gone from Todoist, were in state)
    for task_id, prev_task in prev_tasks.items():
        if task_id not in active_ids and not prev_task.get("header"):
            tasks.append({**prev_task, "done": True})

    text = format_message(tasks)

    messages = []
    for channel_id in SLACK_CHANNEL_IDS:
        if channel_id in existing_messages:
            update_slack(channel_id, existing_messages[channel_id], text)
            messages.append({"channel_id": channel_id, "ts": existing_messages[channel_id]})
            print(f"Updated existing message in {channel_id}.")
        else:
            ts = post_to_slack(channel_id, text)
            messages.append({"channel_id": channel_id, "ts": ts})
            print(f"Posted to {channel_id}. ts: {ts}")

    state = {
        "date": today,
        "messages": messages,
        "tasks": tasks,
    }
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


if __name__ == "__main__":
    main()
