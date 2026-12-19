# Discord tech job alerts

Python 3.11+, no packages needed. Run `python alerts.py` for a read-only preview. Sources: [internships](https://github.com/SimplifyJobs/Summer2027-Internships) and [new grad](https://github.com/SimplifyJobs/New-Grad-Positions). Include recognized US locations with positive or unspecified sponsorship. Exclude no-sponsorship, citizenship-required and generic remote listings. Sponsorship is based on feed metadata, not a guarantee. Feed updates may lag. Update FEEDS when internship seasons change.

## Hosted mode

GitHub Actions runs `python3 alerts.py --once` at minutes 07, 22, 37 and 52 each hour, subject to scheduler delays. Configure DISCORD_WEBHOOK_URL for internships and DISCORD_WEBHOOK_NEWGRAD for new grads in Actions secrets. New-grad sends pause until configured. Only public listing IDs are checkpointed on main. Do not run the local watcher alongside Actions. Forks should reset the two state files before first use.

## Local alternative

1. Create a Discord text channel. Edit Channel > Integrations > Webhooks > New Webhook > Copy Webhook URL. Requires Manage Webhooks.
2. Paste the URL alone into a file named `webhook.txt` beside alerts.py. Keep it private; anyone with it can post. Alternatively set DISCORD_WEBHOOK_URL.
3. Double-click `Start alerts.cmd` once. Keep the window open and PC awake. Ctrl+C stops it. Restart after reboot. Do not run two copies.

Each feed's first successful watch check saves current IDs silently. Every 15 minutes the script checks for newly seen active listings and posts one clickable alert per listing. Failed deliveries retry next cycle. Keep *.seen.json between runs; deleting one resets that feed silently. After downtime there may be a backlog. A timeout after Discord accepts a message can cause a duplicate.

Tests: `python -m unittest`.