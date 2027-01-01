# Setting up Gander (instructions for an AI agent)

Gander is a data quality tool that runs inside MotherDuck. Someone has asked you to set it up in their copy of this repository. Read [docs/01-getting-started.md](docs/01-getting-started.md) for the detail; this file is the order of work and the rules.

## Rules

- Never put a MotherDuck token or a webhook URL in a file, a log, a commit or a message. They live in environment variables or GitHub secrets, which the person sets themselves. Tell them how and wait.
- Ask before: running `deploy` or `run` (they create things and use compute), sharing or granting anything in MotherDuck, committing, pushing, and running `reset` (it permanently deletes all results).
- One Gander per MotherDuck account. A second deploy from the same account, even with another database name, takes over the first one's Flights and Dive.
- The Gander database holds sample values from the scanned data. Tell the person before you share it ([Security and privacy](docs/13-security.md)).

## 1. Choose the path (ask if unclear)

- **Team** (recommended): a MotherDuck service account owns everything and GitHub Actions deploys.
- **On their own**: they deploy from their machine into their own account.

## 2. Ask for what you cannot find out

- Which databases to scan: names or patterns such as `sales_*`.
- Who else should see the results: a MotherDuck role, `organization`, or nobody.
- When to test each day (UTC), and how often to re-profile: weekly, monthly, a cron or never.
- Whether to post failures to Slack, Teams or both ([Alerts](docs/20-alerts.md)).

## 3. Install and sign in

```bash
pip install duckdb pyyaml tzdata
```

Python 3.10 or later. The person sets `MOTHERDUCK_TOKEN` in the environment. Without it, each command opens a browser sign-in that gives up after a minute, so warn them first.

Check which account you are in before going further, and confirm it is the intended one:

```bash
python -c "import duckdb; print(duckdb.connect('md:').execute('SELECT current_user').fetchone()[0])"
```

## 4. Write `gander.yml`

```bash
python setup/gander.py init --database gander --scan "sales_*" --daily 06:15 --reprofile "30 4 * * 1" --share-with ""
```

`init` lists the databases the account can see and records the share URL of each shared one it will scan. Pass every option so it does not wait for input: give `--reprofile` as a cron (the one above is Mondays at 04:30) or `never`, and `""` for `--share-with` if nobody else should see the results. Use `--force` to overwrite an existing `gander.yml`. Every setting is explained in [`gander.example.yml`](gander.example.yml). Show the person the file.

## 5a. Team: deploy from GitHub

1. Their repository must be private. They add the service account's token as the secret `MOTHERDUCK_TOKEN` (and `SLACK_WEBHOOK_URL` / `TEAMS_WEBHOOK_URL` for alerts).
2. The service account needs read access to every database in `scan`. Run `init` with its token, so the share URLs are the ones it sees.
3. When they agree: `git add -f gander.yml` (it is git-ignored), commit and push to `main`.
4. Run **Actions > deploy > Run workflow** with the box ticked to run the pipeline.

## 5b. On their own

```bash
python setup/gander.py deploy
python setup/gander.py run
```

Both are safe to repeat.

## 6. Check it worked

`run` ends with `Done.` Then query `<database>.report.column_score`, which should have rows, and ask the person to open the Dive **Gander: data quality scores**. No rows usually means `scan` matched nothing: `deploy` warns about that.

If something fails, check [docs/15-troubleshooting.md](docs/15-troubleshooting.md) before changing anything.
