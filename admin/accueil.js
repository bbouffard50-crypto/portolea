/* Page « Aujourd'hui » : ce qui attend une décision, l'état du site, ce qui est à surveiller. Chargé après admin.js (el, api, $).
   Provisoire : la vraie page arrive au lot suivant. */
'use strict';
(() => {
  const charger = () => { $('ac-message').textContent = ''; $('ac-corps').replaceChildren(el('p', { class: 'a-aide' }, 'Page en construction.')); };
  document.addEventListener('accueil', charger);
  charger();
})();
