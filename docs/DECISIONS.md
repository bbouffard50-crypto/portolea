# Décisions d'architecture

## D001 — Zone pilote Antilles (2026-11-20)
Le MVP cible les Antilles plutôt que la Méditerranée ou la Bretagne : le fondateur y a 20 ans de navigation et dispose déjà d'un corpus vérifié (649 points GPS, guides par zone). Provenance conservée en interne, attribution OSM/GeoNames sur une page Crédits globale, pas sur chaque fiche.

## D002 — Schéma lieux, zones et import idempotent (2026-11-20)
Chaque `place` est rattaché à une `zone` hiérarchique générique (pays › région › archipel › île › commune), valable aux Antilles comme en Méditerranée (France › PACA › Cannes) ; le pays ISO est porté par la zone. Le rattachement des points Antilles vient de `data/raw/caraibes/zones-points.csv`, relu par le fondateur. Clé d'import stable `ext_key` + `source_hash` : un réimport sans changement n'écrit rien. Géométrie `geometry(Point, 4326)` nullable avec `coord_status` ('ok'/'nc') pour créer un lieu avant de le géoréférencer. Pas de blocage par licence : mouillages et ports sont des faits ; `source` facultative, utilisée seulement pour la page Crédits (attribution OSM/GeoNames).

## D003 — Arborescence et URL multilingues (2026-11-20, proposé, à valider)
Un domaine, un sous-dossier par langue (`/fr/`, `/en/`…), chemin `/{lg}/{pays}/{zone}/{spot}/` à profondeur fixe, plus des hubs `/{lg}/{bassin}/` et `/{lg}/{pays}/{zone}/{type}/`. Pays, zones à exonyme et segments de type sont traduits ; le nom propre du spot ne l'est pas. Slugs ASCII (translittération pour les alphabets non latins), chemins stockés par langue avec 301 depuis les anciens. Une langue n'est publiée que traduite ; `hreflang` réciproque + `x-default` anglais, `canonical` vers soi, aucune redirection automatique par IP. Détails dans `docs/ARBORESCENCE.md`.

## D004 — Outil d’administration (2026-11-20, validé)
Admin web séparée du site public (Astro + MapLibre + Supabase, Cloudflare Pages sur `admin.<domaine>`) : carte des lieux, édition, ajout unitaire ou par CSV, file des positions à vérifier, historique avec retour arrière, archivage sans suppression définitive. Sécurité en couches : Cloudflare Access (code e-mail) devant l'admin, compte Supabase sur invitation avec double authentification obligatoire, droits appliqués par la base (RLS, rôles `admin`/`editeur`), journal d'audit par trigger et sauvegarde quotidienne. Détails dans `docs/ADMIN.md`.

## D005 — Site communautaire (2026-11-20, validé)
Comptes membres gratuits (Supabase Auth, e-mail vérifié, captcha), profil minimal. Les membres suggèrent des lieux et des modifications sans jamais écrire directement sur une fiche : tout passe par une file de modération dans l'admin. Avis et commentaires (même objet, note facultative) publiés après filtre automatique, relus d'abord pour les nouveaux comptes ; photos validées, EXIF supprimés, licence cédée par les CGU. Itinéraires privés par défaut (préparation, souvenir, GPX), jamais de position en temps réel. MVP : comptes, avis, photos, suggestions, signalement, modération ; itinéraires en phase 2. Détails dans `docs/COMMUNAUTE.md`.
