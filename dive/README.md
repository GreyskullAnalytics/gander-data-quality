# Gander Dive

`gander-scores.tsx` is the source of the MotherDuck Dive "Gander: data quality scores"
(save it in your own MotherDuck account).

- Reads only the model schemas built by the `gander-model` flight: `report.column_score`, `dim.*` and `fact.*`. It never reads `core`. Run `gander-reprofile` (or `python setup/gander.py run`) before first use; it builds the model as its last stage.
- Read-only. Dives cannot write, and this one starts nothing. Runs come from the schedules, `python setup/gander.py run`, or the `gander-run` flight in MotherDuck; the last stage of every run rebuilds the model this Dive reads.
- Personal to the owner until a share is created (`REQUIRED_DATABASES` is `md:gander`).
- Deploy changes with the MotherDuck MCP (`update_dive` or `edit_dive_content`), not a file sync. This file is a copy for source control.
- The version string `GANDER_VERSION` is hand-edited and must match `/VERSION`.
- Style: MotherDuck website (paper background, ink 2px outlines, uppercase mono labels), mobile responsive, sticky header.
