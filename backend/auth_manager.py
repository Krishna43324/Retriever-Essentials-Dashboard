"""
Class to handle authentication and authorization for the dashboard.

authorize() is implemented. authenticate() is still a skeleton: the login
route in flask_start.py currently checks bcrypt hashes itself, and this method
is to be filled in when that logic moves here.
"""

from user import User


class AuthManager:

    # Actions that map directly onto a User permission method.
    # "delete_dataset" is handled separately because it also needs the id of
    # the user who uploaded the dataset.
    SIMPLE_ACTIONS = {
        "upload": "can_upload",
        "manage_accounts": "can_manage_accounts",
        "view_dashboard": "can_view_dashboard",
    }

    def __init__(self, database_manager):
        # Store the database manager for accessing user information.
        # Any object exposing get_user_by_id(user_id) works, including the
        # `database` module.
        self.database_manager = database_manager

    def authenticate(self, username, password):
        # Verify the username and password
        pass

    def authorize(self, user_id, action, resource_owner_id=None):
        """
        Check whether a user has permission to perform an action.

        user_id: ID of the user asking to perform the action
        action: "upload", "manage_accounts", "view_dashboard",
                or "delete_dataset"
        resource_owner_id: for "delete_dataset", the ID of the user who
                uploaded the dataset

        Returns True only when the action is allowed. Anything unexpected
        (bad ID, unknown user, unknown action, invalid stored role) is denied.
        """
        # Reject IDs that are not positive integers (bool is an int subclass)
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            return False

        # Look up the user's current role in the database
        row = self.database_manager.get_user_by_id(user_id)
        if row is None:
            return False

        # Build a User so the role rules live in one place (user.py)
        try:
            user = User(row["user_id"], row["username"], row["role"])
        except ValueError:
            # The stored role is not a valid role, so deny
            return False

        # Dataset deletion depends on who owns the dataset
        if action == "delete_dataset":
            if resource_owner_id is None:
                return False
            return user.can_delete_dataset(resource_owner_id)

        # Every other supported action maps to one permission method
        method_name = self.SIMPLE_ACTIONS.get(action)
        if method_name is None:
            return False
        return getattr(user, method_name)()