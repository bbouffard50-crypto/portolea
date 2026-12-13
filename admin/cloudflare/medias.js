// Photos et vidéos des fiches dans l'admin sur Cloudflare (D096) : admin/medias.py pour les vidéos (ajouter par lien YouTube,
// retirer) et l'ordre des photos (retirer, mettre en tête). Une photo envoyée (lot 4c) est déposée sur GitHub dans
// data/admin/photos-attente/ : l'action « Photos de l'admin » la passe par medias.ajouter_photo (JPEG sans métadonnées, WebP),
// publie les WebP et l'ajoute à la galerie (admin/photos_attente.py).

import { commitFichiers, courants, github, lire, lireCorrections, lireJSON, lireTexte, modifierJSON } from "./fiches.js";

const PHOTOS = "site/contenu/photos-escales.json", VIDEOS = "site/contenu/videos-escales.json";
const MAX_VIDEOS = 3; // D009
const ID_YOUTUBE = /(?:[?&]v=|youtu\.be\/|\/shorts\/|\/embed\/|\/live\/)([A-Za-z0-9_-]{11})|^([A-Za-z0-9_-]{11})$/;
const erreur = (m) => new RangeError(m);

export function idVideo(lien) {
  const m = String(lien ?? "").trim().match(ID_YOUTUBE);
  if (!m) throw erreur(`lien YouTube non reconnu : ${lien ?? "None"}`);
  return m[1] || m[2];
}

export function secondes(iso) { // videos.secondes : « PT4M13S » → 253 (les jours sont ignorés, comme en Python)
  const m = iso.match(/^P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/);
  return Number(m[1] || 0) * 3600 + Number(m[2] || 0) * 60 + Number(m[3] || 0);
}

/** medias.infos_video : l'entrée de videos-escales.json d'une vidéo publique et intégrable (API YouTube, secret YOUTUBE_CLE). */
export async function infosVideo(env, vid) {
  const url = `https://www.googleapis.com/youtube/v3/videos?${new URLSearchParams({ part: "snippet,contentDetails,status", id: vid, key: env.YOUTUBE_CLE || "" })}`;
  const r = await fetch(url);
  const texte = await r.text();
  if (!r.ok && texte.toLowerCase().includes("quota")) throw erreur("Quota YouTube du jour épuisé : réessayez demain.");
  if (!r.ok) throw erreur(`YouTube a refusé la requête : ${texte.slice(0, 300)}`);
  const rep = JSON.parse(texte);
  if (!(rep.items || []).length) throw erreur("Vidéo introuvable ou privée.");
  const v = rep.items[0];
  if (v.status.privacyStatus !== "public" || !v.status.embeddable) throw erreur("Son auteur ne permet pas de l'intégrer à un site (D009).");
  const duree = secondes(v.contentDetails.duration), s = v.snippet;
  return { id: vid, format: duree <= 60 ? "short" : "video", titre: s.title, langue: (s.defaultAudioLanguage || s.defaultLanguage || "en").slice(0, 2),
    chaine: s.channelTitle, date: s.publishedAt.slice(0, 10), duree };
}

export function mediasDe(cle, photos, videos) {
  return { photos: (photos[cle] || []).map((p) => ({ id: p.id, auteur: p.auteur, licence: p.licence })),
    videos: (videos[cle] || []).map((v) => ({ id: v.id, titre: v.titre, chaine: v.chaine })) };
}

async function cleConnue(env, inst, cle) {
  const E = inst.edition;
  if (E.lieux.some((x) => x.ext_key === cle) || E.zones.some((z) => z.ext_key === cle)) return cle;
  const { corr } = await lire(env);
  if (cle && Object.hasOwn(corr.lieux, cle) && corr.lieux[cle].nouveau) return cle;
  throw erreur("Lieu ou zone inconnu.");
}

const ATTENTE = "data/admin/photos-attente", MAX_OCTETS = 40 * 1024 * 1024;
export const EN_PREPARATION = "Photo envoyée : elle est préparée sur GitHub et apparaîtra ici dans 2 à 3 minutes (rouvrez la fenêtre), puis sur le site.";

/** Dépose une photo (base64, URL data: acceptée) pour l'action « Photos de l'admin », avec ce que medias.ajouter_photo attend. */
export async function deposerPhoto(env, cle, nom, contenu, auteur, alt, position = "tete", origine = null) {
  auteur = [...String(auteur ?? "").split(/\s+/).filter(Boolean).join(" ")].slice(0, 80).join("");
  if (!auteur) throw erreur("Indiquez l'auteur de la photo : son nom s'affiche sous la photo.");
  const t = String(contenu ?? ""), b64 = t.slice(t.indexOf(",") + 1).replace(/\s/g, "");
  const octets = Math.floor(b64.replace(/=+$/, "").length * 3 / 4);
  if (!octets || octets > MAX_OCTETS) throw erreur("Photo vide ou trop lourde (40 Mo au plus).");
  const n = `${new Date().toISOString().replace(/[-:.TZ]/g, "")}-${crypto.randomUUID().slice(0, 8)}${origine && origine.avis_photo ? `-avis${origine.avis_photo}` : ""}`;
  const entree = { cle, nom, auteur, alt: alt ?? null, position, origine, image: `${n}.img` };
  await commitFichiers(env, "photo", [], async () => ({ res: null, fichiers: {
    [`${ATTENTE}/${n}.json`]: `${JSON.stringify(entree, null, 1)}\n`, [`${ATTENTE}/${n}.img`]: { base64: b64 } } }));
}

/** Les photos d'avis qui attendent l'action (nom de fichier « …-avis<id>.json »). */
async function avisEnAttente(env) {
  const l = await github(env, `/contents/${ATTENTE}?ref=main`, { absent: true });
  return new Set((Array.isArray(l) ? l : []).map((f) => (f.name.match(/-avis(\d+)\.json$/) || [])[1]).filter(Boolean).map(Number));
}

async function nomDe(env, inst, cle) {
  const [z, l] = courants(inst, lireCorrections(await lireTexte(env, "data/admin/corrections.json")));
  return (l[cle] || z[cle]).nom;
}

/** serveur.photo_vers_fiche : photo d'un avis → galerie de la fiche (ajouter : à la fin ; principale : en tête ; remplacer : seule),
 * crédit au pseudo, licence Portolea ; publiée au passage si elle attendait la relecture (`publier`, supabase.decider). */
export async function photoVersFiche(env, inst, e, appeler, publier) {
  const position = { ajouter: "fin", principale: "tete", remplacer: "seule" }[e.mode];
  if (!position) throw erreur("Choix inconnu.");
  const rows = await appeler(env, `/rest/v1/photos?select=*,profils!membre_id(pseudo)&id=eq.${parseInt(e.id, 10)}`);
  if (!rows || !rows.length) throw erreur("Cette photo n'existe plus.");
  const p = rows[0], pseudo = (p.profils || {}).pseudo || p.credit || "membre Portolea";
  const cle = await cleConnue(env, inst, p.ext_key);
  const galerie = ((await lireJSON(env, PHOTOS)).donnees[cle] || []);
  if (galerie.some((g) => g.avis_photo === p.id) || (await avisEnAttente(env)).has(p.id)) throw erreur("Cette photo est déjà sur la fiche.");
  const r = await fetch(`${env.SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/photos/${p.chemin.split("/").map(encodeURIComponent).join("/")}`,
    { headers: { apikey: env.SUPABASE_SERVICE, Authorization: `Bearer ${env.SUPABASE_SERVICE}` } });
  if (!r.ok) throw erreur("Photo introuvable dans le stockage Supabase.");
  const o = new Uint8Array(await r.arrayBuffer());
  let bin = "";
  for (let i = 0; i < o.length; i += 0x8000) bin += String.fromCharCode.apply(null, o.subarray(i, i + 0x8000));
  const nom = await nomDe(env, inst, cle);
  await deposerPhoto(env, cle, nom, btoa(bin), pseudo, p.legende || nom, position, { avis_photo: p.id });
  if (p.statut !== "publie") await publier(env, { genre: "photo", id: p.id, action: "publier" });
  return { ok: true, message: EN_PREPARATION };
}

/** serveur.media(entree) : {k, action, lien? id?} → {photos, videos} de la fiche. */
export async function media(env, inst, e) {
  const cle = await cleConnue(env, inst, e.k), action = e.action;
  if (action === "lire") { // la fenêtre de la page s'ouvre sur les galeries du moment (les tableaux sont l'instantané du déploiement)
    const [photos, videos] = await Promise.all([lireJSON(env, PHOTOS), lireJSON(env, VIDEOS)]);
    return mediasDe(cle, photos.donnees, videos.donnees);
  }
  if (action === "ajouter_photo") {
    await deposerPhoto(env, cle, await nomDe(env, inst, cle), e.contenu, e.auteur, e.alt);
    const [photos, videos] = await Promise.all([lireJSON(env, PHOTOS), lireJSON(env, VIDEOS)]);
    return { ...mediasDe(cle, photos.donnees, videos.donnees), message: EN_PREPARATION };
  }
  if (action === "retirer_photo" || action === "premiere_photo") {
    const { donnees: photos } = await modifierJSON(env, PHOTOS, "media", (toutes) => {
      const liste = toutes[cle] || [];
      const i = liste.findIndex((p) => p.id === e.id);
      if (i < 0) throw erreur("Photo inconnue.");
      const [photo] = liste.splice(i, 1);
      if (action === "premiere_photo") liste.unshift(photo);
      toutes[cle] = liste;
    });
    return mediasDe(cle, photos, (await lireJSON(env, VIDEOS)).donnees);
  }
  if (action === "ajouter_video" || action === "retirer_video") {
    const vid = action === "ajouter_video" ? idVideo(e.lien) : e.id;
    let infos = null; // demandée une fois à YouTube, même si le commit doit être refait
    const { donnees: videos } = await modifierJSON(env, VIDEOS, "media", async (toutes) => {
      if (action === "retirer_video") {
        if (!(toutes[cle] || []).some((v) => v.id === vid)) throw erreur("Vidéo inconnue.");
        toutes[cle] = toutes[cle].filter((v) => v.id !== vid);
        return;
      }
      const liste = (toutes[cle] ||= []);
      if (liste.some((v) => v.id === vid)) throw erreur("Cette vidéo y est déjà.");
      if (liste.length >= MAX_VIDEOS) throw erreur("Trois vidéos au plus (D009) : retirez-en une d'abord.");
      infos ||= await infosVideo(env, vid);
      liste.push(infos);
    });
    return mediasDe(cle, (await lireJSON(env, PHOTOS)).donnees, videos);
  }
  throw erreur("Action inconnue.");
}
