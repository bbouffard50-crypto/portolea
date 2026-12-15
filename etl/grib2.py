"""Lecture d'un message GRIB2 de la NOAA (grille régulière latitude-longitude, valeurs en JPEG 2000, gabarit 5.40).

Un fichier GRIB2 est une suite de messages ; l'index `.idx` publié à côté donne l'octet où chaque champ commence, ce qui
permet de ne télécharger qu'un champ par plage d'octets (D111). Le champ est une image JPEG 2000 des seuls points où le
modèle calcule (la mer, pour les vagues) ; la section 6 (bitmap) dit lesquels. Pillow (OpenJPEG) décode l'image.
"""
import io
import struct

from PIL import Image


def index(texte):
    """Index `.idx` → {« VAR:niveau » : (premier octet, dernier octet ou None pour le dernier message)}."""
    lignes = [l.split(":") for l in texte.splitlines() if l.strip()]
    res = {}
    for i, l in enumerate(lignes):
        debut = int(l[1])
        fin = int(lignes[i + 1][1]) - 1 if i + 1 < len(lignes) else None
        res[f"{l[3]}:{l[4]}"] = (debut, fin)
    return res


class Champ:
    """Un message GRIB2 décodé : `valeur(lat, lon)` en unités du champ, ou None hors du modèle (terre)."""

    def __init__(self, octets):
        if octets[:4] != b"GRIB" or octets[7] != 2:
            raise ValueError("pas un message GRIB2")
        sections, p = {}, 16
        while octets[p:p + 4] != b"7777":
            longueur = struct.unpack(">I", octets[p:p + 4])[0]
            sections[octets[p + 4]] = octets[p:p + longueur]
            p += longueur
        s3, s5, s6, s7 = sections[3], sections[5], sections[6], sections[7]
        if struct.unpack(">H", s3[12:14])[0] != 0:
            raise ValueError("grille non régulière")
        self.ni, self.nj = struct.unpack(">II", s3[30:38])
        self.lat1 = struct.unpack(">i", s3[46:50])[0] / 1e6
        self.lon1 = struct.unpack(">i", s3[50:54])[0] / 1e6
        self.di, self.dj = (x / 1e6 for x in struct.unpack(">II", s3[63:71]))
        if s3[71] & 0b11000000:  # balayage : colonnes vers l'est, lignes du nord au sud
            raise ValueError("balayage inattendu")
        if struct.unpack(">H", s5[9:11])[0] != 40:
            raise ValueError("valeurs non codées en JPEG 2000")
        reference = struct.unpack(">f", s5[11:15])[0]
        echelle_binaire, echelle_decimale = struct.unpack(">hh", s5[15:19])
        bits = s5[19]
        self.bitmap = s6[6:] if s6[5] == 0 else None
        image = Image.open(io.BytesIO(s7[5:]))
        decalage = (16 if image.mode.startswith("I;16") else 8) - bits  # Pillow étale les valeurs sur 16 (ou 8) bits
        self.reference, self.facteur, self.diviseur = reference, 2.0 ** echelle_binaire, 10.0 ** echelle_decimale
        self.brut, self.decalage = image.getdata(), decalage  # décodé à la demande : 1 M de points, quelques centaines utiles
        # Rang, parmi les points calculés, du premier point de chaque octet du bitmap.
        if self.bitmap is not None:
            self.rangs, n = [], 0
            for octet in self.bitmap:
                self.rangs.append(n)
                n += bin(octet).count("1")

    def valeur(self, lat, lon):
        i = round((lon % 360 - self.lon1) / self.di) % self.ni
        j = round((self.lat1 - lat) / self.dj)
        if not 0 <= j < self.nj:
            return None
        k = j * self.ni + i
        if self.bitmap is not None:
            octet = self.bitmap[k >> 3]
            if not (octet >> (7 - (k & 7))) & 1:
                return None
            k = self.rangs[k >> 3] + bin(octet >> (8 - (k & 7))).count("1")
        return (self.reference + (self.brut[k] >> self.decalage) * self.facteur) / self.diviseur
