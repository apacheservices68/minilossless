
from unittest.mock import patch
from app.services.ffmpeg_service import cut_video

@patch('app.services.ffmpeg_service.exact_cut_video')
def test_cut_video_routes_to_smart_cut(mock_exact_cut):
    cut_video(
        'input.mp4', 'output.mp4', '00:01:00', '00:02:00', 
        duration=60.0, is_smart_cut=True, tracks=[]
    )
    mock_exact_cut.assert_called_once_with(
        'input.mp4', 'output.mp4', '00:01:00', 60.0, [], progress_callback=None
    )
