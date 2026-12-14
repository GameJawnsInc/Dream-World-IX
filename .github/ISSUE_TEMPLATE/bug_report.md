---
name: Bug report
about: Something the toolkit did wrong — a crash, a wrong output, or a field that misbehaves in-game
title: "[bug] "
labels: bug
---

> Dream World IX is a fan-made authoring toolkit. Its published package contains no Final Fantasy IX
> game data. Please do not paste FF9 game bytes (decompiled scripts, `.eb`/`.mes`/`.bgx`/`.bgi`
> contents) into an issue; describe the problem instead. See [PROVENANCE](../../ff9mapkit/docs/PROVENANCE.md).

### What happened

A clear description of the bug.

### What you expected

What you thought should happen instead.

### What you did

In the Workspace: the tab you were on, the buttons you clicked, and the dialog choices, in order.

If you used the command line, the exact command (copy/paste, including flags):

```
ff9mapkit ...
```

### Setup & health

In the Workspace, open **Settings** (the sliders icon) ▸ **Setup & health…** and attach a screenshot.
It shows your game install, the templates, and the Memoria engine.

If you use the command line, paste the output of `ff9mapkit doctor` instead:

```
(paste here)
```

### Field

- **Field id** (the `--id`, or the real field you forked):
- **Novel or forked?** novel (from-scratch / BG-borrow) **or** forked. If forked, which mode
  (`--editable` / `--native` / `--verbatim`), if you know it.

### Environment

- **OS:** (e.g. Windows 11)
- **Dream World IX version:** Workspace: **Settings** ▸ **About Dream World IX**. Command line:
  `ff9mapkit --version`.

### Screen capture (for in-game / visual bugs)

If the bug is visual or positional — wrong placement, off-mesh content, a misaligned camera, a
black screen — a few seconds of screen capture is the single most useful thing you can attach. The
toolkit can't see the running game, so a clip is often the difference between a guess and a fix.

### Anything else

Logs (`Memoria.log`), a minimal `field.toml`, or other context.
