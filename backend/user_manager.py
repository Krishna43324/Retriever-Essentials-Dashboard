"""
skeleton code
class to handle account manager, authority based on role,
account ownership, etc.
to be implement 
"""
 
class UserManager:
 
    def __init__(self, database_manager):
        # Store the database manager for accessing user accounts
        self.database_manager = database_manager
 
    def create_user(self, admin_id, user_data):
        # Create a new account after checking admin permissions
        pass
 
    def get_user(self, user_id):
        """
        Retrieve information about a specific user.
 
        Returns a dictionary with user_id, username, email, role, dep_id and
        date_created, or None if the ID is invalid or no such user exists.
        The password hash is never included.
        """
        # Reject IDs that are not positive integers (bool is an int subclass)
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            return None
 
        row = self.database_manager.get_user_by_id(user_id)
        if row is None:
            return None
 
        # Copy only the safe fields so nothing sensitive can leak through
        created = row.get("date_created")
        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "email": row.get("email"),
            "role": row["role"],
            "dep_id": row.get("dep_id"),
            "date_created": created.isoformat() if created else None,
        }
 
    def get_all_users(self, admin_id):
        # Retrieve all user accounts for an administrator
        pass
 
    def update_user(self, admin_id, user_id, updated_data):
        # Update another user's account information
        pass
 
    def update_own_profile(self, user_id, updated_data):
        # Allow users to update permitted personal information
        pass
 
    def delete_user(self, admin_id, user_id):
        # Delete an account after checking admin permissions
        pass
 
    def change_user_role(self, admin_user, target_user, new_role):
        # Check whether the requesting user is an admin
        if not admin_user.can_manage_accounts():
            return False
 