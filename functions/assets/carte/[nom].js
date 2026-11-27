// Portolea — fonds de carte lus par plages d'octets (D069), fonction Cloudflare Pages : GET /assets/carte/<archive>.pmtiles.
// Pages sert ses fichiers entiers et ignore l'en-tête Range (essai du 27/11) : la fonction lit l'archive et renvoie la plage
// demandée (206), pour que la carte ne télécharge que les tuiles à l'écran. Sans Range, le fichier part tel quel.
export async function onRequestGet({ request, env }) {
  const plage = /^bytes=(\d+)-(\d*)$/.exec(request.headers.get('Range') || '');
  const res = await env.ASSETS.fetch(new Request(request.url));
  if (!plage || !res.ok) return res;
  const octets = await res.arrayBuffer();
  const debut = Number(plage[1]), fin = Math.min(plage[2] ? Number(plage[2]) : Infinity, octets.byteLength - 1);
  if (debut > fin) return new Response(null, { status: 416, headers: { 'Content-Range': 'bytes */' + octets.byteLength } });
  return new Response(octets.slice(debut, fin + 1), { status: 206, headers: {
    'Content-Type': 'application/octet-stream', 'Content-Range': 'bytes ' + debut + '-' + fin + '/' + octets.byteLength,
    'Accept-Ranges': 'bytes', 'Cache-Control': 'public, max-age=86400' } });
}
