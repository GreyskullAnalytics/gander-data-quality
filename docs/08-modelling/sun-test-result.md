# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Sun Model: fact.test_result

[Home](../../README.md) > [Docs](../00-index.md) > [Dimensional model ERD](erd.md) > fact.test_result

The raw outcome of each test, whether it passed or not. Use it for pass rates and for the evidence behind a failed test. `ResultMessage` and `MeasureSql` are documented degenerate-dimension exception. The quality and impact dimension come from the issue type.

![Sun Model for fact.test_result](sun-test-result.png)

Source: [sun-test-result.excalidraw](sun-test-result.excalidraw).
