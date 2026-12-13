"""Un CSV de relecture lu une fois par version du fichier (audit F-P5) : sans cela, chaque fiche relisait les mêmes CSV
d'attributs, soit 24 millions de lignes et plus de la moitié du temps de construction."""
_CACHE = {}


def une_fois(lecteur, *autres):
    """`lecteur()` tant qu'aucun de ses fichiers ne change (chemin, date, taille) : ses chemins par défaut, plus `autres` (les
    chemins qu'il lit sans les prendre en argument). L'admin modifie ces CSV en marche : une écriture invalide la lecture
    gardée. Le résultat est partagé : les appelants le lisent sans le modifier."""
    chemins = [*(lecteur.__defaults__ or ()), *autres]
    cle = tuple((str(p), *((s.st_mtime_ns, s.st_size) if (s := p.stat() if p.exists() else None) else ())) for p in chemins)
    gardee = _CACHE.get((lecteur.__module__, lecteur.__qualname__))
    if gardee is None or gardee[0] != cle:
        gardee = _CACHE[(lecteur.__module__, lecteur.__qualname__)] = (cle, lecteur())
    return gardee[1]
