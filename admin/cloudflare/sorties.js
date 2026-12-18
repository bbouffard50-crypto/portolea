// Vue « Clics » de l'admin en ligne (D119) : les clics vers une clearance ou une réservation de place, comptés par
// functions/api/sortie.js dans l'espace KV « SORTIES », lié aussi à ce Worker (wrangler.toml). Une clé par jour, démarche,
// domaine visé et fiche (adresse française sans /fr/) ; le nombre de clics est dans ses métadonnées : une seule lecture de liste.

/** [{name, metadata: {n}}] → [{jour, type, domaine, fiche, n, nom, url}], le nom et l'adresse de la fiche pris dans l'instantané. */
export function lignes(cles, inst) {
  const noms = new Map(inst.edition.lieux.map((l) => [l.ext_key, l.nom]));
  const parChemin = new Map(Object.entries(inst.edition.chemins_lieux).map(([k, url]) => [url.slice(4, -1), { nom: noms.get(k), url }]));
  return cles.map((c) => [c.name.split("|"), Number(c.metadata?.n) || 0]).filter(([m]) => m.length === 4)
    .map(([[jour, type, domaine, fiche], n]) => ({ jour, type, domaine, fiche, n, nom: parChemin.get(fiche)?.nom || fiche,
      url: parChemin.get(fiche)?.url || null }))
    .sort((a, b) => b.jour.localeCompare(a.jour) || b.n - a.n);
}

/** GET /api/sorties */
export async function lire(env, inst) {
  if (!env.SORTIES) throw new RangeError("Clics non reliés : l'espace KV SORTIES manque au Worker (admin/cloudflare/wrangler.toml).");
  const cles = [];
  let curseur;
  do { // 1 000 clés par page ; offre gratuite : 1 000 lectures de liste par jour
    const r = await env.SORTIES.list({ cursor: curseur });
    cles.push(...r.keys);
    curseur = r.list_complete ? null : r.cursor;
  } while (curseur);
  return { lignes: lignes(cles, inst) };
}
