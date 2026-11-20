Rose des vents à huit secteurs qui montre d’un coup d’œil de quels vents un mouillage protège.

- Un secteur plein (`lagon`) : le mouillage est abrité quand le vent vient de cette direction. Un secteur pâle : il est exposé.
- Le dessin ne va jamais seul : la légende écrit la même chose en mots (« Abrité des vents de N à SE ») et le SVG porte un `aria-label` complet.
- Abrité et exposé se distinguent par la clarté, pas par une paire rouge/vert.
- Huit secteurs, pas seize : la donnée de terrain n’est pas plus précise que cela.
- Cardinaux traduits : N, E, S, O en français ; N, E, S, W en anglais.
- Donnée fournie : la liste des secteurs abrités (`data-abrite="N NE E SE"`). Sans donnée, ne pas afficher de rose vide : écrire « Abri non confirmé ».
