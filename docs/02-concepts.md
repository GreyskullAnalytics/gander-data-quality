# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Concepts

[Home](../README.md) > [Docs](00-index.md) > Concepts

The vocabulary, in the order you meet it. Most of it comes from TestGen.

## Table group

A set of tables to look after together: one database, one or more schemas, with some tables left out. It is the unit you profile and score. `gander-discover` creates one per database; you can create your own for a subset.

## Profile

A measurement of every column in a table group: how many rows, how many nulls, how many distinct values, lengths, patterns, ranges, the most frequent values. Each profiling run is stored, so you can compare runs.

## Functional data type

What a column *is*, beyond its SQL type: an identifier, a name, a date, an email, a flag, a measure. Gander infers it from the profile and uses it to decide which tests make sense.

## Anomaly

A hygiene problem visible in the profile alone, with no test needed: a text column that is mostly numbers, leading spaces, quoted values, inconsistent casing, non-standard blank values such as `N/A`, potential duplicates, personally identifiable information. There are 32 anomaly types; each belongs to a dimension.

## Test

A statement that should be true of the data, such as "this column has no more than 5% nulls" or "these two tables have the same row count". There are 90 test types (70 column tests, 16 query tests, 4 metadata tests). A test has a threshold, and a result is one of Passed, Failed, Warning, Error or Skipped.

## Test suite

A named set of tests belonging to a table group. Generated tests go into `<table group>_auto`. You can add suites of your own.

## Generated tests

Gander writes tests from the profile, with thresholds taken from today's data. That makes them good at catching **change** and useless at catching a problem that is already there. A generated test passes by construction on the day it is written. Treat early testing scores as a baseline, not a verdict.

## Run

One execution of a suite. It records a result for every test.

## Dimension

The kind of quality a problem hurts: **Accuracy, Completeness, Consistency, Timeliness, Uniqueness, Validity**. Scores are reported for each dimension and for all of them together (`All`).

## Prevalence

How much of a column an issue affects, from 0 to 1, calculated by a formula per issue type and capped at 1.

## Score

A number from 0 to 1 where 1 is clean. There is a profiling score (from anomalies), a testing score (from failed tests) and an overall score (the two multiplied). Every scoring run is kept, so you can see a trend. See [Scoring](06-scoring.md).

## Data source

A database Gander may scan, and how to attach it. A plain MotherDuck database attaches as `md:<name>`; a share needs its URL.

## Flight

A MotherDuck job written in Python. Gander is a set of flights. See [Flights](04-flights/00-index.md).

---
Previous: [Getting started](01-getting-started.md) | Next: [Data model](07-data-model.md)
