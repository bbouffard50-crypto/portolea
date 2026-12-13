"""Les fichiers du site pendant la construction, gardés sur disque plutôt qu'en mémoire (audit P-E1).

`build.assembler()` rend un dictionnaire {chemin : texte} que tout le reste lit (traduction, en-têtes, tests, écriture de
dist/). En mémoire, il occupait l'essentiel des 2,7 Go de la construction pour 1 105 lieux : à 50 000 lieux, aucun ordinateur
ne suit. `Fichiers` a la même interface ; un texte long y est écrit dans un dossier temporaire et relu à la demande, seuls
les chemins (et les textes courts) restent en mémoire.
"""
import shutil
import tempfile
import weakref
from collections.abc import MutableMapping
from pathlib import Path

COURT = 4096  # caractères : en dessous, le texte reste en mémoire


class _SurDisque:
    __slots__ = ("nom",)

    def __init__(self, nom):
        self.nom = nom


class Fichiers(MutableMapping):
    """{chemin : texte}, l'ordre d'insertion gardé comme un dict ; les textes longs vivent dans un dossier temporaire,
    effacé avec l'objet."""

    def __init__(self, depart=()):
        self._dossier = Path(tempfile.mkdtemp(prefix="portolea-construction-"))
        self._fin = weakref.finalize(self, shutil.rmtree, self._dossier, True)
        self._valeurs, self._n = {}, 0
        self.update(depart)

    def __setitem__(self, chemin, texte):
        if isinstance(texte, str) and len(texte) > COURT:
            ancien = self._valeurs.get(chemin)
            if isinstance(ancien, _SurDisque):
                nom = ancien.nom  # réécrit en place
            else:
                self._n += 1
                nom = str(self._n)
            with open(self._dossier / nom, "w", encoding="utf-8", newline="") as f:  # fins de ligne gardées telles quelles
                f.write(texte)
            texte = _SurDisque(nom)
        else:
            self._effacer(chemin)
        self._valeurs[chemin] = texte

    def __getitem__(self, chemin):
        v = self._valeurs[chemin]
        if not isinstance(v, _SurDisque):
            return v
        with open(self._dossier / v.nom, encoding="utf-8", newline="") as f:
            return f.read()

    def __delitem__(self, chemin):
        self._effacer(chemin)
        del self._valeurs[chemin]

    def _effacer(self, chemin):
        v = self._valeurs.get(chemin)
        if isinstance(v, _SurDisque):
            (self._dossier / v.nom).unlink()

    def __contains__(self, chemin):
        return chemin in self._valeurs

    def __iter__(self):
        return iter(self._valeurs)

    def __len__(self):
        return len(self._valeurs)

    def copier_vers(self, chemin, cible):
        """Écrit le fichier `chemin` en `cible` sans le charger en mémoire s'il est sur disque."""
        v = self._valeurs[chemin]
        if isinstance(v, _SurDisque):
            shutil.copyfile(self._dossier / v.nom, cible)
        else:
            with open(cible, "w", encoding="utf-8", newline="") as f:
                f.write(v)
