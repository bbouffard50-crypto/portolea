// Portolea — relancer l'analyse du site d'une entreprise (D055, docs/COMPTE-ENTREPRISE.md § Flotte), fonction Cloudflare Pages :
// POST /api/flotte-analyse avec le jeton de session du membre. Met la demande en file au nom du membre (demander_analyse_flotte,
// migration 007 : équipe, case activée, site déclaré, 3 par jour), puis lance aussitôt le workflow GitHub flotte.yml qui exécute
// etl/flotte_entreprise.py. Variables du projet Cloudflare : SUPABASE_URL, SUPABASE_CLE (clé anon : la RPC s'exécute au nom du
// membre, audit D100 ; repli sur SUPABASE_SERVICE si elle manque), GITHUB_JETON (jeton à grain fin,
// « Actions : écriture » sur le seul dépôt), GITHUB_DEPOT (« compte/depot »), GITHUB_BRANCHE (facultatif, main).
// Sans GitHub : la demande reste en file et le workflow de la nuit la traite.
const reponse = (statut, corps) => new Response(JSON.stringify(corps), { status: statut, headers: { 'Content-Type': 'application/json' } });

export async function onRequestPost({ request, env }) {
  const url = (env.SUPABASE_URL || '').replace(/\/$/, '');
  const cle = env.SUPABASE_CLE || env.SUPABASE_SERVICE;
  if (!url || !cle) return reponse(503, { erreur: 'non_configure', message: 'Analyse non configurée sur ce site.' });
  const jeton = (request.headers.get('Authorization') || '').replace(/^Bearer /, '');
  if (!jeton) return reponse(401, { message: 'Session expirée : reconnectez-vous.' });

  // Au nom du membre : la base vérifie l'équipe, la case et le débit.
  const r = await fetch(`${url}/rest/v1/rpc/demander_analyse_flotte`, { method: 'POST', body: '{}',
    headers: { apikey: cle, Authorization: `Bearer ${jeton}`, 'Content-Type': 'application/json' } });
  const id = await r.json().catch(() => null);
  if (r.status === 401) return reponse(401, { message: 'Session expirée : reconnectez-vous.' });
  if (!r.ok) return reponse(400, { message: (id && id.message) || 'Demande refusée.' });

  let lance = false;
  if (env.GITHUB_JETON && env.GITHUB_DEPOT) {
    const g = await fetch(`https://api.github.com/repos/${env.GITHUB_DEPOT}/actions/workflows/flotte.yml/dispatches`, {
      method: 'POST', body: JSON.stringify({ ref: env.GITHUB_BRANCHE || 'main' }),
      headers: { Authorization: `Bearer ${env.GITHUB_JETON}`, Accept: 'application/vnd.github+json', 'User-Agent': 'Portolea' } }).catch(() => null);
    lance = !!g && g.status === 204;  // GitHub en panne : la demande reste en file, le workflow de la nuit la traite
  }
  return reponse(200, { ok: true, id, lance });
}
