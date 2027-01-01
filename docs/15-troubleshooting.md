# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Troubleshooting

[Home](../README.md) > [Docs](00-index.md) > Troubleshooting

## A stage says `TABLE_GROUP_ID is required`

The flight was run on its own with the setting empty. Set it, or run through `gander-run`, which passes it for you.

## `expected exactly one flight named ...`

`gander-run` looks flights up by name. Either a stage flight is missing, or two have the same name. Check with `SELECT flight_id, flight_name FROM MD_LIST_FLIGHTS();`. If you use a different prefix, set `FLIGHT_PREFIX`.

## `gander-run` starts a stage but the setting does not take effect

A per-run override can only change a key the stage flight already defines. Add the key to that flight's configuration (the Blueprint packages do).

## A stage failed in `gander-run`

The log prints the last lines of the stage's output. Open that run in MotherDuck for the whole log. Common causes are a source database the token cannot read, and a table group with no tables left after the exclude patterns.

## A test is `Error` or `Skipped`

Its message says why. Usual reasons: the table or column no longer exists, a parameter is not a number, or a free-text field contains `;`, `--` or `/*`.

## `unknown table group`

The id is not in `core.table_groups`. Ids are exact and case-sensitive.

## Scores barely move

Generated tests are baselined on today's data, so they pass. Add tests that state what should be true, or wait for the data to change. See [Concepts](02-concepts.md).

## Discovery skips a database

The log gives the reason: it could not attach, or it had no tables outside the excluded schemas. For a share, register its URL in `core.data_sources`.

## `schema ... does not exist` in a query test

The test was written for a table in a database that is not the one being attached. Check `database_name` on the definition.

## Nothing happens when I open a notebook

By design. See [Your copy and updates](14-updating.md).

---
Previous: [Your copy and updates](14-updating.md) | Next: [Relationship to TestGen](16-testgen.md)
