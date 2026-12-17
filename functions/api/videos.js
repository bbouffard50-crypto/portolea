// Portolea — vidéos à valider par le fondateur (D092, docs/DEPLOIEMENT.md § Vidéos à valider), fonction Cloudflare Pages.
// /api/videos?t=<VIDEOS_JETON> est le lien du mail quotidien (etl/videos_validation.py, workflow « Vidéos du jour ») :
//   GET  : la page de choix (vidéos qui attendent, cases « Garder » ; mises à jour de fiche tirées des vidéos, cases
//          « Accepter », D093) ; avec &quoi=decision, le JSON lu par le workflow ;
//   POST : le choix {lot, ecartees: [rangs des vidéos], refusees: [rangs des mises à jour]}, gardé dans l'espace KV CONTACTS, puis appliqué aussitôt : le workflow
//          videos-jour.yml est lancé avec GITHUB_JETON, comme pour /api/flotte-analyse (sinon, au passage du matin) ;
//   PUT  : la liste du jour, posée par le workflow, qui efface le choix qu'il vient d'appliquer.
// Sans le bon jeton, la page n'existe pas (404). Le jeton passe par ?t= (lien du mail) ou par « Authorization: Bearer »
// (PUT du workflow, POST de la page : jamais dans l'URL ni les journaux, audit D100).
const ATTENTE = 'videos:attente';
const DECISION = 'videos:decision';
const json = (statut, corps) => new Response(JSON.stringify(corps), {
  status: statut, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
const e = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export function autorise(url, env, entete) {
  const t = (entete || '').replace(/^Bearer /, '') || url.searchParams.get('t') || '';
  const j = env.VIDEOS_JETON || '';
  if (!j || t.length !== j.length) return false;
  let d = 0;
  for (let i = 0; i < j.length; i++) d |= t.charCodeAt(i) ^ j.charCodeAt(i);
  return d === 0;
}

const duree = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

export function page(attente, decision) {
  let contenu;
  const maj = (attente && attente.maj) || [];
  if (!attente || (!attente.videos.length && !maj.length)) {
    contenu = '<p class="msg">Rien à valider pour l’instant.</p>';
  } else if (decision && decision.lot === attente.lot) {
    contenu = `<p class="msg">Votre choix du ${e(decision.date.slice(0, 10).split('-').reverse().join('/'))} est enregistré : `
      + 'il est en cours d’application. Un nouveau mail arrivera quand d’autres vidéos attendront.</p>';
  } else {
    const blocs = [];
    let fiche = null;
    attente.videos.forEach((x, rang) => {
      if (x.fiche !== fiche) {
        if (fiche) blocs.push('</ul></section>');
        fiche = x.fiche;
        blocs.push(`<section><h2>${e(x.nom)}</h2><ul>`);
      }
      const v = x.video;
      const yt = `https://www.youtube.com/watch?v=${encodeURIComponent(v.id)}`;
      blocs.push(`<li><a href="${yt}" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/${encodeURIComponent(v.id)}/mqdefault.jpg" `
        + `alt="" width="320" height="180" loading="lazy"></a><p class="titre">${e(v.titre)}</p>`
        + `<p class="meta">${e(v.chaine)} · ${e(v.date)} · ${duree(v.duree)} · <a href="${yt}" target="_blank" rel="noopener">Voir sur YouTube</a></p>`
        + `<label><input type="checkbox" value="${rang}" checked> Garder</label></li>`);
    });
    if (fiche) blocs.push('</ul></section>');
    if (maj.length) {
      blocs.push('<h2 class="partie">Mises à jour de fiche</h2><p class="consigne">D’après les vidéos et les sites officiels de vos fiches, l’agent propose '
        + 'de remplir ou de mettre à jour ces champs. Décochez « Accepter » si c’est faux.</p>');
      let lieu = null;
      maj.forEach((m, rang) => {
        if (m.lieu !== lieu) {
          if (lieu) blocs.push('</ul></section>');
          lieu = m.lieu;
          blocs.push(`<section><h2>${e(m.nom)}</h2><ul class="maj">`);
        }
        const voir = /^https:\/\/www\.youtube\.com\//.test(m.url || '')
          ? ` · <a href="${e(m.url)}" target="_blank" rel="noopener">Voir le passage</a>`
          : /^https?:\/\//.test(m.url || '') ? ` · <a href="${e(m.url)}" target="_blank" rel="noopener">Voir la page</a>` : '';
        blocs.push(`<li><p class="titre">${e(m.titre)} : ${e(m.texte)}</p><p class="meta">${e(m.justification)}${voir}</p>`
          + `<label><input type="checkbox" data-maj value="${rang}" checked> Accepter</label></li>`);
      });
      blocs.push('</ul></section>');
    }
    contenu = `<p class="consigne">Décochez « Garder » sous les vidéos hors sujet (publicité, autre lieu du même nom) et « Accepter » `
      + `sous les mises à jour fausses, puis validez. Rien n’est publié avant votre choix.</p>${blocs.join('')}`
      + `<footer><span id="compte"></span><button type="button" id="valider">Valider mon choix</button></footer>`
      + `<script>const LOT = ${JSON.stringify(attente.lot)};
const tout = [...document.querySelectorAll('input[type=checkbox]')];
const cases = tout.filter((c) => !c.hasAttribute('data-maj'));
const majs = tout.filter((c) => c.hasAttribute('data-maj'));
const compte = () => { const n = tout.filter((c) => !c.checked).length;
  document.getElementById('compte').textContent = (tout.length - n) + ' gardées, ' + n + ' écartées'; };
tout.forEach((c) => c.addEventListener('change', compte)); compte();
document.getElementById('valider').addEventListener('click', async (ev) => {
  ev.target.disabled = true;
  const ecartees = cases.filter((c) => !c.checked).map((c) => Number(c.value));
  const refusees = majs.filter((c) => !c.checked).map((c) => Number(c.value));
  const r = await fetch(location.pathname, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + new URLSearchParams(location.search).get('t') },
    body: JSON.stringify({ lot: LOT, ecartees, refusees }) }).catch(() => null);
  const d = r ? await r.json().catch(() => ({})) : {};
  document.querySelector('main').innerHTML = '<p class="msg">' + (r && r.ok
    ? 'Merci, c’est enregistré : ' + d.gardees + ' vidéos gardées, ' + d.ecartees + ' écartées'
      + (majs.length ? ', ' + d.acceptees + ' mises à jour acceptées, ' + d.refusees + ' refusées' : '') + '. Vous pouvez fermer la page.'
    : (d.message || 'L’enregistrement a échoué : réessayez dans un instant.')) + '</p>';
});</script>`;
  }
  const n = attente ? attente.videos.length : 0;
  const k = maj.length;
  const sous = [n || !k ? `${n} vidéo${n > 1 ? 's' : ''} YouTube${attente && attente.total > n ? ` aujourd’hui, ${attente.total - n} ensuite` : ''}` : '',
    k ? `${k} mise${k > 1 ? 's' : ''} à jour de fiche` : ''].filter(Boolean).join(' · ');
  return `<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex"><title>Portolea · vidéos à valider</title><style>
body{margin:0;font:16px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif;color:#1b2a33;background:#f4f7f9}
header{background:#0b4f6c;color:#fff;padding:16px}h1{margin:0;font-size:20px}header p{margin:4px 0 0;opacity:.85}
main{max-width:1100px;margin:0 auto;padding:12px 12px 96px}.consigne,.msg{background:#fff;border-radius:8px;padding:12px}
.msg{font-size:18px}h2{font-size:18px;margin:20px 0 8px}h2.partie{font-size:20px;margin-top:32px}ul{list-style:none;margin:0;padding:0;display:grid;gap:12px;
grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}li{background:#fff;border-radius:8px;overflow:hidden}
img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#dfe7ec}
.titre{margin:8px 10px 2px;font-weight:600}.meta{margin:0 10px;font-size:13px;color:#5b6b75}
label{display:flex;gap:8px;align-items:center;margin:8px 10px 10px;font-weight:600;min-height:44px}
input{width:22px;height:22px}footer{position:fixed;left:0;right:0;bottom:0;display:flex;gap:12px;align-items:center;
justify-content:space-between;padding:12px 16px;background:#fff;box-shadow:0 -2px 8px rgba(0,0,0,.12)}
button{font:inherit;font-weight:600;color:#fff;background:#0b4f6c;border:0;border-radius:8px;padding:12px 18px;min-height:44px}
button:disabled{opacity:.6}</style></head><body><header><h1>Vidéos à valider</h1>
<p>${sous}</p></header><main>${contenu}</main></body></html>`;
}

export async function onRequest({ request, env }) {
  const url = new URL(request.url);
  if (!autorise(url, env, request.headers.get('Authorization')) || !env.CONTACTS) return new Response('Introuvable', { status: 404 });
  const lire = async (cle) => JSON.parse((await env.CONTACTS.get(cle)) || 'null');

  if (request.method === 'GET') {
    const [attente, decision] = await Promise.all([lire(ATTENTE), lire(DECISION)]);
    if (url.searchParams.get('quoi') === 'decision') return json(200, { attente, decision });
    return new Response(page(attente, decision), { headers: { 'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Robots-Tag': 'noindex' } });
  }
  if (request.method === 'PUT') {
    const corps = await request.json().catch(() => null);
    if (!corps || !corps.attente || !Array.isArray(corps.attente.videos)) return json(400, { message: 'Liste attendue.' });
    await env.CONTACTS.put(ATTENTE, JSON.stringify(corps.attente));
    const decision = await lire(DECISION);
    if (decision && corps.applique && decision.lot === corps.applique) await env.CONTACTS.delete(DECISION);
    return json(200, { ok: true });
  }
  if (request.method === 'POST') {
    const corps = await request.json().catch(() => null);
    const attente = await lire(ATTENTE);
    if (!corps || !attente || corps.lot !== attente.lot) {
      return json(409, { message: 'Cette liste a changé depuis le mail : rouvrez le lien du dernier mail reçu.' });
    }
    const rangs = (liste, n) => [...new Set((liste || []).map(Number))].filter((r) => Number.isInteger(r) && r >= 0 && r < n);
    const ecartees = rangs(corps.ecartees, attente.videos.length);
    const nmaj = (attente.maj || []).length;
    const refusees = rangs(corps.refusees, nmaj);
    await env.CONTACTS.put(DECISION, JSON.stringify({ lot: attente.lot, ecartees, refusees, date: new Date().toISOString() }));
    let lance = false;
    if (env.GITHUB_JETON && env.GITHUB_DEPOT) {
      const g = await fetch(`https://api.github.com/repos/${env.GITHUB_DEPOT}/actions/workflows/videos-jour.yml/dispatches`, {
        method: 'POST', body: JSON.stringify({ ref: env.GITHUB_BRANCHE || 'main' }),
        headers: { Authorization: `Bearer ${env.GITHUB_JETON}`, Accept: 'application/vnd.github+json', 'User-Agent': 'Portolea' } })
        .catch(() => null);
      lance = !!g && g.status === 204;
    }
    return json(200, { ok: true, gardees: attente.videos.length - ecartees.length, ecartees: ecartees.length,
      acceptees: nmaj - refusees.length, refusees: refusees.length, lance });
  }
  return new Response(null, { status: 405 });
}
