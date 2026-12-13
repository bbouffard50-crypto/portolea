// Lot 4c (D096) : une photo envoyée en ligne est déposée sur GitHub, puis admin/photos_attente.py la passe par
// medias.ajouter_photo, comme le codespace — node --test admin/cloudflare/photos.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname, RACINE = `${ICI}../../`;
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const M = await import("./medias.js");
const PHOTOS = "site/contenu/photos-escales.json", CORR = "data/admin/corrections.json";

// deux images réelles : un JPEG (la page l'a réduit) et un PNG d'avis (stockage Supabase)
const IMAGES = JSON.parse(execFileSync("python3", ["-c", `
import base64, io, json
from PIL import Image
def img(fmt, taille, couleur):
    b = io.BytesIO(); Image.new("RGB", taille, couleur).save(b, fmt); return base64.b64encode(b.getvalue()).decode()
print(json.dumps({"jpeg": img("JPEG", (1600, 1200), (20, 90, 160)), "png": img("PNG", (800, 1000), (200, 120, 40))}))`]).toString());

function faux() {
  const depot = { [PHOTOS]: readFileSync(RACINE + PHOTOS, "utf-8"), [CORR]: readFileSync(RACINE + CORR, "utf-8"), "site/contenu/videos-escales.json": "{}" };
  const blobs = {}, publies = [];
  let enAttente = null;
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    const u = String(url);
    if (u.startsWith("https://supa.test/rest/v1/photos")) return Response.json([{ id: 41, ext_key: Object.keys(INST.lieux)[0], chemin: "m/41 a.png", statut: "attente", legende: "", profils: { pseudo: "Marin" } }]);
    if (u === "https://supa.test/storage/v1/object/photos/m/41%20a.png") return new Response(Buffer.from(IMAGES.png, "base64"));
    if (u.startsWith("https://supa.test/rest/v1/")) { publies.push([o.method, u]); return Response.json([{}]); }
    const chemin = u.replace(/^https:\/\/api\.github\.com\/repos\/[^/]+\/[^/]+/, "").split("?")[0];
    if (chemin === "/git/ref/heads/main") return Response.json({ object: { sha: "b" } });
    if (chemin === "/contents/data/admin/photos-attente") {
      const l = Object.keys(depot).filter((c) => c.startsWith("data/admin/photos-attente/")).map((c) => ({ name: c.split("/").pop() }));
      return l.length ? Response.json(l) : new Response("{}", { status: 404 });
    }
    if (chemin.startsWith("/contents/")) {
      const c = decodeURIComponent(chemin.slice(10));
      if (!(c in depot)) return new Response("{}", { status: 404 });
      const brut = JSON.stringify((o.headers || {}).Accept || (o.headers || {}).accept || "").includes("raw");
      return brut ? new Response(depot[c]) : Response.json({ sha: "s", content: Buffer.from(depot[c]).toString("base64") });
    }
    if (chemin === "/git/blobs") { const sha = `blob${Object.keys(blobs).length}`; blobs[sha] = JSON.parse(o.body).content; return Response.json({ sha }); }
    if (chemin.startsWith("/git/commits/")) return Response.json({ tree: { sha: "t" } });
    if (chemin === "/git/trees") { enAttente = JSON.parse(o.body).tree; return Response.json({ sha: "t2" }); }
    if (chemin === "/git/commits") return Response.json({ sha: "c" });
    if (chemin === "/git/refs/heads/main") { for (const x of enAttente) depot[x.path] = x.sha ? { base64: blobs[x.sha] } : x.content; return Response.json({}); }
    throw new Error(`appel inattendu : ${u}`);
  };
  return { env: { GITHUB_JETON: "j", SUPABASE_URL: "https://supa.test", SUPABASE_SERVICE: "s" }, depot, publies, fin: () => { globalThis.fetch = ancien; } };
}

test("photo du fondateur et photo d'avis : déposées par le Worker, ajoutées aux galeries par photos_attente.py", async () => {
  const f = faux();
  const cle = Object.keys(INST.lieux)[0], nom = INST.lieux[cle][0];
  try {
    await assert.rejects(M.media(f.env, INST, { k: cle, action: "ajouter_photo", contenu: `data:image/jpeg;base64,${IMAGES.jpeg}`, auteur: "  " }), /Indiquez l'auteur/);
    await assert.rejects(M.media(f.env, INST, { k: cle, action: "ajouter_photo", contenu: "data:image/jpeg;base64,", auteur: "B" }), /Photo vide/);
    const r = await M.media(f.env, INST, { k: cle, action: "ajouter_photo", contenu: `data:image/jpeg;base64,${IMAGES.jpeg}`, auteur: " Benoit   B. " });
    assert.equal(r.message, M.EN_PREPARATION);
    assert.deepEqual(await M.media(f.env, INST, { k: cle, action: "lire" }), M.mediasDe(cle, JSON.parse(f.depot[PHOTOS]), {}));
    const supabase = async (env, chemin, methode = "GET", corps) => (await fetch(`${env.SUPABASE_URL}${chemin}`, { method: methode, body: corps && JSON.stringify(corps) })).json();
    const publier = async (env, e) => { f.publies.push(e); };
    await assert.rejects(M.photoVersFiche(f.env, INST, { id: 41, mode: "danser" }, supabase, publier), /Choix inconnu/);
    assert.deepEqual(await M.photoVersFiche(f.env, INST, { id: 41, mode: "ajouter" }, supabase, publier), { ok: true, message: M.EN_PREPARATION });
    await assert.rejects(M.photoVersFiche(f.env, INST, { id: 41, mode: "ajouter" }, supabase, publier), /déjà sur la fiche/); // en attente
    assert.deepEqual(f.publies, [{ genre: "photo", id: 41, action: "publier" }]);
    const attente = Object.entries(f.depot).filter(([c]) => c.startsWith("data/admin/photos-attente/"));
    assert.equal(attente.length, 4);
    // l'action : les mêmes fichiers, passés par le code du codespace (chemins de sortie dans un dossier temporaire)
    const sortie = JSON.parse(execFileSync("python3", ["-c", `
import base64, json, sys, tempfile, pathlib
sys.path[:0] = [${JSON.stringify(RACINE + "admin")}]
import photos_attente as pa
d = pathlib.Path(tempfile.mkdtemp()); att = d / "attente"; att.mkdir()
for nom, x in json.load(sys.stdin).items():
    (att / nom).write_bytes(base64.b64decode(x["base64"]) if isinstance(x, dict) else x.encode("utf-8"))
(att / "z-casse.json").write_text(json.dumps({"cle": "k", "nom": "N", "auteur": "A", "image": "z-casse.img"}), encoding="utf-8")
(att / "z-casse.img").write_bytes(b"pas une image")
m = pa.medias
m.photos.CACHE, m.photos.SORTIE = d / "cache", d / "sortie"
m.fiche_auto.PHOTOS_VALIDEES = d / "galeries.json"
m.fiche_auto.PHOTOS_VALIDEES.write_text("{}", encoding="utf-8")
print(json.dumps({"n": pa.traiter(att, d / "refusees.jsonl"), "galeries": json.loads((d / "galeries.json").read_text()),
                  "index": json.loads((d / "sortie/index.json").read_text()), "webp": sorted(p.name for p in (d / "sortie").glob("*.webp")),
                  "reste": sorted(p.name for p in att.iterdir()), "refus": (d / "refusees.jsonl").read_text()}))`],
      { input: JSON.stringify(Object.fromEntries(attente.map(([c, x]) => [c.split("/").pop(), x]))) }).toString().trim().split("\n").pop());
    assert.deepEqual(sortie.n, [2, 1]);
    const g = sortie.galeries[cle];
    assert.deepEqual(g.map((p) => [p.auteur, p.licence, p.alt, p.avis_photo]), [["Benoit B.", "Portolea", nom, undefined], ["Marin", "Portolea", nom, 41]]);
    assert.equal(sortie.webp.length, 4);
    assert.deepEqual(sortie.index[g[0].id], { largeur: 960, hauteur: 720 });
    assert.deepEqual(sortie.reste, []);
    assert.match(sortie.refus, /"cle": "k"/);
  } finally { f.fin(); }
});
