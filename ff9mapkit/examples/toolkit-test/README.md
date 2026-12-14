# toolkit-test — an internal fixture, not a runnable example

This folder is kept for the kit's own maintenance, not for you to build or deploy. `testroom.field.toml` was
the first net-new field the toolkit ever produced (it proved, early on, that the kit's output loads in
Memoria), and today it is one of the files the field-schema harvest (`ff9mapkit/_regen_fieldschema.py`)
reads: that script stages a buildable temporary copy from tracked repo art (`art/hut/`), because this folder
on its own is missing its camera (`camera-ref.bgx`) and art — so building it here fails. `revert.py` undoes
a one-off in-game test from that era against backups that exist only on the original developer's machine;
do not run it. For a field to build, deploy and play, start with [`SHOWCASE/`](../SHOWCASE) — or
**Field ▸ New Field…** in the Workspace.
