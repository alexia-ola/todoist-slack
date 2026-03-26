import json
import os
import sys
from datetime import date

import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

TODOIST_TOKEN = os.environ["TODOIST_TOKEN"]
SLACK_TOKEN = os.environ["SLACK_TOKEN"]
STATE_FILE = os.path.join(os.path.dirname(__file__), "state.json")



def fetch_active_task_ids():
    today = date.today().isoformat()
    resp = requests.get(
        "https://api.todoist.com/api/v1/tasks",
        headers={"Authorization": f"Bearer {TODOIST_TOKEN}"},
    )
    resp.raise_for_status()
    tasks = resp.json()["results"]
    return {t["id"] for t in tasks if t.get("due") and t["due"]["date"] <= today}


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


def update_slack(channel_id, ts, text):
    resp = requests.post(
        "https://slack.com/api/chat.update",
        headers={"Authorization": f"Bearer {SLACK_TOKEN}"},
        json={"channel": channel_id, "ts": ts, "text": text},
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        print(f"Slack error: {data.get('error')}", file=sys.stderr)
        sys.exit(1)


def main():
    if not os.path.exists(STATE_FILE):
        print("No state file found. Run post_tasks.py first.")
        return

    with open(STATE_FILE) as f:
        state = json.load(f)

    if state["date"] != date.today().isoformat():
        print("State is from a previous day. Skipping.")
        return

    active_ids = fetch_active_task_ids()

    changed = False
    for task in state["tasks"]:
        if task.get("header"):
            continue
        was_done = task["done"]
        task["done"] = task["id"] not in active_ids
        if task["done"] != was_done:
            changed = True

    if not changed:
        print("No changes.")
        return

    text = format_message(state["tasks"])
    for msg in state.get("messages", []):
        update_slack(msg["channel_id"], msg["ts"], text)

    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)

    done_count = sum(1 for t in state["tasks"] if t["done"])
    print(f"Updated: {done_count}/{len(state['tasks'])} done.")


if __name__ == "__main__":
    main()
