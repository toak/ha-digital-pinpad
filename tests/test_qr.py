"""QR PNG structure and quiet-zone regression tests."""
import struct
import unittest
import zlib

from custom_components.digital_pinpad.qr import render_qr_png


class QRTests(unittest.TestCase):
    def test_png_is_square_with_white_quiet_zone(self):
        png = render_qr_png("https://door.example.net:8787")
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        width, height, depth, colour, *_ = struct.unpack(">IIBBBBB", png[16:29])
        self.assertEqual(width, height)
        self.assertEqual((depth, colour), (8, 0))
        self.assertGreaterEqual(width, 400)
        self.assertEqual(png[37:41], b"IDAT")
        length = struct.unpack(">I", png[33:37])[0]
        pixels = zlib.decompress(png[41:41+length])
        stride = width + 1
        self.assertEqual(len(pixels), stride * height)
        for y in range(height):
            row = pixels[y*stride:(y+1)*stride]
            self.assertEqual(row[0], 0)
            self.assertEqual(row[1:65], b"\xff"*64)
            self.assertEqual(row[-64:], b"\xff"*64)
            if y < 64 or y >= height-64:
                self.assertEqual(row[1:], b"\xff"*width)
        self.assertIn(0, pixels[64*stride+65:65*stride])

    def test_same_url_is_stable_and_different_url_changes_code(self):
        url = "https://door.example.net:8787"
        self.assertEqual(render_qr_png(url), render_qr_png(url))
        self.assertNotEqual(render_qr_png(url), render_qr_png("https://other.example.net:8787"))
