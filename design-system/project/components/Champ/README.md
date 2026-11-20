Champ de saisie avec libellé toujours visible, haut de 48px, texte en 16px.

- Le libellé reste au-dessus du champ ; le texte d’exemple ne le remplace jamais.
- Le texte saisi fait 16px : en dessous, iOS zoome la page à chaque saisie.
- Choisir le bon clavier : `inputmode="decimal"` pour une profondeur, `type="email"` pour un e-mail.
- Une erreur (`n-champ--erreur`) dit ce qui ne va pas et donne un exemple correct, avec une icône : la couleur seule ne suffit pas.
- La recherche (`n-recherche`) est arrondie ; posée sur la carte, ajouter `n-recherche--carte`.
- Hors ligne, un formulaire reste utilisable : la saisie est gardée sur l’appareil et envoyée plus tard (voir HorsLigne).
