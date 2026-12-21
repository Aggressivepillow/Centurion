import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call
from privacy_guardian.windows_tray import notify_due, hide

class Alerts(unittest.TestCase):
    def test_counts_and_click(self):
        window=Mock()
        window.grab_current.return_value=None
        window.winfo_children.return_value=[]
        app=SimpleNamespace(w=window,navigate=Mock())
        handle=Mock(restore=False,open_home=False)
        hide(app,lambda _:handle)
        notify_due(app,4,False)
        for n in (2,2,1,3):notify_due(app,n,True)
        self.assertEqual(handle.alert.call_args_list,[call(2),call(3)])
        handle.open_home=handle.restore=True
        window.after.call_args.args[1]()
        app.navigate.assert_called_once_with('profiles')
