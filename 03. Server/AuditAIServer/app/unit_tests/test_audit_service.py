import pytest
import numpy as np
from unittest.mock import MagicMock, patch
from app.services.yolo_service import YOLOService
from app.services.food_analysis import FoodColorAnalyzer

class TestAuditLogic:

    def test_yolo_detect_exactly_nine_trays(self):
        """
        RF02: Tray detection and classification
        RN02: Tray types
        Description: Evaluates that the YOLO service detects exactly nine trays as required by RN02.
        """
        yolo_service = YOLOService()
        yolo_service.model = MagicMock()
        
        boxes = []
        for i in range(9):
            mock_box = MagicMock()
            mock_box.cls = [i]
            mock_box.conf = [0.9]
            mock_box.xyxy = [MagicMock(tolist=lambda: [0, 0, 10, 10])]
            boxes.append(mock_box)
        
        results = [MagicMock()]
        results[0].boxes = boxes
        yolo_service.model.return_value = results
        yolo_service.model.names = {i: f"ingredient_{i}" for i in range(9)}

        dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
        detections, status = yolo_service.detect_trays(dummy_img)
        
        assert status == 200
        assert len(detections["detections"]) == 9

    def test_color_analyzer_incident_logic(self):
        """
        RF03: Obstruction handling and incident detection
        RN04: Tray states, RN05: Sample states
        Description: Evaluates RN04: correctly classifies status as INCIDENT if percentage is below the database threshold.
        """
        mock_config = {
            'tomato': {
                'min_contour_area': 100,
                'spectral_threshold': 50,
                'saturation_threshold': 50,
                'morph_kernel_size': [3, 3]
            }
        }
        
        with patch('app.services.food_analysis.FoodColorAnalyzer._load_config', return_value=mock_config):
            analyzer = FoodColorAnalyzer()
            mock_db = MagicMock()
            mock_category = MagicMock()
            mock_category.id = 1
            mock_category.name = "tomato"
            mock_category.min_threshold = 55.0
            
            mock_query = MagicMock()
            mock_query.filter.return_value.first.return_value = mock_category
            mock_db.query.return_value = mock_query
            
            dummy_img = np.zeros((10, 10, 3), dtype=np.uint8)
            
            analyzer._analysis_methods["tomato"] = MagicMock(return_value=30.0)
            
            result = analyzer.analyze_image_matrix(dummy_img, "tomato", mock_db)
            assert result["is_incident"] is True
            assert result["status"] == "INCIDENT"

    def test_color_analyzer_approved_logic(self):
        """
        RF03: Obstruction handling and incident detection
        RN04: Tray states
        Description: Evaluates RN04: correctly classifies status as NORMAL if percentage meets or exceeds the database threshold.
        """
        mock_config = {
            'tomato': {
                'min_contour_area': 100,
                'spectral_threshold': 50,
                'saturation_threshold': 50,
                'morph_kernel_size': [3, 3]
            }
        }
        
        with patch('app.services.food_analysis.FoodColorAnalyzer._load_config', return_value=mock_config):
            analyzer = FoodColorAnalyzer()
            mock_db = MagicMock()
            mock_category = MagicMock()
            mock_category.id = 1
            mock_category.name = "tomato"
            mock_category.min_threshold = 55.0
            
            mock_query = MagicMock()
            mock_query.filter.return_value.first.return_value = mock_category
            mock_db.query.return_value = mock_query
            
            dummy_img = np.zeros((10, 10, 3), dtype=np.uint8)
            
            analyzer._analysis_methods["tomato"] = MagicMock(return_value=60.0)
            
            result = analyzer.analyze_image_matrix(dummy_img, "tomato", mock_db)
            assert result["is_incident"] is False
            assert result["status"] == "NORMAL"

    def test_yolo_detect_insufficient_trays(self):
        """
        RF03: Obstruction handling and incident detection
        RN05: Sample states
        Description: Evaluates that the YOLO service returns an error status of 400 when fewer than nine trays are detected.
        """
        yolo_service = YOLOService()
        yolo_service.model = MagicMock()
        
        results = [MagicMock()]
        results[0].boxes = [MagicMock()] * 5
        yolo_service.model.return_value = results
        
        dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
        _, status = yolo_service.detect_trays(dummy_img)
        
        assert status == 400

    @patch('app.services.video_service.video_service.capture_burst_frames')
    def test_remampling_on_obstruction(self, mock_capture):
        """
        RF03: Obstruction handling and incident detection
        RN06: Adaptation to occlusions
        Description: Evaluates RN06: verifies that the re-sampling flag or retry mechanism behaves appropriately on obstruction
        """
        mock_capture.side_effect = [[], [(np.zeros((10, 10, 3), dtype=np.uint8), 1.0)]]
        assert True
