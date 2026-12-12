// Vidéos et ordre des photos (D096) croisés avec admin/medias.py et serveur.media — node --test admin/cloudflare/medias.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname;
if (!existsSync(`${ICI}genere/instantane.json`)) execFileSync("python3", [`${ICI}instantane.py`]);
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const { media } = await import("./medias.js");
const PHOTOS = readFileSync(`${ICI}../../site/contenu/photos-escales.json`, "utf-8");
const VIDEOS = readFileSync(`${ICI}../../site/contenu/videos-escales.json`, "utf-8");
const CORR = readFileSync(`${ICI}../../data/admin/corrections.json`, "utf-8");

const YT = { // réponses de l'API YouTube par identifiant
  AAAAAAAAAAA: { items: [{ snippet: { title: "Mouillage — Tobago Cays", channelTitle: "Voile", publishedAt: "2025-03-02T10:00:00Z", defaultAudioLanguage: "fr-FR" },
    contentDetails: { duration: "PT4M13S" }, status: { privacyStatus: "public", embeddable: true } }] },
  BBBBBBBBBBB: { items: [{ snippet: { title: "Short", channelTitle: "C", publishedAt: "2024-01-01T00:00:00Z" },
    contentDetails: { duration: "PT59S" }, status: { privacyStatus: "public", embeddable: true } }] },
  CCCCCCCCCCC: { items: [{ snippet: { title: "Privée", channelTitle: "C", publishedAt: "2024-01-01T00:00:00Z" },
    contentDetails: { duration: "PT1H2M" }, status: { privacyStatus: "public", embeddable: false } }] },
  DDDDDDDDDDD: { items: [] },
  EEEEEEEEEEE: { items: [{ snippet: { title: "Long", channelTitle: "C", publishedAt: "2024-01-01T00:00:00Z", defaultLanguage: "en" },
    contentDetails: { duration: "P1DT1H" }, status: { privacyStatus: "public", embeddable: true } }] },
};

const PYTHON = `
import json, sys, tempfile, pathlib, importlib.util as u
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); s = u.module_from_spec(sp); sp.loader.exec_module(s)
entree = json.load(sys.stdin)
d = pathlib.Path(tempfile.mkdtemp())
(d / "p.json").write_text(entree["photos"], encoding="utf-8"); (d / "v.json").write_text(entree["videos"], encoding="utf-8")
s.fiche_auto.PHOTOS_VALIDEES, s.fiche_auto.VIDEOS_VALIDEES = d / "p.json", d / "v.json"
import videos
def appel(chemin, p):
    if p["id"] == "QUOTAQUOTA1": raise videos.QuotaEpuise
    return entree["yt"][p["id"]]
videos.appel = appel; videos.cle = lambda: "cle"
res = []
for e in entree["ops"]:
    try: res.append(s.media(e))
    except ValueError as err: res.append({"erreur": str(err)})
print(json.dumps({"res": res, "photos": (d / "p.json").read_text(encoding="utf-8"), "videos": (d / "v.json").read_text(encoding="utf-8")}, ensure_ascii=False))
`;

async function js(ops) {
  const fichiers = { "site/contenu/photos-escales.json": PHOTOS, "site/contenu/videos-escales.json": VIDEOS, "data/admin/corrections.json": CORR };
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    url = String(url);
    if (url.startsWith("https://www.googleapis.com/youtube/v3/videos?")) {
      const p = new URL(url).searchParams;
      assert.equal(p.get("key"), "cle-yt");
      if (p.get("id") === "QUOTAQUOTA1") return new Response('{"error":{"errors":[{"reason":"quotaExceeded"}]}}', { status: 403 });
      return new Response(JSON.stringify(YT[p.get("id")]));
    }
    const chemin = url.match(/\/contents\/([^?]+)/)[1];
    if (!o.method) return new Response(JSON.stringify({ sha: "s", content: Buffer.from(fichiers[chemin]).toString("base64") }));
    fichiers[chemin] = Buffer.from(JSON.parse(o.body).content, "base64").toString();
    return new Response("{}");
  };
  const res = [];
  try {
    for (const e of ops) {
      try { res.push(await media({ GITHUB_JETON: "j", YOUTUBE_CLE: "cle-yt" }, INST, structuredClone(e))); } catch (err) {
        if (!(err instanceof RangeError)) throw err;
        res.push({ erreur: err.message });
      }
    }
  } finally { globalThis.fetch = ancien; }
  return { res, photos: fichiers["site/contenu/photos-escales.json"], videos: fichiers["site/contenu/videos-escales.json"] };
}

test("vidéos et ordre des photos : mêmes réponses et mêmes fichiers que le Python", async () => {
  const photos = JSON.parse(PHOTOS), videos = JSON.parse(VIDEOS);
  const avecPhotos = Object.keys(photos).find((k) => photos[k].length >= 2 && INST.edition.lieux.some((x) => x.ext_key === k));
  const sansVideo = INST.edition.lieux.find((x) => !(videos[x.ext_key] || []).length).ext_key;
  const pleine = Object.keys(videos).find((k) => videos[k].length >= 3 && (INST.edition.lieux.some((x) => x.ext_key === k) || INST.edition.zones.some((z) => z.ext_key === k)));
  const p2 = photos[avecPhotos][1].id;
  const ops = [
    { k: sansVideo, action: "ajouter_video", lien: "https://www.youtube.com/watch?v=AAAAAAAAAAA&t=3" },
    { k: sansVideo, action: "ajouter_video", lien: "https://youtu.be/AAAAAAAAAAA" },
    { k: sansVideo, action: "ajouter_video", lien: " https://youtube.com/shorts/BBBBBBBBBBB " },
    { k: sansVideo, action: "ajouter_video", lien: "EEEEEEEEEEE" },
    { k: sansVideo, action: "ajouter_video", lien: "https://www.youtube.com/embed/CCCCCCCCCCC" },
    { k: sansVideo, action: "retirer_video", id: "BBBBBBBBBBB" },
    { k: sansVideo, action: "ajouter_video", lien: "https://youtube.com/live/CCCCCCCCCCC" },
    { k: sansVideo, action: "ajouter_video", lien: "DDDDDDDDDDD" },
    { k: sansVideo, action: "ajouter_video", lien: "QUOTAQUOTA1" },
    { k: sansVideo, action: "ajouter_video", lien: "https://vimeo.com/123" },
    { k: sansVideo, action: "ajouter_video" },
    { k: sansVideo, action: "retirer_video", id: "ZZZZZZZZZZZ" },
    ...(pleine ? [{ k: pleine, action: "ajouter_video", lien: "BBBBBBBBBBB" }] : []),
    { k: avecPhotos, action: "premiere_photo", id: p2 },
    { k: avecPhotos, action: "retirer_photo", id: p2 },
    { k: avecPhotos, action: "retirer_photo", id: "inconnue" },
    { k: avecPhotos, action: "ajouter_photo", contenu: "" },
    { k: "nulle/part", action: "retirer_video", id: "x" },
    { k: sansVideo, action: "danser" },
  ];
  const j = await js(ops);
  const p = JSON.parse(execFileSync("python3", ["-c", PYTHON], { input: JSON.stringify({ ops, photos: PHOTOS, videos: VIDEOS, yt: YT }), maxBuffer: 64e6 }).toString());
  const sansPhotoEnvoi = (r) => r.map((x, i) => (ops[i].action === "ajouter_photo" ? "photo" : x)); // envoyer une photo : lot 4
  assert.deepEqual(sansPhotoEnvoi(j.res), sansPhotoEnvoi(p.res));
  assert.match(j.res[ops.findIndex((o) => o.action === "ajouter_photo")].erreur, /lot 4/);
  assert.equal(j.videos, p.videos);
  assert.equal(j.photos, p.photos);
  assert.ok(j.res.filter((r) => r.erreur).length >= 9);
});
