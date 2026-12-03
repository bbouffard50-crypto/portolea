# Vidéo de lancement (36 s, carré 1080 et vertical 1080 × 1920)

Montage à partir de captures du vrai site (`dist/` servi en local), sans image inventée. Scénario : `docs/CAMPAGNE-CONTENUS.md` §3 bis.

1. Servir `dist/` : `python3 -m http.server 8765 --bind 127.0.0.1` depuis `dist/`.
2. Captures (`node cdp.mjs <plan.json>`, Chrome sans fenêtre) : accueil, fiche de Carlisle Bay, calendrier de Terre-de-Haut,
   score de Petite Grenade, itinéraire « Les Grenadines », cinéma 3D enregistré en continu (`screencast`). Vertical : cadre
   téléphone 540 × 960 à ×2, sauf le cinéma (1080 × 1920 à ×1, plus net).
3. Composition : `compose.html?fmt=carre|vert&t=<s>` rend une image exacte ; `python3 mkplan.py <plan> <fmt> all <motif> 30 36`
   puis `node cdp.mjs` rend les 1 080 images ; ffmpeg (paquet `imageio-ffmpeg`) encode en H.264.
Sorties : `data/campagne/video/` (hors Git).
