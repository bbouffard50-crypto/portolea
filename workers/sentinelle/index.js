// Portolea — sentinelle (MEP étape 7) : toutes les 5 min, l'accueil, une fiche, une tuile, une fonction /api et l'âge de la
// météo. Au 2e échec de suite : notification ntfy sur le téléphone du fondateur (sujet privé NTFY_SUJET) et e-mail
// (Email Routing, DESTINATAIRE) ; un message au rétablissement. État dans le KV ETAT, écrit seulement quand il change.
// Sans adresse publique (workers_dev = false). SITE vise dev jusqu'au lancement (jeton Access en secret), puis portolea.com.
import { EmailMessage } from 'cloudflare:email';
import { courriel, decider, verifier } from './controles.js';

async function prevenir(env, { titre, texte }) {
  const envois = [];
  if (env.NTFY_SUJET) {
    envois.push(fetch(`https://ntfy.sh/${env.NTFY_SUJET}`, { method: 'POST', body: texte, headers: { Title: titre, Priority: 'high', Tags: 'anchor' } }));
  }
  if (env.DESTINATAIRE) {
    const brut = courriel(env.EXPEDITEUR, env.DESTINATAIRE, titre, texte, crypto.randomUUID(), new Date().toUTCString());
    envois.push(env.ENVOI.send(new EmailMessage(env.EXPEDITEUR, env.DESTINATAIRE, brut)));
  }
  for (const r of await Promise.allSettled(envois)) if (r.status === 'rejected') console.log('alerte non partie', r.reason);
}

export default {
  async scheduled(_, env) {
    const echecs = await verifier(env, fetch);
    const brut = await env.ETAT.get('etat');
    const avant = brut ? JSON.parse(brut) : { echecs: 0, alerte: false };
    const { etat, message } = decider(avant, echecs, new Date().toISOString());
    if (JSON.stringify(etat) !== JSON.stringify(avant)) await env.ETAT.put('etat', JSON.stringify(etat));
    if (message) await prevenir(env, message);
    if (echecs.length) console.log('échecs', echecs);
  },
};
