"""Identifiant stable des lieux (D103) : un UUID déterministe, calculé depuis la clé d'origine du lieu.

La clé (`ext_key`) dit d'où vient le lieu (« caraibes-gps/4.14/Wallilabou Bay », « osm/n123 ») et peut changer quand la
source change. L'identifiant, lui, ne change pas : c'est lui que la base (table `lieux`, colonne `lieu_id` des avis, photos,
suggestions, lieux sauvegardés et bases des loueurs) et l'app mobile utilisent. Quand une clé change, une ligne de
`data/ref/lieux-alias.csv` (cle = nouvelle clé, origine = ancienne) garde l'identifiant ; sans elle, la nouvelle clé serait
un nouveau lieu et les contributions resteraient sur l'ancien.
"""
import csv
import functools
import uuid
from pathlib import Path

ESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://portolea.com/lieux")
ALIAS = Path(__file__).resolve().parent.parent / "data" / "ref" / "lieux-alias.csv"


@functools.lru_cache(maxsize=1)
def alias():
    """{nouvelle clé: clé d'origine}, chaînes suivies jusqu'à la première clé."""
    with open(ALIAS, encoding="utf-8", newline="") as f:
        brut = {r["cle"]: r["origine"] for r in csv.DictReader(f)}
    res = {}
    for cle in brut:
        vues, o = {cle}, brut[cle]
        while o in brut:
            if o in vues:
                raise ValueError(f"alias en boucle : {cle}")
            vues.add(o)
            o = brut[o]
        res[cle] = o
    return res


def identifiant(cle):
    """L'UUID (texte) du lieu dont la clé actuelle est `cle`."""
    return str(uuid.uuid5(ESPACE, alias().get(cle, cle)))
