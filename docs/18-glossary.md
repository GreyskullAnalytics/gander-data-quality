# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Glossary

[Home](../README.md) > [Docs](00-index.md) > Glossary

**Anomaly.** A hygiene problem found by looking at a profile. See [Concepts](02-concepts.md).

**Blueprint.** MotherDuck's way of deploying flights and other resources from GitHub. See [Deployment](09-deployment.md).

**CAT test.** A test measured in one pass over a table, batched with others. The runner scans a table once for all of them.

**Critical data element.** A column you have said matters most. List it in `core.critical_data_elements` (see [Data model](07-data-model.md)) and the Dive's "Critical columns only" toggle scores just those columns.

**Data source.** A database Gander may scan, with the URL to attach it. `core.data_sources`.

**Dimension.** The kind of quality an issue affects: Accuracy, Completeness, Consistency, Timeliness, Uniqueness or Validity.

**Dive.** A MotherDuck dashboard. Gander's is described in [The Dive](19-dive.md).

**Flight.** A Python job that runs on MotherDuck.

**Functional data type.** What a column represents (an identifier, a date, an email), inferred from its profile.

**Gander.** A look. See [the name](17-name.md).

**Generated test.** A test Gander writes from a profile, with thresholds taken from current data.

**Metadata test.** A test over a table's structure rather than its rows.

**Prevalence.** The share of a column affected by an issue, from 0 to 1.

**Profile.** The measurements of every column in a table group.

**Query test.** A test run from its own SQL query, such as duplicates or a comparison between tables.

**Run.** One execution of a suite of tests.

**Score.** A number from 0 to 1, where 1 is clean. See [Scoring](06-scoring.md).

**Suite.** A named set of tests for a table group.

**Table group.** A database and schemas to profile, test and score together.

**TestGen.** DataKitchen's open source data quality tool, which Gander reimagines. See [TestGen](16-testgen.md).

---
Previous: [The name](17-name.md) | Next: [The Dive](19-dive.md)
