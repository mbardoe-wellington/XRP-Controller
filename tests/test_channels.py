"""Use the real channel and history methods without starting a Tk display."""
from importlib import import_module
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

try:
    import tkinter
except ImportError:
    tkinter = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(tkinter is None, 'Tkinter is unavailable in this Python installation')
class ChannelTests(unittest.TestCase):
    def setUp(self):
        # The driver station is launched as a script, so its sibling imports
        # use the laptop directory on sys.path.
        imports = patch.object(sys, 'path', [str(ROOT / 'laptop'), *sys.path])
        imports.start()
        self.addCleanup(imports.stop)
        self.channels = import_module('xrp_channels')
        self.plots = import_module('xrp_channel_plot')
        self.plot = self.plots.ChannelPlot.__new__(self.plots.ChannelPlot)
        self.plot.history = {}
        self.plot.latest_ms = 0
        self.plot.groups = {}
        self.plot.schedule_redraw = Mock()
        self.table = self.channels.ChannelTable.__new__(self.channels.ChannelTable)
        self.table.table = Mock()
        self.table.table.exists.return_value = False
        self.table.graph_menu = Mock()
        self.table.plot_hint = Mock()
        self.table.status = Mock()
        self.table.rows = {}
        self.table.assignments = {}
        self.table.saved = {}
        self.table.pending = {}
        self.table.samples_received = 0
        self.table.disconnected = False
        self.table.limit_reached = False
        self.table.plot = self.plot

    def test_discovery_and_partial_update_preserve_history(self):
        self.table.accept_sample(100, {'distance_cm': 4, 'effort': 0.2})
        self.table.render()
        updates = self.table.table.insert.call_args_list
        self.assertEqual([call.kwargs['values'][:3] for call in updates],
                         [('distance_cm', '4', '100'), ('effort', '0.2', '100')])
        self.table.table.exists.return_value = True
        self.table.accept_sample(200, {'effort': 0.3, 'new sensor': 2})
        self.assertEqual(set(self.table.rows), {'distance_cm', 'effort', 'new sensor'})
        self.assertEqual(list(self.plot.history['distance_cm']), [(100, 4)])
        self.assertEqual(list(self.plot.history['effort']), [(100, 0.2), (200, 0.3)])
        self.assertEqual(set(self.table.pending), {'effort', 'new sensor'})

    def test_disconnect_keeps_history_and_reset_clears_it(self):
        self.table.accept_sample(100, {'distance_cm': 4})
        self.table.mark_disconnected()
        self.table.accept_sample(200, {'distance_cm': 99})
        self.assertEqual(list(self.plot.history['distance_cm']), [(100, 4)])
        self.table.table.get_children.return_value = ('0',)
        self.table.reset()
        self.assertFalse(self.plot.history)
        self.assertFalse(self.table.rows)
        self.assertFalse(self.table.disconnected)

    def test_plot_storage_limits_count_and_age(self):
        for tick in range(self.plots.MAX_POINTS + 20):
            self.plot.record(tick, 'count', tick)
        self.assertEqual(len(self.plot.history['count']), self.plots.MAX_POINTS)
        later = self.plot.latest_ms + self.plots.HISTORY_MS + 1
        self.plot.record(later, 'count', 200)
        self.assertEqual(list(self.plot.history['count']), [(later, 200)])

    def test_channel_discovery_cap(self):
        self.table.accept_sample(1, {str(index): index for index in range(self.channels.MAX_CHANNELS)})
        self.table.accept_sample(2, {'too many': 0, '0': 12})
        self.assertTrue(self.table.limit_reached)
        self.assertNotIn('too many', self.table.rows)
        self.assertEqual(self.table.pending['0'], (12, 2))


    def test_inline_edit_waits_for_robot_confirmation(self):
        tuning = import_module('xrp_tuning')
        send = Mock()
        with patch.object(tuning.ttk, 'Entry'):
            editor = tuning.InlineTuning(self.table, send)
        self.table.tuning = editor
        self.table.accept_sample(100, {'scale': 1, 'sin': 0})
        self.table.table.bbox.return_value = (0, 0, 60, 20)
        editor.consume({'tune_def:0:scale': 100, 'tune_min': 10, 'tune_max': 200, 'tune_dp': 2})
        self.assertEqual(editor.action('sin'), '')
        editor.edit('scale')
        editor.entry.get.return_value = '3'
        editor.apply()
        self.assertIsNone(editor.pending)
        editor.entry.get.return_value = '0.25'
        editor.apply()
        self.assertEqual(editor.csv_values()['scale'], '1.00')
        editor.consume({'tune_ack': editor.request_id, 'tune_slot': 0, 'tune_result': -1})
        self.assertEqual(editor.csv_values()['scale'], '1.00')
        editor.edit('scale')
        editor.apply()
        editor.consume({'tune_ack': editor.request_id, 'tune_slot': 0,
                        'tune_result': 1, 'tune_value': 25})
        self.assertEqual(editor.csv_values()['scale'], '0.25')
        self.assertEqual(editor.action('scale'), 'Edit')
        send.assert_called_with(b'')
