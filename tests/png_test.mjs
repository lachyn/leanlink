// node tests/png_test.mjs [picture.png]: quantizer + filter + PNG encoder of tools/webui/leanlink.js,
// decoded and un-filtered independently with Python zlib (tests/png_helper.py).
import fs from "fs"; import vm from "vm"; import os from "os"; import path from "path"; import { execFileSync } from "child_process";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const src = fs.readFileSync(root + "/tools/webui/leanlink.js", "utf8");
const code = src.slice(src.indexOf("/* LL_PNG_BEGIN"), src.indexOf("/* LL_PNG_END */"));
const ctx = { Response, Blob, CompressionStream, Uint8Array, Uint32Array, DataView, Map, Math };
vm.createContext(ctx); vm.runInContext(code, ctx);
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "pngtest-"));
const helper = (...a) => execFileSync("python3", ["-I", root + "/tests/png_helper.py", ...a], { encoding: "utf8" }).trim();
helper("prep", tmp, process.argv[2] || "");
let fails = 0, tot = 0;
const ok = (n, c, d = "") => { console.log((c ? "PASS " : "FAIL ") + n + (d ? "  " + d : "")); if (!c) fails++; };
const dims = f => f.match(/_(\d+)x(\d+)\.rgb$/).slice(1).map(Number);
for (const f of fs.readdirSync(tmp).filter(f => /^(img|syn)_.*\.rgb$/.test(f)).sort()) {
  const [w, h] = dims(f), rgb = new Uint8Array(fs.readFileSync(tmp + "/" + f));
  for (const mc of [128, 64, 32]) {
    const q = ctx.llQuantize(rgb, mc, w);
    ok(f + " quantize<=" + mc, q.colors <= mc && q.length == rgb.length, q.colors + " colours");
    fs.writeFileSync(tmp + "/q.rgb", q);
    fs.writeFileSync(tmp + "/q.png", await ctx.llPngRgb(q, w, h));
    try { const r = helper("check", tmp + "/q.png", tmp + "/q.rgb", String(mc)).split(" ");
      ok(f + " png@" + mc + " decodes == quantized", true, r[0] + " bytes, " + r[1] + " colours, filters None/Sub/Up/Avg/Paeth=" + r[2]);
      if (f.startsWith("img") && mc == 128) console.log("SIZE " + f + " 128 colours: " + r[0] + " bytes");
    } catch (e) { ok(f + " png@" + mc, false, String(e.stderr || e).split("\n").slice(-3).join(" ")); }
  }
  if (w * h > 100000) {
    const bud = ctx.llBudget(504), e = await ctx.llEncodeSplash(rgb, w, h, bud);
    tot += e.png.length;
    ok(f + " budget loop free_kb=504 (budget " + bud + ")", e.fit && e.png.length <= bud, e.png.length + " bytes, " + e.colors + " colours");
    console.log("BUDGET " + f + ": " + e.colors + " colours, " + e.png.length + " bytes");
    const nf = await ctx.llEncodeSplash(rgb, w, h, 1000);
    ok(f + " impossible budget -> fit=false at 16 colours", !nf.fit && nf.colors == 16, nf.png.length + " bytes");
  }
}
// every filter type forced on all rows of the synthetic picture (and on a few other pictures), decoded by Python
import zlib from "zlib";
for (const f of fs.readdirSync(tmp).filter(f => /^(img|syn)_.*\.rgb$/.test(f)).sort()) {
  const [w, h] = dims(f), rgb = new Uint8Array(fs.readFileSync(tmp + "/" + f));
  if (w * h > 100000) continue;
  for (let t = 0; t < 5; t++) {
    const st = w * 3, raw = new Uint8Array(h * (st + 1));
    for (let y = 0; y < h; y++) ctx.llFilterRow(rgb, y, st, t, raw, y * (st + 1));
    const ih = new Uint8Array(13), dv = new DataView(ih.buffer); dv.setUint32(0, w); dv.setUint32(4, h); ih[8] = 8; ih[9] = 2;
    const parts = [Uint8Array.from([137, 80, 78, 71, 13, 10, 26, 10]), ctx.llPngChunk("IHDR", ih), ctx.llPngChunk("IDAT", new Uint8Array(zlib.deflateSync(raw))), ctx.llPngChunk("IEND", new Uint8Array(0))];
    fs.writeFileSync(tmp + "/f.png", Buffer.concat(parts)); fs.writeFileSync(tmp + "/f.rgb", rgb);
    try { const r = helper("check", tmp + "/f.png", tmp + "/f.rgb", "100000").split(" "); ok(f + " forced filter " + t, r[2].split(",")[t] == String(h), "all " + h + " rows type " + t); }
    catch (e) { ok(f + " forced filter " + t, false, String(e.stderr || e).split("\n").slice(-3).join(" ")); }
  }
}
ok("llBudget values", ctx.llBudget(504) == 150186 && ctx.llBudget(1000) == 230000 && ctx.llBudget(64) == 0 && ctx.llBudget(10) == 0, ctx.llBudget(504) + "");
if (tot) ok("three files fit free space - 64 kB reserve", tot <= (504 - 64) * 1024, tot + " <= " + (504 - 64) * 1024);
const same = new Uint8Array(30).fill(5); const qs = ctx.llQuantize(same, 128, 10);
ok("few colours kept exactly", qs.colors == 1 && qs.every(v => v == 5));
fs.rmSync(tmp, { recursive: true });
console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
