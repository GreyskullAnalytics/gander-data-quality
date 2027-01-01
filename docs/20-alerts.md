# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Alerts

[Home](../README.md) > [Docs](00-index.md) > Alerts

Gander can post to Slack, Microsoft Teams or both when a run finds something new. Alerts are off until you turn them on.

## What is sent, and when

A message is sent after `gander-run` or `gander-reprofile` when either:

- a test **newly** fails or cannot run: it did not in that suite's run before. A test that stays failing is not repeated.
- a stage of the run failed.

It names the database, table, column and test, up to ten of them, with a link to the Dive. It holds no measures or data values. Warnings are not sent. The first run after you install Gander reports everything that fails, because all of it is new.

## Turn it on

**1. Make a webhook.**

- **Slack:** create an [Incoming Webhook](https://api.slack.com/messaging/webhooks) for the channel and copy its URL.
- **Teams:** on the channel, choose **... > Workflows**, pick **Send webhook alerts to a channel**, save, and copy the URL ([Microsoft's steps](https://learn.microsoft.com/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook)).

**2. Give Gander the URL.** Treat it like a password: anyone who has it can post to the channel. Never put it in `gander.yml`.

- **GitHub Actions:** add a repository secret called `SLACK_WEBHOOK_URL` or `TEAMS_WEBHOOK_URL` (**Settings > Secrets and variables > Actions**).
- **From your machine:** set an environment variable of the same name before `deploy`.

**3. Name the channel in `gander.yml`** and deploy:

```yaml
alerts: slack            # or teams, or [slack, teams]
```

`deploy` stores each URL in a MotherDuck secret (`<database>_alerts_slack` or `<database>_alerts_teams`) owned by the account that deploys, and attaches it to the two run flights.

## Check it works

Run the **deploy** workflow with **Post a test message to the alert channels** ticked, or run `python setup/gander.py run --test-alert`. It posts a short message and changes nothing else.

## Turn it off

Remove the `alerts` line and deploy. The secret stays; drop it with `DROP SECRET gander_alerts_slack;` if you no longer want it. `reset` does not remove it.

## If nothing arrives

- Nothing is sent when nothing is new. The flight log says `alert sent to ...` when it posts.
- If a post is refused, the run is marked failed and its log says `alert to ... failed` with the HTTP status.

---
Previous: [Dive](19-dive.md)
