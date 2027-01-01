# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Sun Model: fact.issue

[Home](../../README.md) > [Docs](../00-index.md) > [Dimensional model ERD](erd.md) > fact.issue

Every profiling anomaly and failed test, with the share of records it affects (`Prevalence`). The quality dimension and the impact dimension are attributes of the issue type. A profiling issue points at the Not applicable test; a testing issue points at its test, and the evidence (measure, message) is the matching `fact.test_result` row. `Detail` is the anomaly's detail text, a documented degenerate-dimension exception.

![Sun Model for fact.issue](sun-issue.png)

Source: [sun-issue.excalidraw](sun-issue.excalidraw).
