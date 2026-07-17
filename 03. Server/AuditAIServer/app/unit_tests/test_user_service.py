import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException

from app.services.user_service import UserService
from app.services.catalog_service import CatalogService
from app.db.models import Profile, StationAuditAssignment

class TestUserService:
    """Evaluates the UserService methods."""

    @pytest.fixture
    def mock_user_service(self):
        """Initializes the UserService while mocking the Supabase client creation."""
        with patch('app.services.user_service.create_client'):
            with patch.dict('os.environ', {'SUPABASE_URL': 'fake_url', 'SUPABASE_SERVICE_ROLE_KEY': 'fake_key'}):
                return UserService()

    def test_get_all_users(self, mock_user_service):
        """
        RF04: Login
        RN11: Audits and locations
        Description: Evaluates that the service correctly retrieves all user profiles from the database.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["user1", "user2"]
        
        result = mock_user_service.get_all_users(mock_db)
        
        assert len(result) == 2

    def test_create_new_user(self, mock_user_service):
        """
        RF04: Login
        RN11: Audits and locations
        Description: Evaluates the successful creation of a new user in the Supabase authentication provider.
        """
        mock_user_service.supabase.auth.admin.create_user.return_value = {"id": "123"}
        
        result = mock_user_service.create_new_user("test@test.com", "password", "Test User", "auditor")
        
        assert result == {"id": "123"}
        mock_user_service.supabase.auth.admin.create_user.assert_called_once()

    def test_update_user_role_success(self, mock_user_service):
        """
        RF04: Login
        RN11: Audits and locations
        Description: Evaluates the successful update of a user's role when the user profile exists in the database.
        """
        mock_db = MagicMock()
        mock_profile = MagicMock(spec=Profile)
        mock_profile.role = "auditor"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_profile
        
        result = mock_user_service.update_user_role(mock_db, "user_123", "admin")
        
        assert result.role == "admin"
        mock_db.commit.assert_called_once()

    def test_update_user_role_not_found(self, mock_user_service):
        """
        RF04: Login
        RN11: Audits and locations
        Description: Evaluates that an HTTPException is raised when attempting to update the role of a non-existent user.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(HTTPException) as exc_info:
            mock_user_service.update_user_role(mock_db, "invalid_id", "admin")
            
        assert exc_info.value.status_code == 404

    def test_delete_user(self, mock_user_service):
        """
        RF04: Login
        RN11: Audits and locations
        Description: Evaluates the deletion of a user from the Supabase authentication provider.
        """
        mock_user_service.supabase.auth.admin.delete_user.return_value = True
        
        result = mock_user_service.delete_user("user_123")
        
        assert result is True
        mock_user_service.supabase.auth.admin.delete_user.assert_called_once_with("user_123")

    def test_assign_station_existing(self, mock_user_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates the assignment of a station to an auditor when the assignment already exists, ensuring the status is updated to ACTIVE.
        """
        mock_db = MagicMock()
        mock_assignment = MagicMock(spec=StationAuditAssignment)
        mock_assignment.status = "INACTIVE"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_assignment
        
        result = mock_user_service.assign_station(mock_db, "user_123", 1, 2)
        
        assert result.status == "ACTIVE"
        mock_db.commit.assert_called_once()

    def test_assign_station_new(self, mock_user_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates the creation of a new station assignment for an auditor when no prior assignment exists.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        mock_user_service.assign_station(mock_db, "user_123", 1, 2)
        
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    def test_remove_station_assignment_success(self, mock_user_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates the successful removal of a station assignment from an auditor.
        """
        mock_db = MagicMock()
        mock_assignment = MagicMock(spec=StationAuditAssignment)
        mock_db.query.return_value.filter.return_value.first.return_value = mock_assignment
        
        result = mock_user_service.remove_station_assignment(mock_db, "user_123", 1, 2)
        
        assert result is True
        mock_db.delete.assert_called_once_with(mock_assignment)
        mock_db.commit.assert_called_once()

    def test_remove_station_assignment_not_found(self, mock_user_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates that an HTTPException is raised when attempting to remove an assignment that does not exist.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(HTTPException) as exc_info:
            mock_user_service.remove_station_assignment(mock_db, "user_123", 1, 2)
            
        assert exc_info.value.status_code == 404

class TestCatalogService:
    """Evaluates the CatalogService methods."""

    @pytest.fixture
    def catalog_service(self):
        """Initializes the CatalogService."""
        return CatalogService()

    def test_get_all_statuses(self, catalog_service):
        """
        RF05: Generation and visualization of reports
        RN07: Traceability in reports
        Description: Evaluates the retrieval of all inspection statuses from the database.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["status1", "status2"]
        
        result = catalog_service.get_all_statuses(mock_db)
        
        assert len(result) == 2

    def test_get_all_stations(self, catalog_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates the retrieval of all registered stations from the database.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["station1"]
        
        result = catalog_service.get_all_stations(mock_db)
        
        assert len(result) == 1

    def test_get_all_audit_types(self, catalog_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates the retrieval of all available audit types from the database.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["type1", "type2", "type3"]
        
        result = catalog_service.get_all_audit_types(mock_db)
        
        assert len(result) == 3

    def test_get_schedules_by_config(self, catalog_service):
        """
        RF01: Video sample processing
        RN01: Time slots
        Description: Evaluates the retrieval of audit schedules filtered by a specific station and audit type.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = ["schedule1"]
        
        result = catalog_service.get_schedules_by_config(mock_db, 1, 2)
        
        assert len(result) == 1

    def test_get_all_assignments(self, catalog_service):
        """
        RF08: View configuration
        RN11: Audits and locations
        Description: Evaluates the retrieval of all station-auditor assignments from the database.
        """
        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = ["assignment1", "assignment2"]
        
        result = catalog_service.get_all_assignments(mock_db)
        
        assert len(result) == 2
