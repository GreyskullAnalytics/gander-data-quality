# Dive demo

Runs the Dive in a local browser against made-up data. It is how the screenshots in `docs/images/dive` are made. Needs Node 20+, dbt-duckdb and Chrome or Edge.

```
python make_demo_data.py gander.duckdb      # a month of invented core and meta tables
GANDER_LOCAL_DB=gander.duckdb dbt build --project-dir ../../flights/gander-model/dbt --profiles-dir ../../flights/gander-model/dbt --target local
npm install && npm run build                # the Dive plus a shim that reads the local file
node shoot.mjs gander.duckdb ../../docs/images/dive
```

The database file must be named `gander.duckdb`, because the model's views refer to the database by that name.
