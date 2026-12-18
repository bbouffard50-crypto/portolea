"""Fichiers GeoJSON de Gemini (schéma 1.2.0 du fondateur, décembre 2026) -> format « zone / places » que lit gemini_bassin.py (D114).

Usage : python3 etl/gemini_geojson.py <bassin> <sortie.json> fichier.geojson …
  Écrit data/raw/<dossier du bassin>/gemini/<sortie.json> : {"bassin", "zones": [{"zone": {"nom", "pays"}, "places": [...]}]}.
  Chaque lieu (Feature) devient une place : nom court (`local_name` sans la parenthèse d'île), type Portolea, pays (préfixe de
  l'identifiant Gemini, `uk` = GB), région / archipel / île d'après la table ZONES (nom de l'île Gemini -> hiérarchie des zones,
  noms officiels pour que noms_zones.py les retrouve sur Wikidata), et les faits traduits vers le référentiel (abri_de, houle_de,
  fond, profondeur, capacité, services…) ; les textes (`hazards`) ne sont pas repris (réponses d'IA sans source).
  Un fichier tronqué par Gemini (JSON invalide) est lu jusqu'à son dernier lieu complet. Deux lieux de même pays et de même type
  à moins de DOUBLON m (les Açores dans le fichier du Portugal et dans le leur) : le premier fichier donné l'emporte.
"""
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bassin  # noqa: E402

DOUBLON = 800  # m, deux lieux de même nom (Horta dans le fichier des Açores et dans celui du Portugal)
PROCHE = 150  # m, deux lieux de noms différents
PAYS ={"uk": "GB", "az": "PT"}  # préfixes Gemini qui ne sont pas le code ISO
TYPES = {"marina": "port_marina", "town_quay": "port_marina", "anchorage": "mouillage", "shelter_cove": "mouillage", "mooring_field": "mouillage"}
SECTEURS = {"N": "N", "NE": "NE", "E": "E", "SE": "SE", "S": "S", "SW": "SO", "W": "O", "NW": "NO"}
FONDS = {"sand": "sable", "mud": "vase", "rock": "roche", "weed": "herbier", "posidonia": "herbier", "coral": "corail"}
SERVICES = {"confirmed": "sur_place", "seasonal": "sur_place", "none": "absent"}  # unreliable : rien
AFFLUENCE = [("extreme", "bonde"), ("very_high", "bonde"), ("high", "plein"), ("moderate", "frequente"), ("low", "quelques")]
NATURES = {"marina": "marina", "town_quay": "quai", "mooring_field": "bouee"}

# Île Gemini (champ `island`, par pays) -> (nom de zone, région, archipel, île). La zone nomme le guide (clé des lieux) ;
# région / archipel / île forment la hiérarchie des pages. Noms français officiels (Wikidata).
ZONES = {
    # Atlantique
    ("PT", "Faial"): ("Açores", "Açores", "", "Faial"), ("PT", "São Miguel"): ("Açores", "Açores", "", "São Miguel"),
    ("PT", "Terceira"): ("Açores", "Açores", "", "Terceira"), ("PT", "Santa Maria"): ("Açores", "Açores", "", "Santa Maria"),
    ("PT", "Pico"): ("Açores", "Açores", "", "Pico"), ("PT", "São Jorge"): ("Açores", "Açores", "", "São Jorge"),
    ("PT", "Graciosa"): ("Açores", "Açores", "", "Graciosa"), ("PT", "Flores"): ("Açores", "Açores", "", "Flores"),
    ("PT", "Corvo"): ("Açores", "Açores", "", "Corvo"), ("PT", "Madère"): ("Madère", "Madère", "", ""),
    ("PT", "Porto"): ("Portugal", "Région Nord", "", ""), ("PT", "Coimbra"): ("Portugal", "Région Centre", "", ""),
    ("PT", "Lisbonne"): ("Portugal", "Lisbonne", "", ""), ("PT", "Setúbal"): ("Portugal", "Alentejo", "", ""),
    ("PT", "Algarve"): ("Portugal", "Algarve", "", ""),
    ("FR", "Ille-et-Vilaine"): ("Bretagne", "Bretagne", "", ""), ("FR", "Côtes-d'Armor"): ("Bretagne", "Bretagne", "", ""),
    ("FR", "Archipel de Bréhat"): ("Bretagne", "Bretagne", "", "Île de Bréhat"), ("FR", "Finistère"): ("Bretagne", "Bretagne", "", ""),
    ("FR", "Presqu'île de Crozon"): ("Bretagne", "Bretagne", "", ""), ("FR", "Archipel des Glénan"): ("Bretagne", "Bretagne", "Archipel des Glénan", ""),
    ("FR", "Île de Groix"): ("Bretagne", "Bretagne", "", "Île de Groix"), ("FR", "Belle-Île-en-Mer"): ("Bretagne", "Bretagne", "", "Belle-Île-en-Mer"),
    ("FR", "Golfe du Morbihan"): ("Bretagne", "Bretagne", "", ""),
    ("FR", "Morbihan"): ("Bretagne", "Bretagne", "", ""), ("FR", "Île de Batz"): ("Bretagne", "Bretagne", "", "Île de Batz"),
    ("FR", "Ouessant"): ("Bretagne", "Bretagne", "", "Ouessant"), ("FR", "Molène"): ("Bretagne", "Bretagne", "Archipel de Molène", "Molène"),
    ("FR", "Île de Sein"): ("Bretagne", "Bretagne", "", "Île de Sein"), ("FR", "Houat"): ("Bretagne", "Bretagne", "", "Houat"),
    ("FR", "Hoëdic"): ("Bretagne", "Bretagne", "", "Hoëdic"), ("FR", "Île-aux-Moines"): ("Bretagne", "Bretagne", "", "Île-aux-Moines"),
    ("FR", "Île d'Arz"): ("Bretagne", "Bretagne", "", "Île-d'Arz"),
    ("FR", "Loire-Atlantique nord"): ("Pays de la Loire", "Pays de la Loire", "", ""),  # rive nord de la Loire (recherche bretagne.geojson)
    # Recherche du 18/12 (data/raw/atlantique/recherche/loire-charente.geojson) : de la Loire à la Gironde
    ("FR", "Loire-Atlantique"): ("Pays de la Loire", "Pays de la Loire", "", ""), ("FR", "Vendée"): ("Pays de la Loire", "Pays de la Loire", "", ""),
    ("FR", "Île de Noirmoutier"): ("Pays de la Loire", "Pays de la Loire", "", "Île de Noirmoutier"),
    ("FR", "Île d'Yeu"): ("Pays de la Loire", "Pays de la Loire", "", "Île d'Yeu"),
    ("FR", "Charente-Maritime"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", ""),
    ("FR", "Île de Ré"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", "Île de Ré"),
    ("FR", "Île d'Aix"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", "Île d'Aix"),
    ("FR", "Île d'Oléron"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", "Île d'Oléron"),
    # Manche, de Dunkerque à Chausey (recherche du 18/12, data/raw/atlantique/recherche/manche-normandie.geojson)
    ("FR", "Nord"): ("Hauts-de-France", "Hauts-de-France", "", ""), ("FR", "Pas-de-Calais"): ("Hauts-de-France", "Hauts-de-France", "", ""),
    ("FR", "Somme"): ("Hauts-de-France", "Hauts-de-France", "", ""), ("FR", "Seine-Maritime"): ("Normandie", "Normandie", "", ""),
    ("FR", "Calvados"): ("Normandie", "Normandie", "", ""), ("FR", "Manche"): ("Normandie", "Normandie", "", ""),
    ("FR", "Îles Chausey"): ("Normandie", "Normandie", "Îles Chausey", ""),
    # Gironde → Pays basque (recherche du 18/12, data/raw/atlantique/recherche/gironde-basque.geojson)
    ("FR", "Gironde"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", ""),
    ("FR", "Bassin d'Arcachon"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", ""), ("FR", "Landes"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", ""),
    ("FR", "Pyrénées-Atlantiques"): ("Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "", ""),
    ("GB", "Devon"): ("Angleterre", "Devon", "", ""), ("GB", "Cornwall"): ("Angleterre", "Cornouailles", "", ""),
    ("GB", "Hampshire"): ("Angleterre", "Hampshire", "", ""), ("GB", "Île de Wight"): ("Angleterre", "", "", "Île de Wight"),
    ("IE", "Cork"): ("Irlande", "Comté de Cork", "", ""), ("IE", "Dublin"): ("Irlande", "Comté de Dublin", "", ""),
    ("IE", "Kerry"): ("Irlande", "Comté de Kerry", "", ""),
    ("ES", "Galice"): ("Galice", "Galice", "", ""), ("ES", "Îles Cíes"): ("Galice", "Galice", "", "Îles Cíes"),
    ("ES", "Tenerife"): ("Canaries", "Îles Canaries", "", "Tenerife"), ("ES", "Gran Canaria"): ("Canaries", "Îles Canaries", "", "Grande Canarie"),
    ("ES", "Lanzarote"): ("Canaries", "Îles Canaries", "", "Lanzarote"), ("ES", "La Gomera"): ("Canaries", "Îles Canaries", "", "La Gomera"),
    ("ES", "La Graciosa"): ("Canaries", "Îles Canaries", "", "La Graciosa"),
    ("CV", "São Vicente"): ("Cap-Vert", "", "Îles de Barlavento", "São Vicente"), ("CV", "Sal"): ("Cap-Vert", "", "Îles de Barlavento", "Sal"),
    ("CV", "Boa Vista"): ("Cap-Vert", "", "Îles de Barlavento", "Boa Vista"), ("CV", "São Nicolau"): ("Cap-Vert", "", "Îles de Barlavento", "São Nicolau"),
    ("CV", "Santo Antão"): ("Cap-Vert", "", "Îles de Barlavento", "Santo Antão"), ("CV", "Santiago"): ("Cap-Vert", "", "Îles de Sotavento", "Santiago"),
    ("CV", "Brava"): ("Cap-Vert", "", "Îles de Sotavento", "Brava"), ("CV", "Fogo"): ("Cap-Vert", "", "Îles de Sotavento", "Fogo"),
    ("MA", "Rabat-Salé"): ("Maroc atlantique", "Rabat-Salé-Kénitra", "", ""), ("MA", "Casablanca-Settat"): ("Maroc atlantique", "Casablanca-Settat", "", ""),
    ("MA", "Essaouira"): ("Maroc atlantique", "Marrakech-Safi", "", ""), ("MA", "Souss-Massa"): ("Maroc atlantique", "Souss-Massa", "", ""),
    ("MA", "Dakhla"): ("Maroc atlantique", "Dakhla-Oued Ed-Dahab", "", ""),
    # Méditerranée
    ("ES", "Catalogne"): ("Espagne méditerranéenne", "Catalogne", "", ""), ("ES", "Communauté valencienne"): ("Espagne méditerranéenne", "Communauté valencienne", "", ""),
    ("ES", "Murcie"): ("Espagne méditerranéenne", "Région de Murcie", "", ""), ("ES", "Andalousie"): ("Espagne méditerranéenne", "Andalousie", "", ""),
    ("ES", "Majorque"): ("Baléares", "Îles Baléares", "", "Majorque"), ("ES", "Minorque"): ("Baléares", "Îles Baléares", "", "Minorque"),
    ("ES", "Ibiza"): ("Baléares", "Îles Baléares", "", "Ibiza"), ("ES", "Formentera"): ("Baléares", "Îles Baléares", "", "Formentera"),
    ("ES", "Cabrera"): ("Baléares", "Îles Baléares", "", "Cabrera"),
    ("IT", "Elba"): ("Italie tyrrhénienne", "Toscane", "Archipel toscan", "Île d'Elbe"), ("IT", "Capraia"): ("Italie tyrrhénienne", "Toscane", "Archipel toscan", "Capraia"),
    ("IT", "Giglio"): ("Italie tyrrhénienne", "Toscane", "Archipel toscan", "Giglio"), ("IT", "Ponza"): ("Italie tyrrhénienne", "Latium", "Îles Pontines", "Ponza"),
    ("IT", "Palmarola"): ("Italie tyrrhénienne", "Latium", "Îles Pontines", "Palmarola"), ("IT", "Ventotene"): ("Italie tyrrhénienne", "Latium", "Îles Pontines", "Ventotene"),
    ("IT", "Procida"): ("Italie tyrrhénienne", "Campanie", "", "Procida"), ("IT", "Ischia"): ("Italie tyrrhénienne", "Campanie", "", "Ischia"),
    ("IT", "Capri"): ("Italie tyrrhénienne", "Campanie", "", "Capri"), ("IT", "Mainland Italy (Campania / Amalfi)"): ("Italie tyrrhénienne", "Campanie", "", ""),
    # Recherche du 17/12 (data/raw/mediterranee/recherche/*.geojson)
    ("GR", "Crete"): ("Crète", "Crète", "", "Crète"), ("GR", "Gavdos"): ("Crète", "Crète", "", "Gavdos"),
    ("GR", "Karpathos"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Karpathos"), ("GR", "Kasos"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Kassos"),
    ("CY", "Cyprus"): ("Chypre", "", "", ""),
    ("MT", "Malta"): ("Malte", "", "", "Malte"), ("MT", "Gozo"): ("Malte", "", "", "Gozo"), ("MT", "Comino"): ("Malte", "", "", "Comino"),
    ("TN", "Tunisia"): ("Tunisie", "", "", ""), ("TN", "Djerba"): ("Tunisie", "", "", "Djerba"), ("TN", "Kerkennah"): ("Tunisie", "", "Îles Kerkennah", ""),
    ("TN", "La Galite"): ("Tunisie", "", "", "La Galite"), ("TN", "Kuriat"): ("Tunisie", "", "Îles Kuriat", ""),
    ("GR", "Corfu"): ("Îles Ioniennes", "Îles Ioniennes", "", "Corfou"), ("GR", "Paxos"): ("Îles Ioniennes", "Îles Ioniennes", "", "Paxos"),
    ("GR", "Antipaxos"): ("Îles Ioniennes", "Îles Ioniennes", "", "Antipaxos"), ("GR", "Lefkada"): ("Îles Ioniennes", "Îles Ioniennes", "", "Lefkada"),
    ("GR", "Meganisi"): ("Îles Ioniennes", "Îles Ioniennes", "", "Méganissi"), ("GR", "Ithaca"): ("Îles Ioniennes", "Îles Ioniennes", "", "Ithaque"),
    ("GR", "Kefalonia"): ("Îles Ioniennes", "Îles Ioniennes", "", "Céphalonie"), ("GR", "Zakynthos"): ("Îles Ioniennes", "Îles Ioniennes", "", "Zante"),
    ("GR", "Kalamos"): ("Îles Ioniennes", "Îles Ioniennes", "", "Kalamos"), ("GR", "Kastos"): ("Îles Ioniennes", "Îles Ioniennes", "", "Kastos"),
    ("GR", "Mainland Greece (Epirus)"): ("Îles Ioniennes", "Épire", "", ""),
    ("GR", "Mainland Greece (Aetolia-Acarnania)"): ("Îles Ioniennes", "Grèce-Occidentale", "", ""),
    ("GR", "Aegina"): ("Golfe Saronique", "Attique", "", "Égine"), ("GR", "Moni"): ("Golfe Saronique", "Attique", "", "Moni"),
    ("GR", "Poros"): ("Golfe Saronique", "Attique", "", "Poros"), ("GR", "Dokos"): ("Golfe Saronique", "Attique", "", "Dokos"),
    ("GR", "Spetses"): ("Golfe Saronique", "Attique", "", "Spetses"), ("GR", "Mainland Greece (Attica)"): ("Golfe Saronique", "Attique", "", ""),
    ("GR", "Mainland Greece (Peloponnese)"): ("Péloponnèse", "Péloponnèse", "", ""),
    ("GR", "Andros"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Andros"), ("GR", "Tinos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Tinos"),
    ("GR", "Mykonos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Mykonos"), ("GR", "Syros"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Syros"),
    ("GR", "Kea"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Kéa"), ("GR", "Kythnos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Kythnos"),
    ("GR", "Serifos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Sérifos"),
    ("GR", "Sifnos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Siphnos"), ("GR", "Milos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Milos"),
    ("GR", "Paros"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Paros"),
    ("GR", "Antiparos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Antiparos"),
    ("GR", "Despotiko"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Despotiko"),
    ("GR", "Naxos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Naxos"), ("GR", "Ios"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Ios"),
    ("GR", "Santorini"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Santorin"),
    ("GR", "Folegandros"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Folégandros"),
    ("GR", "Amorgos"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Amorgos"),
    ("GR", "Koufonisia"): ("Cyclades", "Égée-Méridionale", "Cyclades", "Koufonissia"),
    ("GR", "Rhodes"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Rhodes"),
    ("GR", "Symi"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Symi"),
    ("GR", "Tilos"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Tilos"),
    ("GR", "Nisyros"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Nisyros"),
    ("GR", "Kos"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Kos"),
    ("GR", "Kalymnos"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Kalymnos"),
    ("GR", "Leros"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Leros"),
    ("GR", "Lipsi"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Lipsi"),
    ("GR", "Patmos"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Patmos"),
    ("GR", "Astypalaia"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Astypalée"),
    ("GR", "Kastellorizo"): ("Dodécanèse", "Égée-Méridionale", "Dodécanèse", "Kastellorizo"),
    ("GR", "Skiathos"): ("Sporades", "Thessalie", "Sporades", "Skiathos"), ("GR", "Skopelos"): ("Sporades", "Thessalie", "Sporades", "Skopélos"),
    ("GR", "Alonissos"): ("Sporades", "Thessalie", "Sporades", "Alonissos"), ("GR", "Skyros"): ("Sporades", "Grèce-Centrale", "", "Skyros"),
    ("SI", "Slovenian Istria"): ("Slovénie", "", "", ""), ("ME", "Bay of Kotor"): ("Monténégro", "", "", ""),
    ("ME", "Mainland Montenegro"): ("Monténégro", "", "", ""), ("AL", "Mainland Albania"): ("Albanie", "", "", ""),
    ("TR", "Mainland Türkiye (Muğla / Bodrum)"): ("Turquie", "Muğla", "", ""), ("TR", "Mainland Türkiye (Muğla / Bozburun)"): ("Turquie", "Muğla", "", ""),
    ("TR", "Mainland Türkiye (Muğla / Hisarönü)"): ("Turquie", "Muğla", "", ""), ("TR", "Mainland Türkiye (Muğla / Marmaris)"): ("Turquie", "Muğla", "", ""),
    ("TR", "Mainland Türkiye (Muğla / Göcek)"): ("Turquie", "Muğla", "", ""), ("TR", "Mainland Türkiye (Antalya / Kekova)"): ("Turquie", "Antalya", "", ""),
    ("TR", "Kekova Island"): ("Turquie", "Antalya", "", "Kekova"),
    ("MA", "Tanger"): ("Maroc méditerranéen", "Tanger-Tétouan-Al Hoceïma", "", ""), ("MA", "Tétouan"): ("Maroc méditerranéen", "Tanger-Tétouan-Al Hoceïma", "", ""),
    ("MA", "Al Hoceïma"): ("Maroc méditerranéen", "Tanger-Tétouan-Al Hoceïma", "", ""), ("MA", "Berkane"): ("Maroc méditerranéen", "Oriental", "", ""),
    # Mouillages du 18/12 (data/raw/mediterranee/recherche/croatie.geojson, occitanie.geojson)
    ("HR", "Istria"): ("Croatie", "Comitat d'Istrie", "", ""),
    ("HR", "Krk"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Krk"),
    ("HR", "Cres"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Cres"),
    ("HR", "Lošinj"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Lošinj"),
    ("HR", "Ilovik"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Ilovik"),
    ("HR", "Susak"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Susak"),
    ("HR", "Unije"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Unije"),
    ("HR", "Rab"): ("Croatie", "Comitat de Primorje-Gorski Kotar", "", "Rab"),
    ("HR", "Ugljan"): ("Croatie", "Comitat de Zadar", "", "Ugljan"),
    ("HR", "Dugi Otok"): ("Croatie", "Comitat de Zadar", "", "Dugi Otok"),
    ("HR", "Molat"): ("Croatie", "Comitat de Zadar", "", "Molat"),
    ("HR", "Ist"): ("Croatie", "Comitat de Zadar", "", "Ist"),
    ("HR", "Premuda"): ("Croatie", "Comitat de Zadar", "", "Premuda"),
    ("HR", "Silba"): ("Croatie", "Comitat de Zadar", "", "Silba"),
    ("HR", "Lavsa"): ("Croatie", "Comitat de Šibenik-Knin", "Kornati", ""),
    ("HR", "Levrnaka"): ("Croatie", "Comitat de Šibenik-Knin", "Kornati", ""),
    ("HR", "Ravni Žakan"): ("Croatie", "Comitat de Šibenik-Knin", "Kornati", ""),
    ("HR", "Kornat"): ("Croatie", "Comitat de Šibenik-Knin", "Kornati", "Kornat"),
    ("HR", "Žirje"): ("Croatie", "Comitat de Šibenik-Knin", "", "Žirje"),
    ("HR", "Murter"): ("Croatie", "Comitat de Šibenik-Knin", "", "Murter"),
    ("HR", "Tijat"): ("Croatie", "Comitat de Šibenik-Knin", "", ""),
    ("HR", "Šolta"): ("Croatie", "Comitat de Split-Dalmatie", "", "Šolta"),
    ("HR", "Brač"): ("Croatie", "Comitat de Split-Dalmatie", "", "Brač"),
    ("HR", "Sveti Klement (Pakleni otoci)"): ("Croatie", "Comitat de Split-Dalmatie", "Îles Pakleni", "Sveti Klement"),
    ("HR", "Marinkovac (Pakleni otoci)"): ("Croatie", "Comitat de Split-Dalmatie", "Îles Pakleni", ""),
    ("HR", "Hvar"): ("Croatie", "Comitat de Split-Dalmatie", "", "Hvar"),
    ("HR", "Vis"): ("Croatie", "Comitat de Split-Dalmatie", "", "Vis"),
    ("HR", "Veli Budikovac"): ("Croatie", "Comitat de Split-Dalmatie", "", ""),
    ("HR", "Ravnik"): ("Croatie", "Comitat de Split-Dalmatie", "", ""),
    ("HR", "Biševo"): ("Croatie", "Comitat de Split-Dalmatie", "", "Biševo"),
    ("HR", "Lastovo"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", "Lastovo"),
    ("HR", "Mladine (Lastovnjaci)"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", ""),
    ("HR", "Mljet"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", "Mljet"),
    ("HR", "Badija"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", ""),
    ("HR", "Korčula"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", "Korčula"),
    ("HR", "Pelješac"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", ""),
    ("HR", "Šipan"): ("Croatie", "Comitat de Dubrovnik-Neretva", "Îles Élaphites", "Šipan"),
    ("HR", "Lopud"): ("Croatie", "Comitat de Dubrovnik-Neretva", "Îles Élaphites", "Lopud"),
    ("HR", "Koločep"): ("Croatie", "Comitat de Dubrovnik-Neretva", "Îles Élaphites", "Koločep"),
    ("HR", "Mainland (Cavtat)"): ("Croatie", "Comitat de Dubrovnik-Neretva", "", ""),
    ("FR", "Pyrénées-Orientales"): ("Occitanie", "Occitanie", "", ""),
    ("FR", "Aude"): ("Occitanie", "Occitanie", "", ""),
    ("FR", "Hérault"): ("Occitanie", "Occitanie", "", ""),
    ("FR", "Gard"): ("Occitanie", "Occitanie", "", ""),
    # Océan Indien
    ("SC", "Mahé (Victoria)"): ("Seychelles", "", "", "Mahé"), ("SC", "Mahé"): ("Seychelles", "", "", "Mahé"),
    ("SC", "Praslin / Curieuse"): ("Seychelles", "", "", "Praslin"), ("SC", "Praslin"): ("Seychelles", "", "", "Praslin"),
    ("SC", "La Digue"): ("Seychelles", "", "", "La Digue"),
    ("MV", "North Malé Atoll (Malé / Hulhumalé)"): ("Maldives", "", "Atoll de Malé Nord", ""), ("MV", "Malé / Hulhumalé (North Malé Atoll)"): ("Maldives", "", "Atoll de Malé Nord", ""),
    ("MV", "Haa Alifu Atoll (Uligan)"): ("Maldives", "", "Atoll Haa Alifu", ""), ("MV", "Uligan (Haa Alifu Atoll)"): ("Maldives", "", "Atoll Haa Alifu", ""),
    ("MV", "Gan (Atoll d'Addu)"): ("Maldives", "", "Atoll d'Addu", ""),
    ("MU", "Mauritius"): ("Maurice", "", "", ""), ("MU", "Rodrigues"): ("Maurice", "", "", "Rodrigues"),
    ("RE", "Réunion Island"): ("La Réunion", "", "", ""),
    ("YT", "Mayotte (Petite-Terre)"): ("Mayotte", "", "", "Petite-Terre"), ("YT", "Mayotte (Grande-Terre)"): ("Mayotte", "", "", "Grande-Terre"),
    ("YT", "Mayotte (Sud Grande-Terre)"): ("Mayotte", "", "", "Grande-Terre"),
    ("LK", "Sri Lanka"): ("Sri Lanka", "", "", ""),
    ("ID", "Bali"): ("Indonésie", "Bali", "", ""), ("ID", "Nusa Penida"): ("Indonésie", "Bali", "", "Nusa Penida"),
    ("ID", "Lombok (Nord-Ouest)"): ("Indonésie", "Petites îles de la Sonde occidentales", "", "Lombok"),
    ("ID", "Flores (Labuan Bajo)"): ("Indonésie", "Petites îles de la Sonde orientales", "", "Florès"),
    ("ID", "Gili Lawa Laut (Komodo National Park)"): ("Indonésie", "Petites îles de la Sonde orientales", "Parc national de Komodo", ""),
    ("ID", "West Papua Mainland (Sorong)"): ("Indonésie", "Papouasie du Sud-Ouest", "", ""),
    ("ID", "Wayag Islands (Raja Ampat)"): ("Indonésie", "Papouasie du Sud-Ouest", "Raja Ampat", ""),
    # Pacifique
    ("AU", "Territoire du Nord"): ("Australie", "Territoire du Nord", "", ""), ("AU", "Mainland Northern Territory (Darwin)"): ("Australie", "Territoire du Nord", "", ""),
    ("AU", "Queensland"): ("Australie", "Queensland", "", ""), ("AU", "Nouvelle-Galles du Sud"): ("Australie", "Nouvelle-Galles du Sud", "", ""),
    ("AU", "Tasmanie"): ("Australie", "Tasmanie", "", ""), ("AU", "Tasmania (Hobart / Derwent River)"): ("Australie", "Tasmanie", "", ""),
    ("AU", "Australie-Occidentale"): ("Australie", "Australie-Occidentale", "", ""), ("AU", "Mainland Western Australia (Fremantle / Perth)"): ("Australie", "Australie-Occidentale", "", ""),
    ("US", "Oahu (Honolulu, Hawaii)"): ("Hawaï", "Hawaï", "", "Oahu"), ("US", "Kauai (Hawaii)"): ("Hawaï", "Hawaï", "", "Kauai"),
    ("CK", "Rarotonga (Cook Islands)"): ("Îles Cook", "", "", "Rarotonga"), ("NU", "Niue"): ("Niue", "", "", ""),
    ("WS", "Upolu (Samoa)"): ("Samoa", "", "", "Upolu"), ("AS", "Tutuila (American Samoa)"): ("Samoa américaines", "", "", "Tutuila"),
    ("SB", "Guadalcanal (Solomon Islands)"): ("Îles Salomon", "", "", "Guadalcanal"), ("SB", "Ghizo Island (Western Province)"): ("Îles Salomon", "", "", "Ghizo"),
    ("PG", "Misima Island (Louisiade Archipelago, PNG)"): ("Papouasie-Nouvelle-Guinée", "", "Archipel des Louisiades", "Misima"),
    ("NC", "Grande Terre (Nouméa)"): ("Nouvelle-Calédonie", "", "", "Grande Terre"), ("NC", "Grande Terre (Grand Sud)"): ("Nouvelle-Calédonie", "", "", "Grande Terre"),
    ("NC", "Île des Pins (Kunie)"): ("Nouvelle-Calédonie", "", "", "Île des Pins"),
    ("FJ", "Viti Levu (Nadi / Denarau)"): ("Fidji", "", "", "Viti Levu"), ("FJ", "Malolo Lailai (Mamanuca Islands)"): ("Fidji", "", "Îles Mamanuca", "Malolo Lailai"),
    ("FJ", "Vanua Levu (Savusavu)"): ("Fidji", "", "", "Vanua Levu"),
    ("TO", "Vava'u ('Utu Vava'u)"): ("Tonga", "", "Vavaʻu", ""),
    ("VU", "Efate (Port Vila)"): ("Vanuatu", "", "", "Éfaté"), ("VU", "Efate (North-West)"): ("Vanuatu", "", "", "Éfaté"),
    ("VU", "Espiritu Santo"): ("Vanuatu", "", "", "Espiritu Santo"),
}


def distance(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def lire(chemin):
    """Les Features du fichier ; un fichier tronqué est lu jusqu'à son dernier lieu complet."""
    texte = Path(chemin).read_text(encoding="utf-8")
    try:
        return json.loads(texte)["features"], False
    except json.JSONDecodeError:
        pass
    while True:
        i = texte.rfind('"type": "Feature"')
        if i < 0:
            raise ValueError(f"{chemin} : aucun lieu complet")
        texte = texte[:texte.rfind("{", 0, i)].rstrip().rstrip(",")
        try:
            return json.loads(texte + "]}")["features"], True
        except json.JSONDecodeError:
            continue


def pays_de(feature):
    p = feature["id"].split("-")[0]
    return PAYS.get(p, p.upper())


def nom_court(p):
    """« Praia (Graciosa) » -> « Praia » ; la parenthèse qui nomme l'île ou précise le lieu part dans autres_noms."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", p["local_name"]).strip() or p["local_name"]


def secteurs(table, valeurs):
    return [SECTEURS[k] for k, v in (table or {}).items() if v in valeurs and k in SECTEURS]


def affluence(profil):
    return next((v for k, v in AFFLUENCE if k in (profil or "")), "")


def faits(p, type_):
    """Les champs du référentiel que les propriétés Gemini renseignent sans interprétation hasardeuse."""
    port = type_ == "port_marina"
    svc = p.get("services") or {}
    f = {"houle_de": secteurs(p.get("swell_protection"), ("exposed", "dangerous")),
         "svc_gazole": SERVICES.get(svc.get("fuel"), ""), "svc_supermarche": SERVICES.get(svc.get("groceries"), ""),
         "svc_restaurant": SERVICES.get(svc.get("taverna"), ""), "svc_mecanique": SERVICES.get(svc.get("repair"), "")}
    dr = p.get("depth_range_m") or {}
    if port:
        f.update({"nature": NATURES.get(p["type"], ""), "places": str(p["capacity_estimate"]) if p.get("capacity_estimate") else "",
                  "svc_eau_quai": SERVICES.get(svc.get("water"), ""), "svc_electricite_quai": SERVICES.get(svc.get("electricity"), "")})
    else:
        n = p.get("capacity_estimate") or 0
        debarque = (p.get("dinghy_landing") or {}).get("type", "")
        f.update({"abri_de": secteurs(p.get("wind_protection"), ("protected",)),  # un port dit son abri par abri_bassin, non déduit
                  "profondeur": f"{dr['min']:g}–{dr['max']:g}" if dr.get("min") is not None and dr.get("max") is not None else "",
                  "fond": sorted({FONDS[b] for b in p.get("bottom_types") or [] if b in FONDS}),
                  "capacite": "" if not n else "petite" if n <= 3 else "moyenne" if n <= 12 else "grande",
                  "affluence": affluence(p.get("crowding_profile")),
                  "amarrage": {"anchor_only": ["ancre"], "mooring_buoy": ["bouee"], "med_moor": ["ancre", "aussiere"]}.get(p.get("anchoring_method"), []),
                  "debarque_mouille": "oui" if "beach" in debarque else "non" if debarque else "",
                  "svc_eau_bidons": SERVICES.get(svc.get("water"), "")})
    return {k: v for k, v in f.items() if v not in ("", [], None)}


def convertir(features, b):
    """[(zone, place)] des lieux du bassin : zone = {"nom", "pays"} d'après ZONES ; place au format gemini_bassin."""
    res, inconnues = [], set()
    for x in features:
        p = x["properties"]
        pays = pays_de(x)
        lon, lat = x["geometry"]["coordinates"]
        # Un pays à cheval sur deux bassins : la position tranche, sauf si le lieu nomme lui-même un bassin de son pays (fichiers de
        # recherche : la côte atlantique au sud de 46,5° N tombe dans le cadre de la Méditerranée ; les fichiers Gemini n'en nomment aucun)
        nomme = p.get("basin") if p.get("basin") in bassin.par_pays().get(pays, []) else None
        if (nomme or bassin.du_lieu(pays, lat, lon)) != b["cle"]:
            continue
        cle = (pays, p.get("island") or "")
        if cle not in ZONES:
            inconnues.add(cle)
            continue
        zone_nom, region, archipel, ile = ZONES[cle]
        type_ = TYPES[p["type"]]
        place = {"nom": nom_court(p), "type": type_, "ile": ile, "region": region, "archipel": archipel, "lat": round(lat, 5), "lon": round(lon, 5),
                 "coord_status": "ok" if p.get("coordinate_precision") == "verified_area" else "approx", "autres_noms": p.get("name", ""),
                 "gemini_id": x["id"], "_local": p["local_name"], **faits(p, type_)}
        res.append(({"nom": zone_nom, "pays": pays}, place))
    if inconnues:
        raise ValueError(f"îles Gemini sans zone dans ZONES : {sorted(inconnues)}")
    return res


def meme_nom(a, b):
    n = [re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()) for s in (a, b)]
    return n[0] == n[1]


def dedoublonner(paires):
    """Garde le premier de deux lieux de même pays et de même type, de même nom à moins de DOUBLON m ou à moins de PROCHE m
    quel que soit le nom ; (gardés, [(gardé, écarté)])."""
    gardes, ecartes = [], []
    for zone, place in paires:
        double = next((g for g in gardes if g[0]["pays"] == zone["pays"] and g[1]["type"] == place["type"]
                       and distance(g[1]["lat"], g[1]["lon"], place["lat"], place["lon"]) <= (DOUBLON if meme_nom(g[1]["nom"], place["nom"]) else PROCHE)), None)
        (ecartes.append((double[1]["nom"], place["nom"])) if double else gardes.append((zone, place)))
    return gardes, ecartes


def ecrire(slug, sortie, fichiers):
    b = bassin.charger(slug)
    paires, tronques = [], []
    for f in fichiers:
        features, tronque = lire(f)
        if tronque:
            tronques.append(Path(f).name)
        paires += convertir(features, b)
    gardes, ecartes = dedoublonner(paires)
    zones = {}
    for zone, place in gardes:
        zones.setdefault((zone["pays"], zone["nom"]), {"zone": zone, "places": []})["places"].append(place)
    for z in zones.values():  # deux lieux d'une zone au même nom court (Fremantle, Fremantle (Success Harbour)) : le second garde sa parenthèse
        vus = set()
        for place in z["places"]:
            if place["nom"] in vus:
                place["nom"] = place["_local"]
            vus.add(place["nom"])
            place.pop("_local", None)
    chemin = RACINE / b["sources"]["dossier"] / "gemini" / sortie
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps({"bassin": slug, "zones": list(zones.values()),
                                  "_note": f"Converti des fichiers GeoJSON Gemini du fondateur par etl/gemini_geojson.py : {', '.join(Path(f).name for f in fichiers)}."},
                                 ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return chemin, gardes, ecartes, tronques


if __name__ == "__main__":
    chemin, gardes, ecartes, tronques = ecrire(sys.argv[1], sys.argv[2], sys.argv[3:])
    print(f"{len(gardes)} lieux dans {len({(z['pays'], z['nom']) for z, _ in gardes})} zones -> {chemin.relative_to(RACINE)}")
    for g, e in ecartes:
        print(f"  doublon écarté : {e} (déjà {g})")
    for t in tronques:
        print(f"  fichier tronqué, lu jusqu'au dernier lieu complet : {t}")
