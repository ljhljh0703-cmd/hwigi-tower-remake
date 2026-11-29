"""Regression controls for the player review, at the original pixel scale."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
import review_player as review


class PlayerReviewControls(unittest.TestCase):
    def setUp(self):
        self.a = {n: Image.new("RGBA", (10, 10)) for n in
                  ("Rear arm", "Mantle", "Legs", "Coat", "Head", "Sword", "Sword arm", "Fingers")}
        for name, position in [("Coat", (3, 4)), ("Sword arm", (4, 5)), ("Head", (3, 3)), ("Sword", (5, 5))]:
            self.a[name].putpixel(position, (200, 160, 145, 255))
        self.b = {n: im.copy() for n, im in self.a.items()}

    def finding(self):
        return review.transition(self.a,self.b)["finding"]

    def test_blade_change_alone(self):
        self.b["Sword"].putpixel((6, 4), (210, 200, 190, 255))
        self.assertEqual(self.finding(), "몸 고정")

    def test_whole_body_slides_one_pixel(self):
        for name, im in self.a.items():
            self.b[name] = Image.new("RGBA", im.size)
            self.b[name].paste(im, (1, 0))
        self.assertEqual(self.finding(), "몸 전체 평행이동")

    def test_mantle_flutter_alone(self):
        self.b["Mantle"].putpixel((2, 5), (20, 30, 40, 255))
        self.assertEqual(self.finding(), "손·팔·몸통·다리 고정")

    def test_recolour(self):
        self.b["Sword arm"].putpixel((4, 5), (30, 40, 50, 255))
        self.assertEqual(self.finding(), "몸 레이어 윤곽 동일·내부 색 변화")

    def test_articulated_change_only_invites_review(self):
        self.b["Sword arm"].putpixel((4, 6), (80, 56, 40, 255))
        self.assertEqual(self.finding(), "몸 형태 변화 관찰")

    def test_actual_pinned_drawings(self):
        with tempfile.TemporaryDirectory() as temp, ZipFile(review.BASE/"free-player.zip") as kit:
            kit.extractall(temp)
            result = review.read_art(Path(temp),kit,Path(temp))
            self.assertTrue(result["baseline_same"])
            self.assertEqual(result["holds"], ["방어 충격 · 몸 고정","공격 후속 · 몸 고정"])
            self.assertEqual([(r["layers"]["Sword"], r["body_pixels"]) for r in result["transitions"][:2]],
                             [(111,0),(84,0)])
            png = Path(temp)/"public/art/hero-hit.png"
            with Image.open(png) as source:
                damaged = source.convert("RGBA")
            damaged.putpixel((0,0),(255,0,255,255))
            damaged.save(png)
            with self.assertRaisesRegex(ValueError, "편집 원본과 게임 PNG가 다릅니다"):
                review.read_art(Path(temp),kit,Path(temp))


if __name__ == "__main__":
    unittest.main()
