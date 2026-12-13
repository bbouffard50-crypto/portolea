// Vue « Campagnes » dans l'admin sur Cloudflare (D096, D098) : admin/campagnes.py. Tout se lit chez le programme d'envoi du
// Gmail du fondateur (application web d'Envoi.gs), dont l'adresse et la clé sont dans le secret CAMPAGNE_URL du Worker.

const iso = (ms) => { // datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()
  const d = new Date(ms), f = d.getUTCMilliseconds();
  return `${d.toISOString().slice(0, 19)}${f ? `.${String(f).padStart(3, "0")}000` : ""}+00:00`;
};
const quand = (x) => Date.parse(x.quand);

function etat(m, maintenant) {
  if (m.statut === "envoyé") return "envoye";
  if (m.statut === "manqué") return "manque";
  if (m.statut || (m.rang > 1 && m.repondu)) return "annule";
  return quand(m) > maintenant ? "prevu" : "en_cours";
}

/** campagnes.resumer */
export function resumer(d) {
  const maintenant = d.maintenant, contacts = new Map();
  for (const m of d.messages) {
    if (!contacts.has(m.fil)) contacts.set(m.fil, { lot: m.id.split("/")[0], org: m.org, a: m.a, repondu: m.repondu, messages: [] });
    const e = etat(m, maintenant);
    contacts.get(m.fil).messages.push({ rang: m.rang, quand: m.quand, objet: m.objet, etat: e, le: m.le ? iso(m.le) : null,
      raison: e === "annule" ? m.statut : null });
  }
  for (const c of contacts.values()) c.messages.sort((x, y) => x.rang - y.rang);
  const liste = [...contacts.values()].sort((x, y) => quand(x.messages[0]) - quand(y.messages[0]));
  const tous = liste.flatMap((c) => c.messages.map((x) => ({ ...x, org: c.org, a: c.a })));
  const aVenir = tous.filter((x) => x.etat === "prevu" || x.etat === "en_cours").sort((x, y) => quand(x) - quand(y));
  const n = (e) => tous.filter((x) => x.etat === e).length;
  return { actif: d.actif, maintenant: iso(maintenant), contacts: liste, prochains: aVenir.slice(0, 8),
    compte: { envoyes: n("envoye"), a_venir: aVenir.length, relances_a_venir: aVenir.filter((x) => x.rang > 1).length,
      annules: n("annule"), manques: n("manque"), repondu: liste.filter((c) => c.repondu).length } };
}

/** campagnes.lire : GET /api/campagnes */
export async function lire(env) {
  if (!env.CAMPAGNE_URL) throw new RangeError("Campagnes non reliées : secret CAMPAGNE_URL du Worker (application web du programme d'envoi, clé comprise).");
  let d;
  try {
    const r = await fetch(env.CAMPAGNE_URL, { redirect: "follow" });
    d = await r.json();
  } catch (err) { // le message ne contient pas l'adresse, donc pas la clé
    throw new RangeError(`Programme d'envoi injoignable : ${err.name}`);
  }
  if (d && "erreur" in d) throw new RangeError(`Le programme d'envoi refuse la lecture : ${d.erreur}.`);
  return resumer(d);
}
