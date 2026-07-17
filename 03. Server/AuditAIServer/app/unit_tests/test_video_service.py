import pytest
import numpy as np
from unittest.mock import patch, MagicMock
from app.services.video_service import VideoService

@pytest.fixture
def video_service():
    with patch('app.services.video_service.load_dotenv'):
        with patch.dict('os.environ', {
            'GRITSEE_CLIENT_ID': 'test_client',
            'GRITSEE_USER_POOL_ID': 'test_pool',
            'GRITSEE_USER': 'test_user',
            'GRITSEE_PASS': 'test_pass',
            'GRITSEE_API_URL': 'https://api.test.com/graphql'
        }):
            return VideoService()

@pytest.fixture
def mock_station_config():
    config = MagicMock()
    config.gritsee_location_id = "loc_12345"
    config.gritsee_station_name = "Front Line"
    return config


class TestVideoService:

    @patch('app.services.video_service.Cognito')
    def test_authenticate_cognito_success(self, mock_cognito, video_service):
        """
        RF01: Video sample processing
        RN01: Time slots
        Description: Evaluates that Cognito authentication is successful and assigns the JWT token.
        """
        mock_instance = mock_cognito.return_value
        mock_instance.id_token = "fake_jwt_token_123"
        
        result = video_service._authenticate_cognito()
        
        assert result is True
        assert video_service._token == "fake_jwt_token_123"
        mock_instance.authenticate.assert_called_once_with(password='test_pass')

    @patch('app.services.video_service.requests.post')
    @patch.object(VideoService, '_authenticate_cognito', return_value=True)
    def test_get_video_url_valid_hour_match(self, mock_auth, mock_post, video_service, mock_station_config):
        """
        RF01: Video sample processing
        RN01: Time slots
        Description: Verifies that the system selects the video URL when the timestamp difference is within the operational margin.
        """
        video_service._token = "fake_token"
        test_date = "2026-07-06"
        target_hour = 10
        
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'data': {
                'location': {
                    'orders': [{
                        'stationVideos': [{
                            'stationName': 'Front Line',
                            'videoUrl': f'https://s3.aws.com/videos/{test_date}.10-05-00.mp4'
                        }]
                    }]
                }
            }
        }
        mock_post.return_value = mock_response

        result_url = video_service.get_video_url_from_api(mock_station_config, test_date, target_hour)
        
        assert result_url == f'https://s3.aws.com/videos/{test_date}.10-05-00.mp4'
        mock_post.assert_called_once()

    @patch('app.services.video_service.requests.post')
    @patch.object(VideoService, '_authenticate_cognito', return_value=True)
    def test_get_video_url_out_of_time_bounds(self, mock_auth, mock_post, video_service, mock_station_config):
        """
        RF01: Video sample processing
        RN01: Time slots
        Description: Verifies that the system rejects the video URL when the timestamp exceeds operational limits.
        """
        video_service._token = "fake_token"
        test_date = "2026-07-06"
        target_hour = 14
        
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'data': {
                'location': {
                    'orders': [{
                        'stationVideos': [{
                            'stationName': 'Front Line',
                            'videoUrl': f'https://s3.aws.com/videos/{test_date}.14-20-00.mp4'
                        }]
                    }]
                }
            }
        }
        mock_post.return_value = mock_response

        result_url = video_service.get_video_url_from_api(mock_station_config, test_date, target_hour)
        
        assert result_url is None

    @patch('app.services.video_service.requests.post')
    @patch.object(VideoService, '_authenticate_cognito', return_value=True)
    def test_get_video_url_empty_response(self, mock_auth, mock_post, video_service, mock_station_config):
        """
        RF03: Obstruction handling and incident detection
        RN03: Absence of samples
        Description: Evaluates system behavior when the API returns no results for the time range.
        """
        video_service._token = "fake_token"
        
        mock_response = MagicMock()
        mock_response.json.return_value = {'data': {'location': {'orders': []}}}
        mock_post.return_value = mock_response

        result_url = video_service.get_video_url_from_api(mock_station_config, "2026-07-06", 18)
        
        assert result_url is None

    @patch('app.services.video_service.requests.post')
    @patch.object(VideoService, '_authenticate_cognito', return_value=True)
    def test_get_video_url_pagination(self, mock_auth, mock_post, video_service, mock_station_config):
        """
        RF01: Video sample processing
        RN01: Time slots
        Description: Verifies that the system correctly paginates through API results until a matching URL is found.
        """
        video_service._token = "fake_token"
        test_date = "2026-07-06"
        target_hour = 12
        matching_time = "12-00-00" 

        empty_response = MagicMock()
        empty_response.json.return_value = {
            'data': {'location': {'orders': [{
                'stationVideos': [{'stationName': 'Front Line', 'videoUrl': f'https://s3.aws.com/videos/{test_date}.08-00-00.mp4'}]
            }]}}
        }
        valid_response = MagicMock()
        valid_response.json.return_value = {
            'data': {'location': {'orders': [{
                'stationVideos': [{'stationName': 'Front Line', 'videoUrl': f'https://s3.aws.com/videos/{test_date}.{matching_time}.mp4'}]
            }]}}
        }
        mock_post.side_effect = [empty_response, valid_response]
        result_url = video_service.get_video_url_from_api(mock_station_config, test_date, target_hour)
        assert result_url == f'https://s3.aws.com/videos/{test_date}.{matching_time}.mp4'
        assert mock_post.call_count == 2
    
    @patch('app.services.video_service.cv2.VideoCapture')
    def test_capture_burst_frames_ignores_dark_frames(self, mock_video_capture, video_service):
        """
        RF03: Obstruction handling and incident detection
        RN06: Adaptation to occlusions
        Description: Evaluates that the service ignores dark frames where the pixel mean is below the threshold.
        """
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda prop: 30.0 if prop == 5 else 300.0 
        
        dark_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        mock_cap.read.return_value = (True, dark_frame)
        
        mock_video_capture.return_value = mock_cap

        results = video_service.capture_burst_frames("fake_video_url.mp4", burst_size=3)
        
        assert len(results) == 0
        mock_cap.release.assert_called_once()

    @patch('app.services.video_service.cv2.VideoCapture')
    def test_capture_burst_frames_success(self, mock_video_capture, video_service):
        """
        RF01: Video sample processing
        RN05: Sample states
        Description: Evaluates the successful extraction of a specified quantity of valid frames.
        """
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda prop: 30.0 if prop == 5 else 300.0 
        
        bright_frame = np.full((720, 1280, 3), 100, dtype=np.uint8)
        mock_cap.read.return_value = (True, bright_frame)
        
        mock_video_capture.return_value = mock_cap

        results = video_service.capture_burst_frames("fake_video_url.mp4", burst_size=3)
        
        assert len(results) == 3
        mock_cap.release.assert_called_once()

    @patch('app.services.video_service.cv2.VideoCapture')
    def test_capture_burst_frames_short_video(self, mock_video_capture, video_service):
        """
        RF03: Obstruction handling and incident detection
        RN05: Sample states
        Description: Evaluates that the service returns an empty list if the video contains fewer frames than required.
        """
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.return_value = 50.0 
        
        mock_video_capture.return_value = mock_cap

        results = video_service.capture_burst_frames("fake_short_video.mp4")
        
        assert len(results) == 0
        mock_cap.release.assert_called_once()

    @patch('app.services.video_service.cv2.imencode')
    @patch('app.services.video_service.cv2.VideoCapture')
    def test_get_frame_as_bytes_success(self, mock_video_capture, mock_imencode, video_service):
        """
        RF09: Video sample playback
        RN08: Manual audit modification
        Description: Verifies that a specific frame is captured and converted correctly to a byte array.
        """
        mock_cap = MagicMock()
        mock_cap.read.return_value = (True, np.zeros((10, 10, 3), dtype=np.uint8))
        mock_video_capture.return_value = mock_cap
        
        mock_imencode.return_value = (True, np.array([1, 2, 3], dtype=np.uint8))
        
        result_bytes = video_service.get_frame_as_bytes("fake_video_url.mp4", 15.5)
        
        assert result_bytes == b'\x01\x02\x03'
        mock_cap.release.assert_called_once()
        mock_imencode.assert_called_once()

    def test_get_frame_as_bytes_invalid_url(self, video_service):
        """
        RF09: Video sample playback
        RN03: Absence of samples
        Description: Evaluates that the function returns None for an invalid video URL.
        """
        result_bytes = video_service.get_frame_as_bytes("N/A", 10.0)
        assert result_bytes is None
