"""Startup and diagnostics without a graphical display or Bluetooth."""
import io
import sys
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from laptop import xrp_environment as env


class EnvironmentTests(unittest.TestCase):
    def test_python(self):
        for version, expected in [((3, 7), 'FAIL'), ((3, 8), 'WARNING'),
                                  ((3, 12), 'PASS'), ((3, 13), 'WARNING')]:
            self.assertEqual(env.python_status(version), expected)

    def test_runtime_versions(self):
        interp = tk.Tcl()
        for tcl, tk_version, valid in [('8.5', '8.6', False), ('8.6', '8.5', False),
                                       ('8.6', '', False), ('8.6', '8.6', True),
                                       ('8.6.10', '9.0', True)]:
            with self.subTest(tcl=tcl, tk=tk_version):
                def call(command, *args):
                    if command == 'info':
                        return tcl
                    if args[0] == 'provide':
                        return tk_version
                    return interp.call(command, *args)
                runtime = Mock()
                runtime.call.side_effect = call
                if valid:
                    self.assertEqual(env.check_tk(runtime), (tcl, tk_version))
                else:
                    with self.assertRaises(env.StartupError):
                        env.check_tk(runtime)

    @patch('tkinter.Tk')
    def test_python38_with_old_tk(self, constructor):
        root = constructor.return_value
        root.tk.call.side_effect = ['8.6', '8.5', 0, -1]
        with patch.object(sys, 'version_info', (3, 8)):
            self.failure('Tk 8.5')
        root.destroy.assert_called_once()

    def failure(self, message):
        with patch('sys.stderr', new_callable=io.StringIO) as output:
            with self.assertRaises(SystemExit) as caught:
                env.start('test')
        self.assertEqual(caught.exception.code, 1)
        self.assertIn('FAIL', output.getvalue())
        self.assertIn(message, output.getvalue())

    def test_missing_tkinter(self):
        with patch.dict(sys.modules, tkinter=None):
            self.failure('Cannot load Tkinter')

    def test_display_failure(self):
        with patch('tkinter.Tk', side_effect=tk.TclError('no display')):
            self.failure('no display')

    def test_missing_bleak(self):
        root = Mock()
        with patch.object(env, 'initialize', return_value=(root, ('8.6', '8.6'))), \
                patch.dict(sys.modules, bleak=None):
            self.failure('pip install -r requirements.txt')
        root.destroy.assert_called_once()

    @patch('tkinter.Tk')
    def test_single_root(self, constructor):
        constructor.return_value.tk.call.side_effect = ['8.6', '8.6', 0, 0]
        with patch.dict(sys.modules, bleak=Mock()):
            root, versions = env.start('test')
        self.assertIs(root, constructor.return_value)
        constructor.assert_called_once()
        self.assertEqual(versions, ('8.6', '8.6'))

    def test_report(self):
        for system, cpu, translated in [('Windows', 'AMD64', False), ('Darwin', 'arm64', False),
                                        ('Darwin', 'x86_64', False), ('Darwin', 'x86_64', True)]:
            with patch.object(env.platform, 'system', return_value=system), \
                    patch.object(env.platform, 'machine', return_value=cpu), \
                    patch.object(env, 'translated', return_value=translated):
                result = env.report('test', ('8.6', '8.6'))
            self.assertIn(system, result)
            self.assertIn(cpu, result)
            self.assertEqual('Rosetta' in result, translated)

    def test_copy(self):
        window = Mock()
        env.copy_report(window, 'sample')
        window.clipboard_append.assert_called_once_with('sample')
        window.clipboard_clear.side_effect = tk.TclError()
        self.assertIn('manually', env.copy_report(window, 'sample'))
