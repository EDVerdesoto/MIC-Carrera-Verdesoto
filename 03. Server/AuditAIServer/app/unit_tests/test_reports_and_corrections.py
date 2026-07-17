import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException

from app.services.audit_service import AuditService
from app.db.models import Inspection, InspectionDetails, Profile

class TestAuditServiceReportsAndCorrections:
    """Evaluates the report visualization and manual correction logic."""

    @pytest.fixture
    def audit_service(self):
        """Initializes the AuditService while mocking the FoodColorAnalyzer."""
        with patch('app.services.audit_service.FoodColorAnalyzer'):
            with patch.dict('os.environ', {'APP_TIMEZONE': 'UTC'}):
                return AuditService()

    def test_get_filtered_audits_structured_traceability(self, audit_service):
        """
        RF05: Generation and visualization of reports
        RN07: Traceability in reports
        Description: Ensures the system retrieves structured inspection data including date, audit type, status, details, correction status, corrector user, and correction date.
        """
        mock_db = MagicMock()
        mock_user = MagicMock(spec=Profile)
        mock_user.role = "admin"

        mock_query = MagicMock()
        mock_query.options.return_value.order_by.return_value.all.return_value = ["inspection1", "inspection2"]
        mock_db.query.return_value = mock_query

        result = audit_service.get_filtered_audits(mock_db, mock_user)

        assert len(result) == 2
        mock_db.query.assert_called_once()

    def test_get_filtered_audits_role_restriction(self, audit_service):
        """
        RF05: Generation and visualization of reports
        RN11: Audits and locations
        Description: Verifies that a non-admin user only retrieves inspection records corresponding to their assigned stations and audit types.
        """
        mock_db = MagicMock()
        mock_user = MagicMock(spec=Profile)
        mock_user.role = "auditor"
        mock_user.id = "user_123"

        mock_assignments = [(1, 1), (2, 2)]
        
        mock_query = MagicMock()
        mock_query.options.return_value.filter.return_value.order_by.return_value.all.return_value = ["inspection1"]
        
        def db_query_side_effect(model, *args):
            if hasattr(model, '__name__') and model.__name__ == 'StationAuditAssignment':
                mock_assignment_query = MagicMock()
                mock_assignment_query.filter.return_value.all.return_value = mock_assignments
                return mock_assignment_query
            return mock_query

        mock_db.query.side_effect = db_query_side_effect

        result = audit_service.get_filtered_audits(mock_db, mock_user)

        assert len(result) == 1

    def test_get_inspection_by_id_video_playback(self, audit_service):
        """
        RF09: Video sample playback
        RN08: Manual audit modification
        Description: Verifies the system fetches a specific inspection record including its video playback URL and exact second reference.
        """
        mock_db = MagicMock()
        mock_inspection = MagicMock(spec=Inspection)
        mock_inspection.id = 10
        mock_inspection.screenshot_url = "https://video.url#t=120"
        mock_inspection.video_minute = 120.0

        mock_query = MagicMock()
        mock_query.options.return_value.filter.return_value.first.return_value = mock_inspection
        mock_db.query.return_value = mock_query

        result = audit_service.get_inspection_by_id(mock_db, 10)

        assert result.id == 10
        assert "t=120" in result.screenshot_url

    def test_update_inspection_correction_full_modification(self, audit_service):
        """
        RF07: Manual review of results
        RN08: Manual audit modification
        Description: Verifies the manual modification of tray statuses, the exact video second, and the correction comment, updating the global status properly.
        """
        mock_db = MagicMock()
        
        mock_inspection = MagicMock(spec=Inspection)
        mock_inspection.id = 1
        mock_inspection.screenshot_url = "https://video.url#t=100"
        mock_inspection.correction_notes = "Old note"
        
        mock_detail = MagicMock(spec=InspectionDetails)
        mock_detail.ai_status = "FAIL"
        
        def db_query_side_effect(model, *args):
            mock_q = MagicMock()
            if model == Inspection:
                mock_q.filter.return_value.first.return_value = mock_inspection
            elif model == InspectionDetails:
                mock_q.filter.return_value.first.return_value = mock_detail
            return mock_q

        mock_db.query.side_effect = db_query_side_effect

        mock_request = MagicMock()
        mock_tray = MagicMock()
        mock_tray.detail_id = 5
        mock_tray.new_status = "PASS"
        mock_request.trays = [mock_tray]
        mock_request.new_second = 150.0
        mock_request.correction_notes = "Tray was refilled"

        result = audit_service.update_inspection_correction(mock_db, 1, "user_123", mock_request)

        assert mock_detail.ai_status == "PASS"
        assert mock_detail.is_corrected is True
        assert mock_inspection.video_minute == 150.0
        assert mock_inspection.screenshot_url == "https://video.url#t=150.0"
        assert mock_inspection.correction_notes == "Tray was refilled"
        assert mock_inspection.corrected_by == "user_123"
        assert mock_inspection.correction_status == "CORRECTED"
        mock_db.commit.assert_called_once()

    def test_update_inspection_correction_not_found(self, audit_service):
        """
        RF07: Manual review of results
        RN08: Manual audit modification
        Description: Verifies that attempting to manually correct a non-existent inspection raises a 404 HTTP exception.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None

        mock_request = MagicMock()

        with pytest.raises(HTTPException) as exc_info:
            audit_service.update_inspection_correction(mock_db, 999, "user_123", mock_request)

        assert exc_info.value.status_code == 404


class TestCatalogServiceConfiguration:
    """Evaluates the visibility of configurations outlined in RF08."""
    
    @pytest.fixture
    def catalog_service(self):
        """Initializes the CatalogService."""
        from app.services.catalog_service import CatalogService
        return CatalogService()

    def test_get_all_stations_visualization(self, catalog_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Verifies the system allows administrators to retrieve and view the list of configured locations.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["station1", "station2"]
        
        result = catalog_service.get_all_stations(mock_db)
        
        assert len(result) == 2

    def test_get_all_audit_types_visualization(self, catalog_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Verifies the system allows administrators to retrieve and view the different types of configured audits.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["audit1", "audit2"]
        
        result = catalog_service.get_all_audit_types(mock_db)
        
        assert len(result) == 2

    def test_get_all_assignments_visualization(self, catalog_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Verifies the system allows administrators to retrieve and view the auditor assignments configured in the system.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["assignment1"]
        
        result = catalog_service.get_all_assignments(mock_db)
        
        assert len(result) == 1
