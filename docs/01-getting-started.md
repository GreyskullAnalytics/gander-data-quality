# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Getting started

[Home](../README.md) > [Docs](00-index.md) > Getting started

From nothing to a first score. About fifteen minutes, most of it waiting.

The recommended setup runs from GitHub Actions as a MotherDuck **service account**, so the database, flights and Dive belong to the team rather than to one person. To try Gander on your own first, use [Run it locally](#run-it-locally).

**Run one Gander per MotherDuck account.** Flights and the Dive are found by name, so a second deploy from the same account, even with another database name, takes over the first one's.

## Let an AI agent set it up

If you work with a coding agent (Claude Code, Codex, Cursor and so on), point it at [`AGENTS.md`](../AGENTS.md) in your copy of the repository. It is a short runbook: what to ask you, the commands to run and what to check afterwards. It tells the agent never to handle your token or webhook URLs, and to ask before it deploys, shares, pushes or deletes anything. You still add the secrets yourself.

## Deploy with a service account (recommended)

### 1. Create the service account

In MotherDuck, create a service account and copy a read/write token for it. Then share every database you want scanned with it: it can only scan what it can read.

### 2. Get your own copy

On this repository's GitHub page choose **Use this template**, then **Create a new repository**. Make it **private**. Add the token under **Settings > Secrets and variables > Actions** as a secret called `MOTHERDUCK_TOKEN`.

### 3. Say what to scan, and who sees the results

Write `gander.yml` in one of two ways:

- Copy [`gander.example.yml`](../gander.example.yml) to `gander.yml` and edit it. Databases shared with the service account also need their share URL under `sources`.
- Or clone your copy, set `MOTHERDUCK_TOKEN` to the service account's token and run `pip install duckdb pyyaml tzdata` then `python setup/gander.py init`. It lists what the account can see and fills in the share URLs.

**Set `share_with`**, to a MotherDuck role name or to `organization`. Without it only the service account can open the results. Read [what Gander stores](13-security.md) first: the database holds sample values from your data.

To be told about new failures in Slack or Teams, set `alerts` too: see [Alerts](20-alerts.md).

### 4. Commit and push

```bash
git add -f gander.yml          # it is git-ignored by default, hence -f
git commit -m "Gander settings"
git push origin main
```

The [deploy workflow](../.github/workflows/deploy.yml) creates the `gander` database, the flights, the share, the Dive and the model guide. It runs again on every push to `main`, which is also how you change settings.

### 5. Run it the first time

In your repository open **Actions > deploy > Run workflow**, tick **Also run the whole pipeline once** and run it. After that the schedules in `gander.yml` take over.

## Run it locally

Everything belongs to your own account. No GitHub Actions needed.

You need a MotherDuck read/write token ([create one in MotherDuck settings](https://app.motherduck.com/settings/tokens)), Python 3.10 or later, and `pip install duckdb pyyaml tzdata`.

```bash
git clone https://github.com/<you>/<your-repository>.git && cd <your-repository>
export MOTHERDUCK_TOKEN=...          # PowerShell: $env:MOTHERDUCK_TOKEN = "..."
python setup/gander.py init          # asks what to scan and who sees the results; writes gander.yml
python setup/gander.py deploy        # database, flights, Dive and guide (safe to repeat)
python setup/gander.py run           # load templates, discover, profile, test, score, build the model
```

The Dive and guide are private to you unless you set `share_with`. See [Your copy and updates](14-updating.md) for forking, releases and updating.

## Who can see the results

| `share_with` | What `deploy` does |
| --- | --- |
| empty | Nothing. Only the account that deploys can see the results |
| a role name | Makes a read-only share of the database (`gander_share`), grants it and the Dive to that role |
| `organization` | The same, for everyone in your MotherDuck organisation |
| `none` | Withdraws the grants on the share and the Dive, including any you gave to people by name |

Deleting the line does not unshare: use `none`. `share_with` covers the guide too. To open only the guide to your organisation, use `guide_access`, applied when the guide is first created. A change to a share can take a few minutes to reach others.

## Start again

```bash
python setup/gander.py reset      # asks you to type the database name
```

This deletes the Gander database, its share and the `gander-*` flights. Nothing else is touched. Then `deploy` and `run` rebuild it.

Want pull-request previews of the flights? See [Deployment with Blueprints](09-deployment.md); it is optional.

## Read the result

```sql
SELECT table_group_id, dq_dimension, round(profiling_score, 4) AS profiling,
       round(testing_score, 4) AS testing, round(overall_score, 4) AS overall
FROM gander.core.dq_scores_latest
WHERE scope = 'group'
ORDER BY table_group_id, dq_dimension != 'All', dq_dimension;
```

Then look at what dragged a score down:

```sql
SELECT table_name, column_name, issue_name, round(prevalence, 4) AS prevalence
FROM gander.core.dq_issue_prevalence_latest
ORDER BY prevalence DESC
LIMIT 20;
```

How to read these numbers is in [Scoring](06-scoring.md).

## Next

[Scheduling](10-scheduling.md) to run it daily, and [Multiple databases](11-multi-database.md) to widen the scan.

---
Previous: [Docs index](00-index.md) | Next: [Concepts](02-concepts.md)
