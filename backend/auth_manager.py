# auth_manager_test.py
# Unit tests for AuthManager.authorize().
# A fake database is used so no MySQL server is needed.
 
import unittest
 
from auth_manager import AuthManager
 
 
class FakeDatabase:
    """Stands in for database.py with a few in-memory users."""
 
    USERS = {
        1: {"user_id": 1, "username": "admin1", "role": "admin"},
        2: {"user_id": 2, "username": "staff1", "role": "staff"},
        3: {"user_id": 3, "username": "viewer1", "role": "viewer"},
        4: {"user_id": 4, "username": "broken", "role": "superuser"},
    }
 
    def get_user_by_id(self, user_id):
        return self.USERS.get(user_id)
 
 
class TestAuthManager(unittest.TestCase):
 
    def setUp(self):
        self.auth = AuthManager(FakeDatabase())
 
    def test_admin_allowed_everything(self):
        self.assertTrue(self.auth.authorize(1, "upload"))
        self.assertTrue(self.auth.authorize(1, "manage_accounts"))
        self.assertTrue(self.auth.authorize(1, "view_dashboard"))
 
    def test_staff_can_upload_but_not_manage_accounts(self):
        self.assertTrue(self.auth.authorize(2, "upload"))
        self.assertFalse(self.auth.authorize(2, "manage_accounts"))
 
    def test_viewer_can_only_view_dashboard(self):
        self.assertTrue(self.auth.authorize(3, "view_dashboard"))
        self.assertFalse(self.auth.authorize(3, "upload"))
        self.assertFalse(self.auth.authorize(3, "manage_accounts"))
 
    def test_admin_can_delete_any_dataset(self):
        self.assertTrue(self.auth.authorize(1, "delete_dataset", resource_owner_id=2))
 
    def test_staff_can_delete_only_own_dataset(self):
        self.assertTrue(self.auth.authorize(2, "delete_dataset", resource_owner_id=2))
        self.assertFalse(self.auth.authorize(2, "delete_dataset", resource_owner_id=3))
 
    def test_delete_without_owner_is_denied(self):
        self.assertFalse(self.auth.authorize(1, "delete_dataset"))
 
    def test_unknown_action_is_denied(self):
        self.assertFalse(self.auth.authorize(1, "launch_rockets"))
 
    def test_unknown_user_is_denied(self):
        self.assertFalse(self.auth.authorize(999, "view_dashboard"))
 
    def test_invalid_user_ids_are_denied(self):
        for bad_id in (0, -1, None, "1", True, 1.5):
            self.assertFalse(self.auth.authorize(bad_id, "view_dashboard"))
 
    def test_invalid_stored_role_is_denied(self):
        self.assertFalse(self.auth.authorize(4, "view_dashboard"))
 
 
if __name__ == "__main__":
    unittest.main()
 