# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Sun Model: fact.column_profile

[Home](../../README.md) > [Docs](../00-index.md) > [Dimensional model ERD](erd.md) > fact.column_profile

How many records each column had when it was profiled, with its value, null and distinct counts, average length, and (masked for PII) min, max and most frequent values. It is the denominator of every score, and it gives columns with no issues a row, so they count as clean. `MinValue`, `MaxValue` and `FrequentValues` are documented degenerate-dimension exceptions.

![Sun Model for fact.column_profile](sun-column-profile.png)

Source: [sun-column-profile.excalidraw](sun-column-profile.excalidraw).
