// Vue « Campagnes » (D098) en ligne : même résumé que admin/campagnes.py — node --test admin/cloudflare/campagnes.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
const { resumer } = await import("./campagnes.js");
const ICI = new URL(".", import.meta.url).pathname;

test("résumé des envois : le même que le Python", () => {
  const t0 = Date.parse("2026-12-15T09:10:00+00:00");
  const m = (fil, rang, h, statut = "", repondu = false, le = null) => ({ id: `lot-1/${fil}/${rang}`, fil, rang, org: `Org ${fil}`, a: `${fil}@x.test`,
    objet: `Objet ${rang}`, quand: new Date(t0 + h * 3600e3).toISOString().replace("Z", "+00:00"), statut, repondu, le });
  const d = { actif: true, maintenant: t0 + 86400e3 + 123, messages: [
    m("b", 2, 72), m("b", 1, 2, "envoyé", false, t0 + 2 * 3600e3 + 500), m("a", 1, 1, "envoyé", true, t0 + 3600e3), m("a", 2, 70, "", true),
    m("c", 1, 3, "manqué"), m("d", 1, 20), m("e", 1, 5, "adresse refusée"), ...Array.from({ length: 9 }, (_, i) => m(`f${i}`, 1, 30 + i)) ] };
  const py = JSON.parse(execFileSync("python3", ["-c", `import sys, json; sys.path.insert(0, ${JSON.stringify(ICI + "..")}); import campagnes
print(json.dumps(campagnes.resumer(json.load(sys.stdin)), ensure_ascii=False))`], { input: JSON.stringify(d) }).toString());
  assert.deepEqual(resumer(d), py);
  assert.equal(py.prochains.length, 8);
});
