# Author: Banh Vinh (@apacheservices68)

import sys
import unittest
from unittest.mock import patch, MagicMock, call
import os

# QApplication must be mocked to create widgets
from PyQt6.QtWidgets import QApplication

# Object under test
from app.ui.main_window import BasicCutTab, MainWindow

# Path to patch
FFMPEG_SERVICE_PATH = 'app.services.ffmpeg_service'
MAIN_WINDOW_UI_PATH = 'app.ui.main_window'
OS_PATH = 'os'

# Create a QApplication instance, required by every PyQt application
# even when the test runs without an actual GUI.
app = QApplication(sys.argv)

class TestExportModes(unittest.TestCase):

    def setUp(self):
        """Runs before each test case."""
        # Start the patchers
        self.patcher_get_dir = patch(f'{MAIN_WINDOW_UI_PATH}.QFileDialog.getExistingDirectory')
        self.patcher_msg_box = patch(f'{MAIN_WINDOW_UI_PATH}.QMessageBox')
        self.patcher_cut_video = patch(f'{FFMPEG_SERVICE_PATH}.cut_video')
        self.patcher_merge_videos = patch(f'{FFMPEG_SERVICE_PATH}.merge_videos')
        self.patcher_os_remove = patch(f'{MAIN_WINDOW_UI_PATH}.os.remove')

        self.mock_get_dir = self.patcher_get_dir.start()
        self.mock_msg_box = self.patcher_msg_box.start()
        self.mock_cut_video = self.patcher_cut_video.start()
        self.mock_merge_videos = self.patcher_merge_videos.start()
        self.mock_os_remove = self.patcher_os_remove.start()

        # Mock QFileDialog so it always returns a fake path
        self.mock_output_dir = '/fake/output/dir'
        self.mock_get_dir.return_value = self.mock_output_dir

        # Create MainWindow and BasicCutTab
        with patch(f'{MAIN_WINDOW_UI_PATH}.MainWindow.init_ui', MagicMock()):
            self.main_window = MainWindow()

        self.main_window.selected_video_path = '/fake/video.mp4'
        self.main_window.log = MagicMock() # Mock the log method to avoid errors

        # Create BasicCutTab
        with patch(f'{MAIN_WINDOW_UI_PATH}.BasicCutTab.init_ui', MagicMock()):
            self.basic_tab = BasicCutTab(self.main_window)
            self.basic_tab.segments_widget = MagicMock()
            self.basic_tab.segments_widget.cb_export_mode = MagicMock()
            self.basic_tab.segments_widget.chk_cleanup = MagicMock()
            self.basic_tab.segments_widget.smart_cut_checkbox = MagicMock()
            self.basic_tab.track_control_widget = MagicMock()
            self.basic_tab.track_control_widget.is_audio_discarded = False
            self.basic_tab.track_control_widget.tracks = [{'id': 1, 'codec_type': 'video'}] # Mock tracks
            self.basic_tab.segments_widget.smart_cut_checkbox.isChecked.return_value = False # Default to not smart cut

    def tearDown(self):
        """Runs after each test case to clean up."""
        patch.stopall()

    def test_export_separate_files_mode(self):
        """Check the 'Separate files' export mode."""
        # --- Setup --- #
        self.basic_tab.segments = [
            {'start': 10.5, 'end': 20.0},
            {'start': 30.0, 'end': 40.2}
        ]
        self.basic_tab.segments_widget.cb_export_mode.currentData.return_value = 'separate'
        self.basic_tab.segments_widget.smart_cut_checkbox.isChecked.return_value = False

        # --- Act --- #
        self.basic_tab.export_segments_action()

        # --- Assert --- #
        self.assertEqual(self.mock_cut_video.call_count, 2)
        
        # Check the first call
        self.mock_cut_video.assert_any_call(
            '/fake/video.mp4',
            unittest.mock.ANY,
            '00:00:10.500', 
            '00:00:20.000', 
            unittest.mock.ANY, 
            is_smart_cut=False,
            tracks=unittest.mock.ANY,
            progress_callback=unittest.mock.ANY
        )
        # Check the second call
        self.mock_cut_video.assert_any_call(
            '/fake/video.mp4',
            unittest.mock.ANY,
            '00:00:30.000', 
            '00:00:40.200', 
            unittest.mock.ANY,
            is_smart_cut=False,
            tracks=unittest.mock.ANY,
            progress_callback=unittest.mock.ANY
        )
        self.mock_merge_videos.assert_not_called()


    def test_export_merge_mode_with_cleanup(self):
        """Check the 'Merge' export mode with cleanup."""
        # --- Setup --- #
        self.basic_tab.segments = [
            {'start': 1.0, 'end': 2.0},
            {'start': 3.0, 'end': 4.0}
        ]
        self.basic_tab.segments_widget.cb_export_mode.currentData.return_value = 'merge'
        self.basic_tab.segments_widget.chk_cleanup.isChecked.return_value = True

        # --- Act --- #
        self.basic_tab.export_segments_action()

        # --- Assert --- #
        self.assertEqual(self.mock_cut_video.call_count, 2)
        self.mock_merge_videos.assert_called_once()

        # Check that the temporary files are created
        temp_file1 = os.path.join('/fake', 'temp_video_0.mp4')
        temp_file2 = os.path.join('/fake', 'temp_video_1.mp4')
        
        # Check that merge is called with the correct list of temporary files
        self.mock_merge_videos.assert_called_with([temp_file1, temp_file2], os.path.join('/fake', 'video_merged.mp4'), tracks=unittest.mock.ANY)
        
        # Check that the temporary files are deleted
        self.assertEqual(self.mock_os_remove.call_count, 2)
        self.mock_os_remove.assert_any_call(temp_file1)
        self.mock_os_remove.assert_any_call(temp_file2)

    def test_export_merge_mode_no_cleanup(self):
        """Check the 'Merge' export mode without cleanup."""
        # --- Setup --- #
        self.basic_tab.segments = [
            {'start': 5.0, 'end': 8.0}
        ]
        self.basic_tab.segments_widget.cb_export_mode.currentData.return_value = 'merge'
        self.basic_tab.segments_widget.chk_cleanup.isChecked.return_value = False

        # --- Act --- #
        self.basic_tab.export_segments_action()

        # --- Assert --- #
        self.mock_cut_video.assert_called_once()
        self.mock_merge_videos.assert_called_once()
        self.mock_os_remove.assert_not_called() # Temporary files are not deleted


    def test_export_stops_if_no_segments(self):
        """Check that export does not run when there are no segments."""
        # --- Setup --- #
        self.basic_tab.segments = [] # No segments
        
        # --- Act --- #
        self.basic_tab.export_segments_action()
        
        # --- Assert --- #
        self.mock_cut_video.assert_not_called()
        self.mock_merge_videos.assert_not_called()

        # Check that QMessageBox.warning is called
        self.mock_msg_box.warning.assert_called_once() 

    # is_audio_discarded cannot be tested accurately in this unit test
    # because its handling lives in get_ffmpeg_cut_cmd
    # and in how it builds the command, not in Python code that is easy to mock.
    # We can only make sure the `is_audio_discarded` flag is read from the UI; whether
    # ffmpeg actually uses it needs an integration test. In this case the current
    # code does not pass the flag to cut_video, so the test passes
    # without doing anything else.


if __name__ == '__main__':
    unittest.main()
