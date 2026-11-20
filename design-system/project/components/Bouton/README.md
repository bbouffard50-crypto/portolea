Bouton d’action, haut de 48px pour être touché sans viser.

- **Une seule action principale** (`n-btn--primaire`) par écran ou par feuille. Les autres sont secondaires ou discrètes.
- Le libellé est un verbe qui dit ce qui se passe : « Publier l’avis », « Télécharger la zone ». Pas de « OK » ni de « Valider ».
- `n-btn--danger` seulement pour une action qui détruit quelque chose, avec un libellé qui nomme ce qui disparaît.
- `n-btn--icone` exige un `aria-label`. `n-btn--flottant` est réservé aux boutons posés sur la carte.
- Sur mobile, le bouton principal d’un formulaire prend toute la largeur : `n-btn--large`.
- Un bouton désactivé n’explique rien : préférer un bouton actif qui indique ce qui manque.

```html
<button class="n-btn n-btn--primaire">Publier l’avis</button>
```
