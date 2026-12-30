/* Relevé des commentaires d'un de nos posts Facebook (D146). Facebook n'envoie pas de mail de commentaire et ne donne aucun accès
   programmé aux groupes : à la demande du fondateur, une session ouvre le post par son adresse dans son Chrome et exécute ce
   script dans la page (« window.__portolea = » + ce fichier, résultat lu ensuite par tranches : un fil long dépasse les 45 s d'un appel
   de l'outil). Il ne publie rien : il affiche tous les commentaires, déplie les réponses et les
   textes longs, puis pose un bouton « Copier le relevé » ; un clic met le relevé (JSON) dans le presse-papiers, que `pbpaste`
   écrit dans data/raw/facebook/releves/ (hors Git : noms et textes ne vont jamais dans le dépôt). Suite : python3
   admin/retours.py <fichier>. Libellés lus : ceux de Facebook en anglais, mesurés le 30/12/2026. Ne rend que des comptes et le
   profil connecté, jamais le nom ni le texte d'un tiers. */
(async () => {
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const texte = e => (e.innerText || '').trim();
  const visible = e => e.getClientRects().length > 0; // la page garde sous la fenêtre du post une copie cachée, repliée
  const LIEN = 'a[href*="comment_id="]';
  const heure = a => [...a.querySelectorAll(LIEN)].find(l => l.getAttribute('aria-label')) || a.querySelector(LIEN); // pas un lien collé dans le texte
  let racine = null; // la fenêtre du post : on ne lit qu'elle, pas les autres posts de la page
  const articles = ou => [...ou.querySelectorAll('div[role="article"]')].filter(a => visible(a) && a.querySelector(LIEN));
  const commentaires = () => (racine ? articles(racine) : []);
  const boutons = (ou, re) => [...ou.querySelectorAll('div[role="button"]')].filter(b => visible(b) && re.test(texte(b)));

  // 1. Attendre la fenêtre du post, qui se remplit après la page. Aucune au bout de 15 s : post sans commentaire, relevé vide.
  const fenetre = () => [...document.querySelectorAll('[role="dialog"]')].find(d => articles(d).length);
  for (let i = 0; i < 30 && !fenetre(); i++) await pause(500);
  racine = fenetre() || null;

  // 2. Tous les commentaires, pas seulement « les plus pertinents ».
  const tri = racine && boutons(racine, /^(Most relevant|Top comments)$/)[0];
  if (tri) {
    tri.click();
    await pause(1000);
    const tous = [...document.querySelectorAll('[role="menuitem"]')].find(m => /^All comments/.test(texte(m)));
    if (tous) tous.click();
  }

  // 3. Déplier réponses, commentaires suivants et textes longs, un clic à la fois, jusqu'à deux tours de suite sans bouton ni
  //    nouveau commentaire (une suite peut arriver après que son bouton a disparu). reste > 0 : relevé incomplet, à relancer.
  const A_DEPLIER = /^(View (all )?\d+ (more )?(reply|replies|comments?)|View more (comments|replies)|View previous (comments|replies))$/;
  let reste = 0;
  for (let tour = 0, calme = 0, avant = -1; racine && tour < 20 && calme < 2; tour++) {
    await pause(2000);
    const b = [...boutons(racine, A_DEPLIER), ...commentaires().flatMap(a => boutons(a, /^See more$/))];
    const n = commentaires().length;
    reste = b.length;
    calme = !reste && n === avant ? calme + 1 : 0;
    avant = n;
    for (const x of b) { x.click(); await pause(400); }
  }

  // 4. Un commentaire = un article dont le lien d'heure porte comment_id (et reply_comment_id pour une réponse).
  const lus = commentaires().map(a => {
    const l = heure(a), u = new URL(l.href);
    const cid = u.searchParams.get('comment_id'), rid = u.searchParams.get('reply_comment_id');
    const [quand = ''] = (l.getAttribute('aria-label') || '').split(', '); // « 1w, a week ago, view comment »
    // « Comment by Jane Doe a week ago » ; « Reply by Jane Doe to John Roe's comment 3 days ago » (ou « … to John Roe's reply … »)
    const label = (a.getAttribute('aria-label') || '').replace(/^(Comment|Reply) by /, '')
      .replace(/ (just now|(a|an|\d+) (second|minute|hour|day|week|month|year)s? ago)$/i, '');
    const m = label.match(/^(.*) to (.*)['’]s (comment|reply)$/); // coupe au dernier « to » : le nom de l'auteur peut en contenir un
    const blocs = [...a.querySelectorAll('div[dir="auto"]')].filter(d => !d.querySelector('div[dir="auto"]'));
    const parametres = new URLSearchParams([...u.searchParams].filter(([k]) => !k.startsWith('__'))); // sans les traceurs
    return { id: rid || cid, parent: rid ? cid : null, auteur: m ? m[1] : label, a_qui: m && m[3] === 'reply' ? m[2] : '', quand,
      texte: blocs.map(texte).filter(Boolean).join('\n'),
      mien: !!a.querySelector('[aria-label="Edit or delete this"]'), // nos commentaires : le menu propose de modifier, pas de signaler
      lien: `${u.origin}${u.pathname}?${parametres}` };
  });

  const compte = document.querySelector('[aria-label^="Comment as "]'); // le profil connecté : « Comment as Prénom » (ou le nom de la Page)
  const [origine = '', sujet = ''] = document.title.replace(/^\(\d+\+?\)\s*/, '').split(' | '); // « (20+) Groupe | Début du post | Facebook »
  const releve = { post: location.origin + location.pathname, origine, sujet, releve_le: new Date().toISOString(),
    compte: compte ? compte.getAttribute('aria-label').slice('Comment as '.length) : '', commentaires: lus };

  const ancien = document.getElementById('portolea-releve');
  if (ancien) ancien.remove();
  const copier = document.createElement('button');
  copier.id = 'portolea-releve';
  copier.textContent = 'Copier le relevé';
  copier.style.cssText = 'position:fixed;top:90px;left:40%;z-index:99999;padding:16px 28px;font-size:18px';
  copier.addEventListener('click', () => navigator.clipboard.writeText(JSON.stringify(releve)).then(() => { copier.textContent = 'Relevé copié'; }));
  document.body.append(copier);

  return { compte: releve.compte, commentaires: lus.filter(c => !c.parent).length, reponses: lus.filter(c => c.parent).length,
    miens: lus.filter(c => c.mien).length, sans_auteur: lus.filter(c => !c.auteur).length, sans_texte: lus.filter(c => !c.texte).length, reste };
})()
