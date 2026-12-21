import unittest
from unittest.mock import Mock
from privacy_guardian.quick_navigation import matches
from privacy_guardian.desktop import App

class Navigation(unittest.TestCase):
    def test_matches(self):
        self.assertEqual(matches(["Email requests","Reports"],"req EMAIL"),["Email requests"])
        self.assertEqual(matches(["Reports"],"unknown"),[])
    def test_back(self):
        app=Mock(nav_history=[("reports",0.4)])
        app.w.grab_current.return_value=None
        app.nav_buttons={"reports":Mock()}
        App.go_back(app)
        app.navigate.assert_called_once_with("reports",remember=False)
        app.page_canvas.yview_moveto.assert_called_once_with(0.4)
