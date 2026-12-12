"""Instantané du dépôt pour l'admin sur Cloudflare (D096, lot 1), pris au déploiement (copier.sh) : noms et adresses des
lieux, libellés de la file, valeurs du fondateur sur les critères des avis, photos d'avis déjà sur une fiche.
Écrit genere/instantane.json, importé par worker.js (jamais servi tel quel)."""
import importlib.util
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
spec = importlib.util.spec_from_file_location("admin_serveur", ICI.parent / "serveur.py")
serveur = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serveur)
import attributs_mouillage  # noqa: E402  (site/, mis sur le chemin par serveur.py)
import moderation  # noqa: E402
import referentiel  # noqa: E402

SITE = "https://portolea.com"


def instantane():
    zones, lieux = serveur.imp.load()
    d = serveur.donnees.charger()
    criteres = {c for c, *_ in referentiel.CRITERES}
    galeries = json.loads(moderation.GALERIES.read_text(encoding="utf-8")) if moderation.GALERIES.exists() else {}
    return {
        "site": SITE,
        "lieux": {x["ext_key"]: [x["nom"], d["chemins_lieux"].get(x["ext_key"])] for x in lieux},
        "libelles": moderation.libelles(),
        "fondateur": {k: f for k, v in attributs_mouillage.corrections().items() if (f := {c: x for c, x in v.items() if c in criteres})},
        "photos_sur_fiche": sorted({g["avis_photo"] for v in galeries.values() for g in v if g.get("avis_photo")}),
    }


if __name__ == "__main__":
    (ICI / "genere").mkdir(exist_ok=True)
    (ICI / "genere/instantane.json").write_text(json.dumps(instantane(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
