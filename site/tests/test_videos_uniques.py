"""python3 -m unittest discover -s site/tests

Une page n'affiche jamais deux fois la même vidéo (cas d'Union Island : deux escales partageaient la même).
"""
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_lieu  # noqa: E402
import page_zone  # noqa: E402


def video(id_):
    return {"id": id_, "format": "long", "titre": id_, "chaine": "c", "date": "2026-01-01", "duree": 90, "langue": "fr"}


def ids(html):
    return re.findall(r'data-video="([^"]+)"', html)


class VideosUniques(unittest.TestCase):
    def test_bloc_videos_dedoublonne(self):
        self.assertEqual(ids(page_lieu.bloc_videos([video("a"), video("b"), video("a")], False)), ["a", "b"])

    def test_zone_prend_la_video_suivante_de_l_escale(self):
        lieux = [{"ext_key": "e1", "lat": 13}, {"ext_key": "e2", "lat": 12}, {"ext_key": "e3", "lat": 11}]
        videos = {"e1": [video("a")], "e2": [video("a"), video("b")], "e3": [video("a")]}
        _, _, html, _ = page_zone.presentation({"ext_key": "z"}, "Zone", ({}, videos, {}), lieux)
        self.assertEqual(ids(html), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
