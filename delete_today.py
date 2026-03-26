import json
import os
import sys
from datetime import date

import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

SLACK_TOKEN = os.environ["SLACK_TOKEN"]
STATE_FILE = os.path.join(os.path.dirname(__file__), "state.json")


def main():
    if not os.path.exists(STATE_FILE):
        print("No state file found.")
        return

    with open(STATE_FILE) as f:
        state = json.load(f)

    if state["date"] != date.today().isoformat():
        print("No message posted today.")
        return

    for msg in state.get("messages", []):
        resp = requests.post(
            "https://slack.com/api/chat.delete",
            headers={"Authorization": f"Bearer {SLACK_TOKEN}"},
            json={"channel": msg["channel_id"], "ts": msg["ts"]},
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            print(f"Slack error ({msg['channel_id']}): {data.get('error')}", file=sys.stderr)
            sys.exit(1)
        print(f"Deleted message in {msg['channel_id']}.")

    os.remove(STATE_FILE)


if __name__ == "__main__":
    main()
