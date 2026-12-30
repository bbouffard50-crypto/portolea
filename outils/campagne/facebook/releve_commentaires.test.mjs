// node --test outils/campagne/facebook/releve_commentaires.test.mjs
// Le script de relevé (D146) joué sur une fausse page qui a la forme mesurée sur Facebook le 30/12/2026 : le post dans une
// fenêtre qui se remplit après la page, une copie cachée et un autre post dessous, un tri « Most relevant », des réponses et un
// texte long repliés, une suite qui arrive après que son bouton a disparu. Noms et textes inventés.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const SCRIPT = readFileSync(new URL('./releve_commentaires.js', import.meta.url), 'utf8');

// Faux DOM : ce que le script lit (attributs, texte, visibilité) et les sélecteurs simples qu'il emploie, tag[attribut="valeur"].
function el(tag, attrs = {}, ...enfants) {
  const e = { tag, attrs, enfants: [], parent: null, cache: false, texte: '', style: {} };
  e.append = (...xs) => xs.forEach(x => { if (typeof x === 'string') e.texte += x; else { x.parent = e; e.enfants.push(x); } });
  e.remove = () => e.parent.enfants.splice(e.parent.enfants.indexOf(e), 1);
  e.getAttribute = n => attrs[n] ?? null;
  e.getClientRects = () => { for (let x = e; x; x = x.parent) if (x.cache) return []; return [{}]; };
  e.addEventListener = (_, f) => { e.clic = f; };
  e.click = () => e.clic && e.clic(e);
  e.descendants = () => e.enfants.flatMap(x => [x, ...x.descendants()]);
  e.querySelectorAll = sel => {
    const [, t, a, op, v] = sel.match(/^(\w+)?\[([\w-]+)(\^=|\*=|=)"(.*)"\]$/);
    const ok = x => x != null && (op === '=' ? x === v : op === '^=' ? x.startsWith(v) : x.includes(v));
    return e.descendants().filter(x => (!t || x.tag === t) && ok(x.attrs[a]));
  };
  e.querySelector = sel => e.querySelectorAll(sel)[0] || null;
  Object.defineProperty(e, 'innerText', { get: () => [e.texte, ...e.enfants.map(x => x.innerText)].filter(Boolean).join('\n') });
  Object.defineProperty(e, 'textContent', { get: () => e.innerText, set: t => { e.texte = t; } });
  Object.defineProperty(e, 'href', { get: () => attrs.href });
  e.append(...enfants);
  return e;
}
const bouton = (texte, clic) => Object.assign(el('div', { role: 'button' }, texte), { clic });
const POST = 'https://www.facebook.com/groups/1/posts/2/';
function commentaire(label, quand, parametres, texte, menu = 'Hide or report this', dansLeTexte = []) {
  return el('div', { role: 'article', 'aria-label': label },
    el('a', { href: 'https://www.facebook.com/groups/1/user/9/?__cft__[0]=x' }),
    el('div', { dir: 'auto' }, texte), ...dansLeTexte,
    el('a', { href: `${POST}?${parametres}&__cft__[0]=abc&__tn__=R`, 'aria-label': `${quand}, view comment` }, quand.split(',')[0]),
    el('div', { role: 'button', 'aria-label': menu }));
}

function page({ repliable = true, commente = true } = {}) {
  let horloge = 0;
  const plusTard = []; // ce que Facebook charge quelques attentes après le clic
  const liste = el('div');
  const jane = commentaire('Comment by Jane Doe a week ago', '1w, a week ago', 'comment_id=101', 'Premier paragraphe. Se');
  jane.append(bouton('See more', b => {
    jane.querySelector('div[dir="auto"]').remove();
    jane.append(el('div', { dir: 'auto' }, el('div', { dir: 'auto' }, 'Premier paragraphe.'), el('div', { dir: 'auto' }, 'Second paragraphe.')));
    b.remove();
  }));
  const reponses = bouton('View 3 replies', b => {
    if (!repliable) return;
    liste.append(commentaire('Reply by John Roe to Jane Doe\'s comment 3 days ago', '3d, 3 days ago', 'comment_id=101&reply_comment_id=102', 'And for the next island?'),
      commentaire('Reply by Capitaine Essai to John Roe’s reply 5 hours ago', '5h, 5 hours ago', 'comment_id=101&reply_comment_id=103', 'Same form.', 'Edit or delete this'),
      commentaire('Reply by Guide to Sailing to Jane Doe\'s comment 2 days ago', '2d, 2 days ago', 'comment_id=101&reply_comment_id=105', 'Voir aussi',
        undefined, [el('a', { href: 'https://www.facebook.com/groups/9/posts/9/?comment_id=999' }, 'un autre fil')]));
    b.remove();
  });
  const suite = bouton('View more comments', b => {
    b.remove();
    plusTard.push({ a: horloge + 5, f: () => liste.append(commentaire('Comment by Jane Doe a day ago', '1d, a day ago', 'comment_id=106', 'Arrivé après'),
      bouton('View 1 reply', v => { liste.append(commentaire('Reply by John Roe to Jane Doe\'s comment an hour ago', '1h, an hour ago', 'comment_id=106&reply_comment_id=107', 'Vu')); v.remove(); })) });
  });
  liste.append(jane, reponses, suite);
  const body = el('body');
  const tri = bouton('Most relevant', () => {
    const menu = el('div', { role: 'menu' });
    menu.append(Object.assign(el('div', { role: 'menuitem' }, 'All comments\nShow all comments, including potential spam.'), { clic: () => {
      tri.texte = 'All comments';
      liste.append(commentaire('Comment by John Roe 2 days ago', '2d, 2 days ago', 'comment_id=104', 'Hors des plus pertinents'));
      menu.remove();
    } }));
    body.append(menu);
  });
  const copie = el('div', {}, commentaire('Comment by Jane Doe a week ago', '1w, a week ago', 'comment_id=101', 'Premier paragraphe. Se'), bouton('View 3 replies'));
  copie.cache = true;
  const fenetre = el('div', { role: 'dialog' }); // vide au départ : elle se remplit deux attentes plus tard
  const repliee = el('div', {}, commentaire('Comment by Jane Doe a week ago', '1w, a week ago', 'comment_id=101', 'Premier paragraphe. Se'));
  repliee.cache = true; // une copie sans surface, cette fois dans la fenêtre
  if (commente) plusTard.push({ a: 2, f: () => fenetre.append(tri, repliee, liste, el('div', { 'aria-label': 'Comment as Capitaine' })) });
  body.append(copie, el('div', { role: 'dialog' }), fenetre,
    el('div', {}, commentaire('Comment by John Roe 2 hours ago', '2h, 2 hours ago', 'comment_id=900', 'Un autre post, visible sous la fenêtre')));
  const presse = {};
  const document = { title: '(3) Groupe d\'essai | Début du post d\'essai | Facebook', body, createElement: t => el(t),
    querySelectorAll: s => body.querySelectorAll(s), querySelector: s => body.querySelector(s),
    getElementById: id => body.descendants().find(x => x.id === id) || null };
  const attendre = f => { // chaque attente du script fait avancer l'horloge de la fausse page
    horloge++;
    for (const x of plusTard.splice(0).filter(y => y.a > horloge || (y.f(), false))) plusTard.push(x);
    setImmediate(f);
  };
  const contexte = { document, location: new URL(POST), navigator: { clipboard: { writeText: async t => { presse.texte = t; } } },
    URL, URLSearchParams, Date, setTimeout: attendre };
  return { contexte, document, presse };
}

test('le relevé d\'un post : tous les commentaires dépliés, une fois chacun, le nôtre reconnu', async () => {
  const { contexte, document, presse } = page();
  const comptes = JSON.parse(JSON.stringify(await vm.runInNewContext(SCRIPT, contexte)));
  assert.deepEqual(comptes, { compte: 'Capitaine', commentaires: 3, reponses: 4, miens: 1, sans_auteur: 0, sans_texte: 0, reste: 0 });

  const copier = document.getElementById('portolea-releve');
  copier.click();
  await new Promise(setImmediate);
  assert.equal(copier.textContent, 'Relevé copié');
  const releve = JSON.parse(presse.texte);
  assert.deepEqual([releve.post, releve.origine, releve.sujet, releve.compte], [POST, 'Groupe d\'essai', 'Début du post d\'essai', 'Capitaine']);
  assert.match(releve.releve_le, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/);
  const par = Object.fromEntries(releve.commentaires.map(c => [c.id, c]));
  assert.deepEqual(Object.keys(par).sort(), ['101', '102', '103', '104', '105', '106', '107']);
  assert.deepEqual(par[101], { id: '101', parent: null, auteur: 'Jane Doe', a_qui: '', quand: '1w', texte: 'Premier paragraphe.\nSecond paragraphe.',
    mien: false, lien: `${POST}?comment_id=101` });
  assert.deepEqual(par[102], { id: '102', parent: '101', auteur: 'John Roe', a_qui: '', quand: '3d', texte: 'And for the next island?', mien: false,
    lien: `${POST}?comment_id=101&reply_comment_id=102` });
  // notre réponse : reconnue à son menu, et à qui elle répond dans le fil
  assert.deepEqual([par[103].auteur, par[103].a_qui, par[103].parent, par[103].mien, par[103].quand], ['Capitaine Essai', 'John Roe', '101', true, '5h']);
  assert.deepEqual([par[104].auteur, par[104].texte], ['John Roe', 'Hors des plus pertinents']);
  // un nom qui contient « to », et un lien de commentaire collé dans le texte avant le lien d'heure
  assert.deepEqual([par[105].auteur, par[105].a_qui, par[105].parent, par[105].lien], ['Guide to Sailing', '', '101', `${POST}?comment_id=101&reply_comment_id=105`]);
  // la suite arrivée après la disparition de son bouton, et sa réponse dépliée ensuite
  assert.deepEqual([par[106].texte, par[106].quand, par[107].parent, par[107].quand], ['Arrivé après', '1d', '106', '1h']);
});

test('des réponses qui ne se déplient pas : le relevé le dit (reste), un second passage remplace le bouton', async () => {
  const { contexte, document } = page({ repliable: false });
  assert.equal((await vm.runInNewContext(SCRIPT, contexte)).reste, 1);
  assert.equal((await vm.runInNewContext(SCRIPT, contexte)).reste, 1);
  assert.equal(document.body.descendants().filter(x => x.id === 'portolea-releve').length, 1);
});

test('un post sans commentaire : relevé vide, les autres posts de la page ne sont pas lus', async () => {
  const { contexte, document, presse } = page({ commente: false });
  const comptes = JSON.parse(JSON.stringify(await vm.runInNewContext(SCRIPT, contexte)));
  assert.deepEqual(comptes, { compte: '', commentaires: 0, reponses: 0, miens: 0, sans_auteur: 0, sans_texte: 0, reste: 0 });
  document.getElementById('portolea-releve').click();
  await new Promise(setImmediate);
  assert.deepEqual(JSON.parse(presse.texte).commentaires, []);
});
