import unittest
from unittest import mock

from docfetcher import service


class AutostartTests(unittest.TestCase):
    def test_enable_disable_and_preserve_unrelated_value(self):
        values = {}

        def query(key, name):
            if name not in values:
                raise FileNotFoundError(name)
            return values[name], service.winreg.REG_SZ

        def store(key, name, reserved, kind, value):
            values[name] = value

        def delete(key, name):
            del values[name]

        with mock.patch.object(service, "background_command", return_value=["pythonw.exe", "background.py"]), \
             mock.patch.object(service.winreg, "CreateKeyEx") as create, \
             mock.patch.object(service.winreg, "OpenKey") as open_key, \
             mock.patch.object(service.winreg, "QueryValueEx", side_effect=query), \
             mock.patch.object(service.winreg, "SetValueEx", side_effect=store), \
             mock.patch.object(service.winreg, "DeleteValue", side_effect=delete):
            create.return_value.__enter__.return_value = object()
            open_key.return_value.__enter__.return_value = object()
            self.assertFalse(service.autostart_enabled())
            service.set_autostart(True)
            self.assertTrue(service.autostart_enabled())
            service.set_autostart(False)
            self.assertFalse(service.autostart_enabled())
            values[service.RUN_NAME] = "someone else's command"
            with self.assertRaises(RuntimeError):
                service.set_autostart(True)
            with self.assertRaises(RuntimeError):
                service.set_autostart(False)
            self.assertEqual(values[service.RUN_NAME], "someone else's command")


if __name__ == "__main__":
    unittest.main()
