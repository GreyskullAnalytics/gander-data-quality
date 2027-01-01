# Gander Dive

`gander-scores.tsx` is the source of the MotherDuck Dive "Gander: data quality scores"
(save it in your own MotherDuck account).

- Reads only the model schemas built by the `gander-model` flight: `report`, `dim` and `fact`. It never reads `core`. Run `python setup/gander.py run` before first use; it builds the model as its last stage.
- Read-only. Dives cannot write, and this one starts nothing. Runs come from the schedules, `python setup/gander.py run`, or the `gander-run` flight in MotherDuck; the last stage of every run rebuilds the model this Dive reads.
- Personal to the owner until a share is created (`REQUIRED_DATABASES` is `md:gander`).
- `python setup/gander.py deploy` publishes this file to your account, replacing the Dive's content. To keep your own changes, edit this file, or save the Dive under another title in MotherDuck.
- The version string `GANDER_VERSION` is hand-edited and must match `/VERSION`.
- Style: MotherDuck website (paper background, ink 2px outlines, uppercase mono labels), mobile responsive, sticky header.
