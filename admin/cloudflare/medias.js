// Photos et vidéos des fiches dans l'admin sur Cloudflare (D096, avancé du lot 4 à la demande du fondateur) : admin/medias.py
// pour les vidéos (ajouter par lien YouTube, retirer) et l'ordre des photos (retirer, mettre en tête). Envoyer une nouvelle photo
// reste dans le codespace (conversion d'image : lot 4).

import { lire, lireJSON, modifierJSON } from "./fiches.js";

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

/** serveur.media(entree) : {k, action, lien? id?} → {photos, videos} de la fiche. */
export async function media(env, inst, e) {
  const cle = await cleConnue(env, inst, e.k), action = e.action;
  if (action === "ajouter_photo") throw erreur("Envoyer une photo : pas encore dans l'admin en ligne (lot 4), utilisez le codespace.");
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
