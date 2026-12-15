"""Contrast checks for the desktop palettes, independent of the display server."""
import unittest
from privacy_guardian.desktop_theme import PALETTES

def luminance(color):
    rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    linear=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
    return sum(v*w for v,w in zip(linear,(0.2126,0.7152,0.0722)))

def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)))
    return (y+0.05)/(x+0.05)

class DesktopThemeTests(unittest.TestCase):
    def test_readable_text_and_selected_states(self):
        pairs=[('text','bg'),('text','field'),('text','panel'),('text','raised'),
               ('text','hover'),('muted','bg'),('muted','raised'),
               ('disabled','bg'),('disabled','panel'),
               ('selected_text','selected'),('selected_text','selected_hover'),
               ('selected_text','pressed')]
        for mode,p in PALETTES.items():
            for foreground,background in pairs:
                with self.subTest(mode=mode,foreground=foreground,background=background):
                    self.assertGreaterEqual(contrast(p[foreground],p[background]),4.5)

    def test_dark_status_and_focus_tokens(self):
        p=PALETTES['dark']
        for role in ('success','warning','danger'):
            for surface in ('bg','panel','raised'):
                with self.subTest(role=role,surface=surface):
                    self.assertGreaterEqual(contrast(p[role],p[surface]),4.5)
        for surface in ('bg','field','panel','hover'):
            with self.subTest(surface=surface):
                self.assertGreaterEqual(contrast(p['focus'],p[surface]),3)
        self.assertGreaterEqual(contrast(p['border'],p['field']),3)
