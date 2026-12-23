/* Vue « Annuaires » : les annuaires et listes où Portolea est inscrit, ceux où la demande est partie, et ce qui reste à faire
   (toi : comptes, captchas, décisions ; Claude : relances), lus dans data/campagne/annuaires.csv de main
   (cloudflare/annuaires.js, /api/annuaires). Chargé après admin.js (el, api, $). */
'use strict';
(() => {
  let charge = false;
  const aide = t => el('p', { class: 'a-aide' }, t);
  const lien = (texte, href) => href ? el('a', { href, target: '_blank', rel: 'noopener' }, texte) : texte;
  const date = d => d ? d.split('-').reverse().join('/') : '';
  const s = n => n > 1 ? 's' : '';
  const vide = (n, texte) => el('tr', {}, el('td', { colspan: String(n) }, texte));
  const nom = x => el('td', {}, el('strong', {}, lien(x.annuaire, x.url_soumission)), aide(x.langue));

  const enLigne = x => el('tr', {}, nom(x), el('td', {}, lien(x.lien_obtenu || '—', x.lien_obtenu)), el('td', {}, x.statut), el('td', {}, date(x.date)));
  const soumis = x => el('tr', {}, nom(x), el('td', {}, x.statut, x.lien_obtenu ? aide(lien(x.lien_obtenu, x.lien_obtenu)) : ''),
    el('td', {}, x.prochaine_action), el('td', {}, date(x.date)));
  const aFaire = x => el('tr', {}, nom(x), el('td', {}, x.statut), el('td', {}, x.prochaine_action));
  const ecarte = x => el('tr', {}, nom(x), el('td', {}, x.statut));

  function afficher(g) {
    const toi = g.a_faire.filter(x => x.qui === 'toi'), claude = g.a_faire.filter(x => x.qui !== 'toi');
    $('an-resume').textContent = `${g.en_ligne.length} en ligne · ${g.soumis.length} soumis, réponse attendue · ${toi.length} à faire de ton côté · `
      + `${claude.length} à relancer par Claude · ${g.ecartes.length} écarté${s(g.ecartes.length)}`;
    $('an-en-ligne').replaceChildren(...(g.en_ligne.length ? g.en_ligne.map(enLigne) : [vide(4, 'Aucune inscription en ligne pour l’instant.')]));
    $('an-soumis').replaceChildren(...(g.soumis.length ? g.soumis.map(soumis) : [vide(4, 'Rien en attente de réponse.')]));
    $('an-toi').replaceChildren(...(toi.length ? toi.map(aFaire) : [vide(3, 'Rien à faire de ton côté.')]));
    $('an-claude').replaceChildren(...(claude.length ? claude.map(aFaire) : [vide(3, 'Rien à relancer.')]));
    $('an-ecartes').replaceChildren(...g.ecartes.map(ecarte));
    $('an-ecartes-titre').textContent = `Écartés (${g.ecartes.length}), avec le motif`;
  }

  async function charger() {
    $('an-message').textContent = 'Lecture de data/campagne/annuaires.csv sur GitHub…';
    try {
      afficher((await api('api/annuaires')).groupes);
      charge = true;
      $('an-message').textContent = '';
    } catch (err) {
      $('an-message').textContent = err.message;
    }
  }

  document.addEventListener('annuaires', () => { if (!charge) charger(); });
  $('an-rafraichir').addEventListener('click', charger);
})();
