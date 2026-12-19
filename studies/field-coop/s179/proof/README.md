# The s179 offline proof

The three netsync selftests (world walk, seat bracket, guest menu) and the GM1 bench, compiled and run OFF the game, over the
live clone `C:\gd\FFIX\Memoria\Assembly-CSharp` as it is now. It is how every s179 step proves its rows and mutants before the
in-game harness ever sees the DLL. It never constructs the netsync HOST role (`NetSyncSocket(true, ...)`) and never listens.

## Run it

```
py studies/field-coop/s179/proof/build.py <scratch dir>          # the three proof lines
py studies/field-coop/s179/proof/build.py <scratch dir> gm1      # ... plus the GM1 bench
py studies/field-coop/s179/proof/build.py <scratch dir> rows     # ... plus every failing row by name
```

`<scratch dir>` is a build folder OUTSIDE the repo (a temp folder). It needs csc.exe from the VS 18 Build Tools and reads
`Memoria.Prime.dll` from the clone's `Output\` (the install's copy only as a read-only fallback). A green run ends
`failures=0`; each proof line prints its exact row and mutant counts.

The baseline on the new base (Memoria v2026.11.09 + the stack through s178, before any s179 edit):

```
world walk selftest: OK (534 rows, 198 mutants)
seat bracket selftest: OK (19 rows, 7 mutants caught)
guest menu selftest: OK (420 rows, 249 mutants caught)
gm1 bench apply +a: OK / apply a->b: OK / over-stones trips TW1: OK
failures=0
```

After each s179 step (the step's own rows and mutants are listed in its report):

| Step | world walk | seat bracket | guest menu |
|---|---|---|---|
| baseline (s178) | 534 / 198 | 19 / 7 | 420 / 249 |
| W1b (codecs) | 534 / 198 | 19 / 7 | 430 / 252 |
| W1c (type-8 lane) | 534 / 198 | 19 / 7 | 436 / 255 |
| W1d-W1f (seam, gates, apply) | 534 / 198 | 19 / 7 | 465 / 273 |
| W1g (ledger, intake, section 13, drain) | 534 / 198 | 19 / 7 | 476 / 281 |
| W1k (BuildSeatMember extract, byte-neutral) | 534 / 198 | 19 / 7 | 476 / 281 |
| W1h-W1i (guest ring owner, member data check) | 534 / 198 | 19 / 7 | 485 / 288 |
| W1j+W1l (press bracket; answer reader, hold, re-seat) | 534 / 198 | 19 / 7 | 503 / 301 |
| W1m+W1n (host line, redraw hook; harness levers, release, keys) | 534 / 198 | 19 / 7 | 508 / 303 |
| review fixes (ledger gap skip + fresh adopt, CAS-chain check, checked rollback, late answer, section-12 wait, refusal buzz, bench ring release) | 534 / 198 | 19 / 7 | 516 / 313 |
| review round 2 (press refused while a re-seat waits, host-epoch void keeps the late window, the late-APPLIED line) | 534 / 198 | 19 / 7 | 519 / 316 |
| GM1-CUT fix (the close line parks a live support-ability line: G-33's order line-then-close) | 534 / 198 | 19 / 7 | 520 / 319 |

W1j edits Global/AbilityUI.cs, which the proof does not compile: the press rows drive the handler's SHAPE instead (`PressThrough` in
NetSyncGuestMenu.cs: HEAD where the census hook stood, the stock write path as a stand-in, TAIL at the end of the activeSelf block), and
the four AbilityUI hunks are checked by the engine compile.

W1k moved code the proof does not compile (NetSyncDiorama.cs), so its neutrality has its own check: a line-by-line
comparison of `BuildSeatMembers` / `BuildSeatMember` against the s178 snapshot of the clone (only the intended edits, every moved
line the old one dedented by four spaces):

```
py studies/field-coop/s179/proof/w1k_neutral.py <s178 snapshot of Assembly-CSharp>
```

## How it works

- `src.txt`: the three selftest files, compiled WHOLE, copied from the clone at build time.
- `real.txt`: small leaf files (enums, plain data) compiled whole, copied from the clone at build time.
- `gen_stubs.py`: for every other class they touch, extracts ONLY the members the compiler asks for, byte for byte from the
  clone, into `stubs/gen_*.cs`, compiling to a fixpoint. `wanted.json` is the remembered member list (it only speeds the
  fixpoint up); `shell.json` names classes whose members come in as signatures with throwing bodies (live sockets, Unity);
  `types.json` names whole types copied verbatim; `placeholders.json` lists empty placeholder types.
- `stubs/*.cs` (hand): the minimum Unity/game surface (`game.cs`, `manual_game.cs`) and the GM1 bench's empty-feature
  `SupportingAbilityFeature` (`manual_gm1.cs`: no NCalc, so forced, banished and hidden sets are NOT exercised offline).
- `check_stubs.py`: refuses a build whose copies or extractions drifted from the clone, or whose hand constants
  (EventInput, AbilityUI.AbilityType, FF9Define) differ from it.
- `main.cs`: the driver; `gm1bench.cs`: the GM1 bench (decision 27's apply on a bench PLAYER through the clone's own
  `FF9Abil_SetEnableSA` / `FF9Play_Update` / `CalculateGemsPlayer`, with seeded tables and no ff9abil static ctor).

No clone source and no binary is kept here: everything copied or extracted lands in the scratch dir only.
