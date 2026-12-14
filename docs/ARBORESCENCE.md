# Arborescence du site (proposition D003)

## URL
Un seul domaine, un sous-dossier par langue (code ISO 639-1 : `fr`, `en`, `es`, `it`, `de`, `nl`, `pt`… ; variante régionale seulement si le contenu diffère, ex. `pt-br`). Chaque langue a son propre chemin traduit.

```
/{lg}/                                       Home
/{lg}/{bassin}/                              Hub bassin (Antilles, Méditerranée…)
/{lg}/{bassin}/{type}/                       Hub « mouillages des Antilles »
/{lg}/{pays}/                                Fiche pays
/{lg}/{pays}/{zone}/                         Fiche île (ou commune, archipel, région)
/{lg}/{pays}/{zone}/{spot}/                  Fiche spot
```

| | FR | EN | ES | IT |
|---|---|---|---|---|
| Pays | `/fr/grenade/` | `/en/grenada/` | `/es/granada/` | `/it/grenada/` |
| Île | `/fr/grenade/carriacou/` | `/en/grenada/carriacou/` | `/es/granada/carriacou/` | `/it/grenada/carriacou/` |
| Hub type | `…/carriacou/mouillages/` | `…/carriacou/anchorages/` | `…/carriacou/fondeaderos/` | `…/carriacou/ancoraggi/` |
| Spot | `…/carriacou/tyrrel-bay/` | `…/carriacou/tyrrel-bay/` | `…/carriacou/tyrrel-bay/` | `…/carriacou/tyrrel-bay/` |
| Commune | `/fr/france/cannes/port-pierre-canto/` | `/en/france/cannes/port-pierre-canto/` | `/es/francia/cannes/…` | `/it/francia/cannes/…` |

Règles :
- **Ce qui se traduit :** bassin, pays, zones qui ont un exonyme (Grenade/Grenada, Sainte-Lucie/Saint Lucia, Corse/Corsica), segment de type. **Ce qui ne se traduit pas :** le nom propre du spot (on cherche « Tyrrel Bay », pas sa traduction) ; il reste identique dans toutes les langues sauf exonyme établi.
- **Slugs :** minuscules ASCII, tirets, sans accents. Un nom propre garde tous ses mots (`anse-a-la-barque`) ; l’élision devient un tiret (`l-esterre-bay`), le possessif anglais disparaît (`nelsons-dockyard`). Les langues à alphabet non latin (ru, el, zh, ja, ar…) utilisent la translittération latine : liens partageables et stables.
- **Pas de mot-clé de type dans le slug du spot :** le mot « mouillage » vit dans le titre, le H1 et le hub de type ; un spot reclassé ne change pas d'URL.
- **Profondeur :** `{zone}` = zone la plus précise (île, commune ; à défaut archipel ou région). L'archipel n'entre pas dans le chemin : il est dans le fil d'Ariane et a sa propre fiche.
- **Île principale :** une île qui porte le nom de son pays partage la page du pays, et ses lieux sont directement dessous : `/fr/dominique/prince-rupert-bay/`, pas `/fr/dominique/dominique/…`. 14 pays sont dans ce cas. Le repère qui désigne une île n'a pas de page à lui : c'est la fiche de l'île.
- **Unicité :** chemin unique par langue ; collision → suffixe du niveau parent (`great-guana-cay-exumas` / `great-guana-cay-abacos`). Les slugs de bassin et de pays partagent le même niveau : contrôle d'unicité à la génération.
- **Stabilité :** aucun identifiant numérique dans l'URL ; tout ancien chemin reste en base et répond en 301 vers le chemin canonique.
- **Saint-Martin :** une fiche par pays (`/fr/saint-martin/…`, `/fr/sint-maarten/…`), liées entre elles.
- **Racine `/` :** page `x-default` (choix de langue, contenu en anglais). Jamais de redirection automatique selon l'IP ou la langue du navigateur (Googlebot explore depuis les États-Unis) ; au plus un bandeau « Disponible en français ».
- **Pages vides :** une île sans mouillage ni port (146 sur 229 aujourd'hui) n'est pas indexée ; elle figure sur la fiche de l'archipel ou du pays. Un hub de type n'existe qu'à partir de 3 spots.

## Home (construite : `site/`, D007, refondue D060)
- En-tête : marque et baseline, Destinations · Itinéraire · Préparer · Qui sommes-nous (icônes seules de 900 à 1 279 px), langue, connexion ; sous 900 px un menu `<details>` sans JavaScript (les quatre liens, Contact, Créer un compte). Le champ de recherche de l'en-tête existe sur toutes les pages ; sur l'accueil, `accueil.js` ne le montre qu'une fois le héros passé.
- Héros en deux colonnes : H1 en grand (« Guide nautique des Antilles : où mouiller ce soir ? »), accroche, une pilule de recherche à suggestions (`recherche.js`), deux entrées (toutes les destinations, préparer un itinéraire), chiffres (mouillages, ports et marinas, pays), mosaïque de trois photos de couverture de trois pays, créditées, liées à leur fiche (`site/contenu/accueil-photos.json`, sinon les mouillages les mieux classés qui ont une couverture). Sur téléphone : titre, une photo 16:10, puis la recherche.
- « Choisir une destination » : huit cartes-photo (`donnees.DESTINATIONS_ACCUEIL` : nom, mouillages, ports, photo choisie ou celle du mouillage le mieux classé de la zone), bouton vers `/fr/antilles/`, index « Par région » replié qui lie les 31 pays. Rail à défilement sur téléphone, grille 4 × 2 dès 900 px.
- « Les mouillages les mieux notés des Antilles » : les cinq premiers du bassin (D045) en cartes : rang, Portolea score, photo de couverture ou planche de carte dessinée à l'assemblage (`site/carte_affiche.py`, trait de côte de `site/contenu/cotes.json`), lien vers le classement complet.
- « Avant de partir » : quatre tuiles-questions vers les ancres du guide `/fr/preparer-sa-croisiere/`.
- « Ce que vous dit chaque fiche » : bande sombre, quatre points (ancre, vent, règles, à terre), photo de Tyrrel Bay avec une carte d'exemple compacte (rose d'abri, fond, tenue, bouées), bouton vers la fiche.
- « Écrit par ceux qui naviguent » : portrait du fondateur, trois engagements (repris de Qui sommes-nous), Proposer un lieu, Qui sommes-nous, Questions fréquentes. Puis l'avertissement de navigation.
- Plus de carte interactive sur l'accueil (elle a sa page `/fr/carte/`, lot B ; le héros y mène par « Explorer la carte »), plus de mini-fiche ni de bouton Enregistrer (D020 révisée), plus de panneau itinéraire (le générateur a sa page), aucune date des données (page Crédits seulement, CLAUDE.md §8).
- Données structurées : Organization (logo, réseaux, fondateur), WebSite, WebPage (image principale), ItemList des cinq mieux notés ; `og:image` et préchargement de la photo du héros. Les FAQPage vivent sur `/fr/questions-frequentes/` et `/fr/preparer-sa-croisiere/`.
- Pas d'emplacement publicitaire sur l'accueil : la publicité va sur les fiches.

## Carte des Antilles (`/fr/carte/`, construite : `site/page_carte.py`, D060 lot B)
- Une barre fine (H1 « Carte des Antilles », une phrase), puis la carte MapLibre des zones sur toute la hauteur de l'écran sous l'en-tête (`carte-zones.js`, fond `antilles.pmtiles`) : les pays nommés de loin, les îles de près, le survol allume un nom, un clic ou un toucher ouvre sa page. La page est la carte : molette et doigt la manient directement.
- Les zones (nom, page, niveau, centre) viennent de `/assets/zones.json` (`page_zone.zones_carte`, une version par langue). Sous la carte, pour les robots et le clavier, l'annuaire des régions de `/fr/antilles/`. Liée depuis le héros de l'accueil, le menu du téléphone et le pied.
- Bibliothèques (MapLibre GL, pmtiles, basemaps Protomaps) servies par le site depuis `/assets/vendor/` (`etl/vendor.py`) : aucune ressource extérieure.

## Pages hors hiérarchie
`/{lg}/carte/` (D060 lot B), `/{lg}/recherche/`, `/{lg}/itineraires/` et `/{lg}/itineraires/nouveau/`, `/{lg}/compte/` (`connexion/`, `inscription/`), `/{lg}/preparer-sa-croisiere/`, `/{lg}/questions-frequentes/`, `/{lg}/qui-sommes-nous/`, `/{lg}/contact/`, `/{lg}/avertissement/`, `/{lg}/credits/` (D060 : les quatre dernières et le guide sont des pages fixes ; D108 : guide, questions fréquentes, itinéraire, carte et qui sommes-nous ont une adresse traduite, `/en/plan-your-cruise/`, `/en/faq/`, `/en/itineraries/new/`, `/en/map/`, `/en/about-us/`…, les autres gardent leur segment français), `/{lg}/conditions/`, `/{lg}/confidentialite/`, `/{lg}/mentions-legales/` (à construire).

## Fiche île
- Fil d'Ariane (pays › archipel › île), carte de l'île avec ses spots.
- Spots groupés par type : mouillages, ports/marinas, plongée.
- L'essentiel de l'île : port d'entrée et formalités, monnaie, VHF utiles, où faire eau/carburant/courses.
- Histoire, culture et activités : sites et forts, musées, fêtes, plongée, randonnées.
- Îles voisines de l'archipel. Liens affiliés contextuels (location de bateau, hébergement, voiture), mention « lien affilié ».

## Fiche spot (première fiche construite : Tyrrel Bay, `site/`, D008 à D010)
- Fiches automatiques (D011) : les 215 autres escales placées, tirées des guides ; mêmes blocs, sauf ceux qui n'ont pas de source, plus « L'escale » (passage du guide) et « Dans le secteur ».
- Pages de destination (`site/page_zone.py`) : pays, région, archipel, île (sans hub de type depuis D058), annuaire `/fr/antilles/`.
- En-tête : fil d'Ariane, galerie de photos libres (crédit sur chaque photo ; sur téléphone, en tête de page), type, nom, île et date de vérification, badges (port d'entrée, position vérifiée ou approximative), résumé, coordonnées à copier avec la mention « repère, pas un point d'approche », actions (enregistrer, partager, donner un avis). Sans photo, la carte prend la place de la galerie.
- Sur la carte : carte interactive (fond OSM hébergé, repères par catégorie avec filtres, zoom, plein écran) ; la carte fixe reste affichée sans JavaScript.
- Avant d'entrer : règles et formalités, parc marin, consignes d'arrivée.
- Le mouillage : rose d'abri par secteur de vent, fond, tenue, profondeur, bouées et tarifs, quai, VHF.
- Services à flot : un encadré par opérateur (carburant, eau, levage, tarifs, VHF, téléphone). Pour un port ou une marina : places visiteurs et tirant d'eau en plus.
- À terre : courses, restaurants, laverie, transports, location.
- À voir, à faire : histoire et culture (forts, villages, chantiers traditionnels), activités (plongée, snorkeling, randonnée), avec la distance, une photo ou à défaut un extrait de carte.
- En vidéo : trois vidéos YouTube récentes au plus, vignette et lien ; le lecteur ne se charge qu'au clic.
- Préparer votre escale : liens affiliés de la zone (location de bateau, hébergement, activités).
- Mouillages et ports à proximité (6 au plus, à moins de 10 M), puis lien vers la fiche île.
- Avis et photos des marins, questions fréquentes, lien « proposer une modification », avertissement de navigation.
- Colonne sur ordinateur : « En bref », puis l'emplacement publicitaire 300 × 600.
- Publicité : 300 × 250 après les services et après les voisins, 300 × 600 dans la colonne ; rien avant les règles et le mouillage.
- Aucune source de données affichée (page Crédits globale) ; seules les photos portent leur crédit, que leur licence exige.

## SEO multilingue
- **Une langue n'est publiée que si elle est traduite :** libellés d'interface + description de la page. Pas de page en allemand avec un corps en français ; ces pages seraient vues comme du contenu dupliqué. Une langue absente n'apparaît ni dans le `hreflang` ni dans le sitemap.
- **`hreflang`** sur chaque page vers toutes ses versions publiées + `x-default` (version anglaise), réciproque, dans le `<head>` et dans les sitemaps.
- **`canonical`** vers soi-même dans sa langue (jamais vers la version française).
- **`<html lang>`**, `title` (≤ 60 car.) et `meta description` (≤ 155 car.) traduits et uniques ; modèles par type, ex. « Mouillage de Tyrrel Bay, Carriacou — fond, abri, services ».
- **Sitemaps :** index `/sitemap.xml` → un fichier par langue et par pays, avec `lastmod` = date de mise à jour réelle des données.
- **Données structurées :** JSON-LD `BreadcrumbList` (traduit) + `Place` avec `geo`, `address.addressCountry`, `containedInPlace` (île › pays).
- **Liens internes :** fil d'Ariane, spots à proximité, îles voisines, hubs de type ; sélecteur de langue qui pointe vers la même page traduite, pas vers la home.
- **Technique :** pages statiques (Astro) régénérées seulement si la donnée change (hash), URL en minuscules avec slash final, paramètres de filtre en `noindex`, Core Web Vitals mobiles (Lighthouse ≥ 90).
- **Nouveaux pays :** la hiérarchie `zone` absorbe la Méditerranée sans changer de schéma d'URL ; ajouter une langue = ajouter des traductions, pas du code.

## Impact sur le schéma (à faire après validation)
- `zone_translations` et `place_translations` (langue, nom, description, `title`, `meta_description`).
- `type_translations` pour les segments de hub (`mouillages`, `anchorages`…).
- Table `url_path` (entité, langue, chemin, `canonical` booléen) : la ligne canonique sert le routage, les anciennes répondent en 301. Unicité `(langue, chemin)`.
- `zone_attributes` pour l'encadré « l'essentiel » de la fiche île.
