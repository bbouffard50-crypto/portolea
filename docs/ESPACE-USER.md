# Espace membre et connexion par un tiers (D038)

Décision du fondateur (25/11/2026) : **pas de mot de passe sur Portolea**. On se connecte et on s'inscrit uniquement
par un compte existant : Google, Facebook, Microsoft, LinkedIn. TikTok est écarté pour l'instant (décision du fondateur, 25/11). Amende D005 (e-mail + mot de passe, lien magique, Apple).

## 1. Architecture (0 €)
- **Supabase Auth** (offre gratuite, 50 000 utilisateurs actifs par mois) : fournisseurs Google, Facebook, Azure (Microsoft), LinkedIn (OIDC)
  natifs. Base PostgreSQL + RLS (D005). Le site reste statique : `site/assets/compte.js` parle à l'API REST de Supabase
  (`/auth/v1`, `/rest/v1`) par `fetch`, sans bibliothèque (≈ 6 ko).
- Configuration au build : `PORTOLEA_SUPABASE_URL`, `PORTOLEA_SUPABASE_CLE` (clé *anon*, publique par nature, protégée par RLS),
  `PORTOLEA_FOURNISSEURS` (défaut `google,facebook,azure,linkedin_oidc`), lues dans l'environnement puis dans `.env`. Sans ces variables, les pages s'affichent en démo :
  les boutons expliquent que la connexion n'est pas encore activée.
- Flux : bouton → `GET {supabase}/auth/v1/authorize?provider=…&redirect_to={site}/fr/compte/&scopes=…` → retour avec les jetons
  dans le fragment (`#access_token=…`, jamais envoyés au serveur du site) → `compte.js` les garde dans `localStorage`
  (`portolea.session`), lit `/auth/v1/user`, puis le profil. Rafraîchissement par `grant_type=refresh_token` ; déconnexion par `/auth/v1/logout`.

## 2. Permissions demandées aux fournisseurs (minimum utile)
| Fournisseur | Scopes demandés | Reçu | Gardé par Portolea |
|---|---|---|---|
| Google | `openid email profile` | id, e-mail vérifié, nom, photo | e-mail, nom → pseudo proposé |
| Facebook | `public_profile email` (accès standard, sans revue) | id, nom, photo, e-mail | e-mail, nom → pseudo proposé |
| Microsoft (Azure, locataire `common`) | `openid email profile` | id, e-mail, nom | e-mail, nom → pseudo proposé |
| LinkedIn (OIDC) | `openid profile email` | id, e-mail, nom, photo | e-mail, nom → pseudo proposé |

Jamais demandé : amis, contacts, publications, anniversaire, genre, localisation, droit de publier. La photo de profil du
fournisseur n'est **pas** stockée : le membre peut la reprendre d'un clic (URL copiée dans son profil), sinon initiales.
Le jeton du fournisseur n'est pas conservé (Supabase ne le stocke pas ; `compte.js` l'ignore).
Un même e-mail chez deux fournisseurs = un seul compte (fusion automatique par Supabase si l'e-mail est vérifié) ;
« Connexions » permet de lier un second fournisseur (`/auth/v1/user/identities/authorize`).

## 3. Inscription et cadre légal
Le passage par un tiers crée l'utilisateur Supabase avant tout consentement. Le consentement est donc recueilli **au retour**,
quel que soit le point d'entrée (connexion ou inscription), par l'étape « Finaliser votre inscription » de `/fr/compte/` :
1. pseudo (proposé depuis le nom reçu, modifiable, 3–30 caractères, unique) ; langue ;
2. case obligatoire « J'ai lu et j'accepte les Conditions d'utilisation et la Politique de confidentialité » (liens) et
   « J'ai 15 ans ou plus » (âge du consentement numérique en France) ;
3. case facultative, décochée : « Me prévenir par e-mail quand on répond à mes avis » (opt-in, RGPD).
Tant que la ligne `profils` n'existe pas avec `cgu_version` = version courante, le membre ne peut rien écrire (RLS).
Chaque acceptation est journalisée dans `consentements` (document, version, date) : preuve du consentement, sans adresse IP.
Nouvelle version des CGU → la case réapparaît à la connexion suivante.
CGV : Portolea ne vend rien au membre (publicité + affiliation) ; des CGV ne seront nécessaires qu'avec une offre payante.

## 4. Espace membre `/fr/compte/` — fonctions
Non indexé (robots.txt). Onglets, dans l'ordre d'usage :

**MVP (avec avis et photos, CLAUDE.md §11)**
1. **Vue d'ensemble** : compteurs (avis, photos, lieux sauvegardés, itinéraires), rôle (membre / contributeur de confiance), derniers statuts de modération.
2. **Mes avis et commentaires** : liste par lieu, statut (publié / en relecture / refusé avec motif), modifier, supprimer.
3. **Mes photos** : vignettes, statut, supprimer (une photo publiée reste sous licence cédée ; la suppression la retire de la fiche).
4. **Lieux sauvegardés** : listes nommées (« Prochaine croisière », « À plonger »…), voir sur la carte, export GPX des repères (avec l'avertissement §8).
5. **Mes itinéraires** : créés dans l'espace, privés par défaut (COMMUNAUTE.md).
6. **Mes suggestions** : ajouts et modifications de lieux proposés, statut.
7. **Profil** : pseudo, langue, bateau (facultatif : nom, type, longueur, **tirant d'eau** → les fiches signalent les mouillages trop peu profonds), unités (m/ft, nœuds).
8. **Connexions** : fournisseurs liés, lier un autre, se déconnecter partout.
9. **Données et confidentialité** : consentements acceptés (version, date), e-mails choisis, **exporter mes données** (JSON, RGPD art. 20), **supprimer mon compte**.

**Phase 2**
10. **Carnet d'escales** : « J'y étais » avec date → carte personnelle de ses mouillages ; alimente l'affluence par saison de façon anonyme (compteur, jamais le membre).
11. **Alertes** : nouvel avis ou photo sur un lieu sauvegardé ; météo d'un lieu sauvegardé (D017).
12. **Signalements envoyés** et leurs suites (DSA).
13. **Hors-ligne** : télécharger une île (fiches + fond de carte) dans la PWA.
14. **Confiance** : progression vers « contributeur de confiance », badge sur les avis.
15. **Parrainage** d'un équipier (lien) et bateau partagé entre plusieurs membres.

## 5. Suppression du compte
Bouton dans « Données et confidentialité » → confirmation (ce qui est supprimé, ce qui reste) → fonction SQL
`supprimer_mon_compte()` (security definer, supprime `auth.users` pour `auth.uid()`). Cascades :
- supprimés : profil, consentements, lieux sauvegardés, itinéraires privés, préférences ;
- conservés, anonymisés « membre supprimé » : avis, commentaires et photos publiés (licence cédée, COMMUNAUTE.md) ;
  le membre peut auparavant supprimer ses avis et photos un par un.
Sans délai de rétractation : la suppression est immédiate (pas de sauvegarde côté Portolea au-delà des sauvegardes techniques Supabase, 7 jours).

## 6. Schéma
`db/migrations/002_comptes.sql` : `profils` (id = auth.users, pseudo unique, langue, bateau en JSON, unités, avatar_url,
cgu_version, role), `consentements` (membre, document, version, date), `listes` et `lieux_sauvegardes`
(liste, ext_key du lieu, note), RLS « chacun ses lignes », `supprimer_mon_compte()`. Les tables d'avis, photos, suggestions,
itinéraires (COMMUNAUTE.md) référenceront `profils(id)` en `ON DELETE SET NULL`.

## 7. Mise en place (fondateur, une fois)
Pas à pas dans `docs/SUPABASE.md` ; contrôle par `python3 site/verifier_supabase.py`.
