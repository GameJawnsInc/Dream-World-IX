"""Is the page's player the same picture as play.py's? python3 pagetest.py [scale]

Draws the same moments with both, the page's in a headless browser (Playwright for node), and says how far apart they are: the
page's pictures are squeezed (WebP) and a little smaller than the field's, so a small even difference is right; a layer in a wrong
place, with a wrong light or a wrong picture of a film is not, and shows as a patch in out/pagetest.png."""
from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
from PIL import Image

import layout as L
import play
import spots

DST = L.OUT / "page"
SHOTS = [dict(col=214, T=-60, tick=0, night=0, face=0), dict(col=664, T=-30, tick=97, night=0, face=204), dict(col=905, T=120, tick=211, night=1, face=52),
         dict(col=1190, T=-60, tick=333, night=0, face=128), dict(col=1383, T=-60, tick=1172, night=0, face=0), dict(col=1602, T=10, tick=640, night=1, face=128),
         dict(col=1880, T=60, tick=2024, night=0, face=160), dict(col=2100, T=-150, tick=77, night=1, face=164), dict(col=2110, T=-150, tick=500, night=0, face=52, shut=2)]
NODE = """
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
const [, , root, harness, job, out] = process.argv, shots = JSON.parse(fs.readFileSync(job));
const kind = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.mp3': 'audio/mpeg' };
const server = http.createServer((q, r) => {
  const name = q.url === '/' ? harness : path.join(root, path.basename(q.url.split('?')[0]));
  fs.readFile(name, (e, d) => { r.writeHead(e ? 404 : 200, { 'content-type': kind[path.extname(name)] || 'text/plain' }); r.end(d); });
}).listen(0, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 760 } });
  p.on('console', m => console.log('page:', m.text())); p.on('pageerror', e => console.log('page error:', e.message));
  await p.goto(`http://127.0.0.1:${server.address().port}/`);
  if (!await p.evaluate(() => counterpane.ready)) await p.waitForFunction(() => counterpane.ready, null, { timeout: 90000 });
  for (const [i, s] of shots.entries()) {
    const url = await p.evaluate(s => { counterpane.still(s); return document.querySelector('canvas').toDataURL('image/png'); }, s);
    fs.writeFileSync(`${out}/pagetest_${i}.png`, Buffer.from(url.split(',')[1], 'base64'));
  }
  await b.close(); server.close();
});
"""


def folk(night):
    """Whoever is there that night, as the page's player takes them."""
    return [dict(doll=play.WHO[w], x=spots.ground(c, T)[0], z=spots.ground(c, T)[1], face=a) for _, w, c, T, a, when, _ in spots.PEOPLE if when in (None, night)]


def stills(jobs):
    """The page's player draws ``jobs`` (what its ``still`` takes) in a headless browser: pictures."""
    (L.OUT / "pagetest.json").write_text(json.dumps(jobs))
    (L.OUT / "pagetest.js").write_text(NODE)
    subprocess.run(["node", str(L.OUT / "pagetest.js"), str(DST), str(DST / "index.html"), str(L.OUT / "pagetest.json"), str(L.OUT)], check=True)
    return [Image.open(L.OUT / f"pagetest_{i}.png") for i in range(len(jobs))]


def main():
    scale = float(sys.argv[1]) if len(sys.argv) > 1 else 1280 / L.WINDOW[0]
    f = play.Field(scale)
    size = [round(L.WINDOW[0] * scale), round(L.WINDOW[1] * scale)]
    jobs, want = [], []
    for s in SHOTS:
        x, z = spots.ground(s["col"], s["T"])
        left, top = f.view(x, float(L.height(x, z)), z)
        shut = s.get("shut", 3 if s["night"] else 0)
        jobs.append(dict(tick=s["tick"], left=left, top=top, asleep=bool(s["night"]), shut=shut, size=size, people=folk(s["night"]) + [dict(doll="dreamer", x=x, z=z, face=s["face"])]))
        want.append(play.eight(f.draw(left, top, s["tick"], s["night"], play.people(f, s["night"], (x, z), s["face"]), shut=shut)))
    rows = []
    for s, w, g in zip(SHOTS, want, stills(jobs)):
        g = np.asarray(g.convert("RGB")).astype(np.float32)
        h, v = min(g.shape[0], w.shape[0]), min(g.shape[1], w.shape[1])
        g, w = g[:h, :v], w[:h, :v].astype(np.float32)
        d = np.abs(g - w).mean(-1) / 255
        k = 8
        q = np.abs((g - w)[:h // k * k, :v // k * k].reshape(h // k, k, v // k, k, 3).mean((1, 3))).mean(-1) / 255       # what is left when fine texture is averaged away
        r, c = np.unravel_index(q.argmax(), q.shape)
        print(f"col {s['col']:5d} night {s['night']} tick {s['tick']:4d}: {d.mean():.4f} on average; in blocks of {k}: {q.mean():.4f}, the worst {q.max():.3f} at {c * k},{r * k}; {(q > .06).mean():.2%} of the blocks over 0.06")
        rows.append(np.hstack([w, g, np.repeat(np.clip(np.abs(g - w).mean(-1, keepdims=True) * 4, 0, 255), 3, 2)])[::2, ::2])
    Image.fromarray(np.vstack(rows).astype(np.uint8)).save(L.OUT / "pagetest.png")


if __name__ == "__main__":
    main()
