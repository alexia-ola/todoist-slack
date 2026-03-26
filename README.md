# Todoist → Slack Daily Tasks

Posts your Todoist tasks due today to one or more Slack channels. The message updates automatically as you complete tasks, and strikethroughs completed items.

## What it does

- **`post_tasks.py`** — Posts (or updates) today's tasks to Slack. Run this once in the morning.
- **`update_tasks.py`** — Re-checks Todoist and updates the Slack message to reflect completed tasks. Run this on a schedule (e.g. every 15 minutes).
- **`delete_today.py`** — Deletes today's message from Slack and clears local state.

## Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd todoist-slack
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Get your API tokens

**Todoist token:**
1. Go to [Todoist Settings → Integrations → Developer](https://app.todoist.com/app/settings/integrations/developer)
2. Copy your **API token**

**Slack bot token:**
1. Go to [api.slack.com/apps](https://api.slack.com/apps) and click **Create New App → From scratch**
2. Name it (e.g. "Daily Tasks") and pick your workspace
3. Under **OAuth & Permissions**, add these **Bot Token Scopes**:
   - `chat:write`
   - `chat:write.public` (to post to channels the bot hasn't joined)
   - `channels:read` (to look up channel IDs, optional)
4. Click **Install to Workspace** and copy the **Bot User OAuth Token** (`xoxb-...`)

**Slack channel IDs:**
- Open Slack in a browser, navigate to the channel, and copy the ID from the URL: `https://app.slack.com/client/TXXXXXXXX/CXXXXXXXXX` — the `C...` part is the channel ID
- You can post to multiple channels by comma-separating the IDs

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your values:

```
TODOIST_TOKEN=your_todoist_api_token
SLACK_TOKEN=xoxb-your-slack-bot-token
SLACK_CHANNEL_IDS=C0000000000,C1111111111
```

### 4. Run it

```bash
# Post today's tasks (run once in the morning)
python post_tasks.py

# Update the message as you complete tasks
python update_tasks.py

# Delete today's message
python delete_today.py
```

### 5. Automate with cron (optional)

Example crontab to post at 8am and update every 15 minutes:

```cron
0 8 * * 1-5  cd /path/to/todoist-slack && venv/bin/python post_tasks.py
*/15 * * * * cd /path/to/todoist-slack && venv/bin/python update_tasks.py
```

On Windows, use Task Scheduler instead.
