# Contributing

Bug reports, ideas and pull requests are welcome.

## Layout

- `setup/gander.py` is `init`, `deploy`, `run` and `reset`.
- `flights/gander-*/src/flight.py` are the flights, one marimo notebook each.
- `flights/gander-model/dbt/` is the reporting model.
- `dive/gander-scores.tsx` is the Dive, a single React file.

## Run the tests

None of these need a MotherDuck account. Use a virtual environment, activated, so the model tests can find `dbt`. The runner tests do nothing unless `TESTGEN_DIR` points at the `template` folder of a TestGen clone.

```bash
pip install -r flights/gander-model/src/requirements.txt pyyaml tzdata
python setup/test_gander.py
python flights/gander-model/tests/run_tests.py
python flights/gander-metadata-loader/tests/run_tests.py
python flights/gander-runner/tests/run_tests.py
```

## Changing the model

The dbt project is embedded in the flight. After editing `flights/gander-model/dbt/`, run `python flights/gander-model/build_flight.py` and commit the result. CI fails if you forget.

## Changing the Dive

The Dive only reads the `report`, `dim` and `fact` schemas. [dive/demo](dive/demo/README.md) runs it in a browser against made-up data and takes the screenshots.
