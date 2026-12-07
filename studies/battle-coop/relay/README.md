# jawn-relay v2 — the rejoin-grace relay (deployed 2026-07-23)

## Two relays since 2026-12-07 (read this first)

On 2026-11-17 a JawnRPG session replaced the shared binary `/opt/jawn-relay/relay` with JawnRPG's own relay
(`C:\gd\JawnRPG\infra\relay\main.go`; this v2 build survives beside it as `relay.prev` / `relay.orig`). Its
rules break FF9's bridge: one leg ending ends BOTH, and a reconnecting guest is refused with HTTP 409 "full" while
a dead leg holds the seat, up to its 45 s pong wait. The first FF9 two-PC session after the swap (2026-12-06) lost
its link every few seconds and was locked out for 45 s.

So FF9 now has its own instance of THIS relay, and JawnRPG keeps its own:

| | FF9 (this source) | JawnRPG |
|---|---|---|
| process | `ff9-relay.service` (this folder's unit file), `User=jawn` | `jawn-relay.service` |
| binary | `/opt/ff9-relay/relay -addr 127.0.0.1:7778`, built from this `main.go` | `/opt/jawn-relay/relay` on `127.0.0.1:7777` |
| reached by | `wss://relay.jawnston.com/sess/ff9-*` (Caddy `path_regexp (?i)^/sess/ff9-`) | every other path |

No client changed: the kit's bridge and the game still dial `wss://relay.jawnston.com`; every FF9 code is
`ff9-` + 8 (and the harness duo's `ff9-DUO...`), and JawnRPG's codes are six letters, so the two never meet.
Verified live 2026-12-07: an `ff9-` guest upgraded on 7778, a six-letter guest got JawnRPG's 404, and
`smoke_test.py` (now on an `ff9-` code) ALL PASS through Caddy.

**Redeploy FF9's relay:**

```
scp studies/battle-coop/relay/main.go mygame:/opt/ff9-relay/main.go      # LF line endings: strip CRs first
ssh mygame "cd /opt/ff9-relay && /snap/bin/go build -o relay.new . && mv relay.new relay && chown jawn:jawn relay && systemctl restart ff9-relay"
py studies/battle-coop/relay/smoke_test.py
```

**Undo the split:** `ssh mygame "cp -p /etc/caddy/Caddyfile.bak.20261207-001414 /etc/caddy/Caddyfile && systemctl reload caddy && systemctl disable --now ff9-relay"`
(FF9 then reaches JawnRPG's relay again, with the faults above).

The sections below describe v2 as first deployed on 2026-07-23, when it ran as `jawn-relay` on 7777; its
recipe there is historical.

The co-op relay server (`wss://relay.jawnston.com` → Caddy TLS → this process on
`127.0.0.1:7777` until 2026-11-17; on `127.0.0.1:7778` as `ff9-relay` since 2026-12-07). **Until 2026-11-17 the live source of truth was `/opt/jawn-relay/main.go` on the
server** (ssh alias `mygame`, systemd unit `jawn-relay.service`); this directory
keeps a byte-identical copy + the live smoke test for provenance.

## What v2 changed (vs the May-13 v1)

v1 killed BOTH legs and deleted the session the moment EITHER leg errored — the
amplifier that turned every one-machine wobble into a two-sided despawn/re-pair
(the 2026-07-23 flaky session: 6 drops in ~110s, each a single-leg `close 1006`
EOF that took the healthy partner down with it). v2:

- **Park, don't kill**: an ABNORMAL drop parks that role's slot; the survivor
  keeps its connection (frames to the absent partner are dropped — the wire is
  latest-state ~30Hz, loss self-heals). The dropped role rejoins with the same
  code within a 60s grace; the session resumes.
- **Replace stale occupants**: a fast redial that finds its old half-open conn
  still in the slot replaces it (old conn closed; its handler retires via
  pointer-identity guards).
- **Clean quit still ends the session immediately**: a WS close 1000/1001 tears
  down at once (smoke-proven 0.05s) — only abnormal drops park.
- **Idle reaper**: 90s read deadline (the wire is never quiet when healthy) so a
  silently-dead pair can't leak conns/goroutines forever.
- **Hardening from the pre-deploy adversarial review**: per-leg write mutex (the
  gorilla one-writer contract across a fast-reconnect overlap), gc re-validation
  before teardown (rejoin-vs-expiry race), pair-timeout re-check (timer-vs-pair
  select race).

## Deploy recipe

```
ssh mygame "cd /opt/jawn-relay && ts=$(date +%Y%m%d-%H%M%S) && cp main.go main.go.bak.$ts && cp relay relay.bak.$ts"
scp studies/battle-coop/relay/main.go mygame:/opt/jawn-relay/main.go
ssh mygame "cd /opt/jawn-relay && /snap/bin/go build -o relay.new . && mv relay.new relay && systemctl restart jawn-relay"
py studies/battle-coop/relay/smoke_test.py   # live acceptance: pair / abnormal-kill survive / rejoin / clean-quit
```

v1 backups on the server: `main.go.v1.20260723-212040` / `relay.v1.20260723-212040`.

## Smoke test

`smoke_test.py` is a self-contained WS client (TLS + handshake + masked frames,
no kit imports) that runs the four-scenario acceptance against the LIVE endpoint.
Both post-deploy runs: ALL PASS (2026-07-23).
