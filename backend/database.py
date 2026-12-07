"""MySQL connection helpers for the Retriever Essentials Dashboard.
 
Configuration is read from environment variables so the same code works
with a local MySQL server and with the MySQL service in Docker Compose.
"""
 
import os
import time
import json
from typing import Any, Optional
 
import mysql.connector
from mysql.connector import Error
 
 
def _database_config() -> dict:
    """Build a fresh connector configuration from the current environment."""
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "retriever_dashboard"),
        "connection_timeout": int(os.getenv("DB_CONNECTION_TIMEOUT", "10")),
        "charset": "utf8mb4",
        "collation": "utf8mb4_0900_ai_ci",
    }
 
 
def get_db_connection():
    """Open and return a MySQL connection. The caller must close it."""
    return mysql.connector.connect(**_database_config())
 
 
def check_database_connection() -> bool:
    """Return True when MySQL can execute a simple query."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        return bool(cursor.fetchall())  # one row back means the query ran
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()
 
 
def wait_for_database(
    attempts: Optional[int] = None, delay_seconds: Optional[float] = None
) -> None:
    """Retry the connection during startup while the DB service becomes ready."""
    attempts = attempts or int(os.getenv("DB_STARTUP_ATTEMPTS", "20"))
    delay_seconds = (
        delay_seconds
        if delay_seconds is not None
        else float(os.getenv("DB_STARTUP_DELAY", "2"))
    )
 
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            if check_database_connection():
                print("Connected to MySQL database successfully.")
                return
        except Error as error:
            last_error = error
            print(f"Waiting for MySQL ({attempt}/{attempts}): {error}")
        if attempt < attempts:
            time.sleep(delay_seconds)
 
    raise RuntimeError(
        f"Could not connect to MySQL after {attempts} attempts. "
        "Check DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, and DB_NAME."
    ) from last_error
 
 
# ---------------------------------------------------------------------------
# Query helpers
#
# Every helper opens its own short-lived connection and always closes it, so
# callers never have to manage connections or cursors.
# ---------------------------------------------------------------------------
 
DEFAULT_DEPARTMENT = "Retriever Essentials"
 
 
def _run(
    query: str, params: tuple = (), *, fetch: str = "none", commit: bool = False
) -> Any:
    """Run one query. fetch is 'one', 'all', or 'none'. Returns rows or lastrowid."""
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(query, params)
        if fetch == "one":
            result = cursor.fetchone()
        elif fetch == "all":
            result = cursor.fetchall()
        else:
            result = cursor.lastrowid
        if commit:
            connection.commit()
        return result
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()
 
 
def get_department_id(name: str = DEFAULT_DEPARTMENT) -> Optional[int]:
    row = _run("SELECT dep_id FROM departments WHERE dep_name = %s", (name,), fetch="one")
    return row["dep_id"] if row else None
 
 
def get_user_by_username(username: str) -> Optional[dict]:
    return _run(
        "SELECT user_id, username, password_hash, role, dep_id, is_active "
        "FROM users WHERE username = %s",
        (username,),
        fetch="one",
    )
 
 
def create_user(username: str, password_hash: str, role: str = "staff",
                dep_id: Optional[int] = None) -> int:
    """Insert a user and return the new user_id. Raises IntegrityError on duplicates."""
    return _run(
        "INSERT INTO users (username, password_hash, role, dep_id) "
        "VALUES (%s, %s, %s, %s)",
        (username, password_hash, role, dep_id),
        commit=True,
    )
 
 
def ensure_admin_user(username: str, password: str) -> None:
    """Create the bootstrap admin account if no admin exists yet.
 
    Credentials come from ADMIN_USERNAME / ADMIN_PASSWORD. Only the bcrypt
    hash is stored. Does nothing when an admin already exists, so changing the
    env var later will not overwrite or duplicate accounts.
    """
    import bcrypt  # local import keeps this module importable without bcrypt
 
    if not username or not password:
        print("ADMIN_USERNAME / ADMIN_PASSWORD not set; skipping admin bootstrap.")
        return
    existing = _run("SELECT user_id FROM users WHERE role = 'admin' LIMIT 1", fetch="one")
    if existing:
        return
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    create_user(username, hashed, role="admin", dep_id=get_department_id())
    print(f"Created bootstrap admin user '{username}'.")
 
 
def get_csv_by_dataset_name(dataset_name: str) -> Optional[dict]:
    return _run(
        "SELECT csv_id, dataset_name, file_path, uploader_id "
        "FROM csv_files WHERE dataset_name = %s",
        (dataset_name,),
        fetch="one",
    )

def get_all_csv_datasets():
    return _run(
        "SELECT dataset_name FROM csv_files ORDER BY dataset_name",
        fetch="all",
    )
 
def insert_csv_file(dataset_name: str, file_name: str, file_path: str,
                    file_size_bytes: int, row_count: int, uploader_id: int,
                    dep_id: Optional[int] = None) -> int:
    return _run(
        "INSERT INTO csv_files (dataset_name, file_name, file_path, "
        "file_size_bytes, row_count, uploader_id, dep_id) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (dataset_name, file_name, file_path, file_size_bytes, row_count,
         uploader_id, dep_id),
        commit=True,
    )
 
 
def delete_csv_file(csv_id: int) -> None:
    _run("DELETE FROM csv_files WHERE csv_id = %s", (csv_id,), commit=True)


def get_user_by_id(user_id: int) -> Optional[dict]:
    """Return one user's profile by id, or None. Never selects password_hash."""
    return _run(
        "SELECT user_id, username, email, role, dep_id, date_created "
        "FROM users WHERE user_id = %s",
        (user_id,),
        fetch="one",
    )


def get_csv_by_id(csv_id: int) -> Optional[dict]:
    """Return the stored metadata for one uploaded CSV by id, or None."""
    return _run(
        "SELECT csv_id, dataset_name, file_name, file_path, file_size_bytes, "
        "row_count, upload_date, uploader_id, dep_id, shared "
        "FROM csv_files WHERE csv_id = %s",
        (csv_id,),
        fetch="one",
    )
def save_chart(
    csv_id: int,
    dep_id: int,
    created_by: int,
    chart_name: str,
    chart_type: str,
    aggregation: str,
    group_column: Optional[str],
    numeric_columns: list,
    visibility: str = "shared") -> int:
    """
    Save a chart configuration and associate it with a CSV dataset.

    Return the figure ID of the newly created chart.
    Both records must be saved successfully before committing.
    """

    # Initialize the database connection and cursor
    connection = None
    cursor = None

    try:
        # Open a connection to the MySQL database
        connection = get_db_connection()

        # Create a cursor to execute SQL queries
        cursor = connection.cursor()

        # Start a transaction for saving the chart
        connection.start_transaction()

        # Convert the selected numerical columns into JSON
        numeric_columns_json = json.dumps(numeric_columns)

        # Create the query for saving the chart configuration
        figure_query = """
            INSERT INTO figures (
                dep_id,
                created_by,
                chart_name,
                chart_type,
                aggregation,
                group_column,
                numeric_columns,
                visibility
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """

        # Store the values that will be inserted into the table
        figure_values = (
            dep_id,
            created_by,
            chart_name,
            chart_type,
            aggregation,
            group_column,
            numeric_columns_json,
            visibility
        )

        # Insert the chart configuration into the figures table
        cursor.execute(figure_query, figure_values)

        # Retrieve the ID of the newly created chart
        figure_id = cursor.lastrowid

        # Create the query for connecting the chart to its dataset
        dataset_query = """
            INSERT INTO figure_datasets (
                figure_id,
                csv_id
            )
            VALUES (%s, %s)
        """

        # Associate the newly created chart with its CSV dataset
        cursor.execute(dataset_query, (figure_id, csv_id))

        # Save both changes permanently to the database
        connection.commit()

        # Return the ID of the newly created chart
        return figure_id

    except Exception:

        # Undo the database changes if either query fails
        if connection is not None:
            connection.rollback()

        # Pass the error back to the function that called save_chart
        raise

    finally:

        # Close the cursor after completing the database operations
        if cursor is not None:
            cursor.close()

        # Close the database connection
        if connection is not None:
            connection.close()

def get_saved_charts() -> list:
    """
    Retrieve all saved charts and their associated datasets.

    Currently, all authenticated users can access all saved charts.
    """

    # Create a query to retrieve chart configurations
    query = """
        SELECT
            f.figure_id,
            f.dep_id,
            f.created_by,
            f.chart_name,
            f.chart_type,
            f.aggregation,
            f.group_column,
            f.numeric_columns,
            f.visibility,
            f.caption,
            f.date_created,
            f.location_x,
            f.location_y,
            f.x_axis_label,
            f.y_axis_label,
            c.csv_id,
            c.dataset_name,
            c.file_path

        FROM figures AS f

        JOIN figure_datasets AS fd
            ON f.figure_id = fd.figure_id

        JOIN csv_files AS c
            ON fd.csv_id = c.csv_id

        ORDER BY f.date_created DESC, f.figure_id DESC
    """

    # Execute the query and retrieve all saved charts
    charts = _run(query, fetch="all")

    # Loop through each saved chart
    for chart in charts:

        # Retrieve the numerical columns stored in JSON format
        numeric_columns = chart["numeric_columns"]

        # Convert the JSON string back into a Python list
        if isinstance(numeric_columns, str):
            chart["numeric_columns"] = json.loads(numeric_columns)

    # Return all saved chart configurations
    return charts

# Delete a saved chart from the database
def delete_chart(figure_id: int) -> bool:

    # Establish a connection to the database
    connection = get_db_connection()

    # Create a cursor to execute SQL queries
    cursor = connection.cursor()

    try:

        # Create the SQL query to delete the selected chart
        query = """
            DELETE FROM figures
            WHERE figure_id = %s
        """

        # Execute the query using the chart's unique ID
        cursor.execute(query, (figure_id,))

        # Check whether a chart was successfully deleted
        deleted = cursor.rowcount > 0

        # Save the changes to the database
        connection.commit()

        # Return whether the chart was deleted
        return deleted

    except Exception:

        # Undo the changes if an error occurs
        connection.rollback()

        # Return the error to the calling function
        raise

    finally:

        # Close the cursor
        cursor.close()

        # Close the database connection
        connection.close()

        
def get_all_users() -> list[dict]:
    """Return account details for the admin account-management page."""
    return _run(
        "SELECT user_id, username, role, is_active "
        "FROM users ORDER BY username",
        fetch="all",
    )

def set_user_active(user_id: int, is_active: bool) -> bool:
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "UPDATE users SET is_active = %s WHERE user_id = %s",
            (is_active, user_id),
        )
        updated = cursor.rowcount > 0
        connection.commit()
        return updated
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()

def set_user_role(user_id: int, role: str) -> bool:
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "UPDATE users SET role = %s WHERE user_id = %s",
            (role, user_id),
        )
        updated = cursor.rowcount > 0
        connection.commit()
        return updated
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()