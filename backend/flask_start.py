import csv
import logging
import os
import re
import secrets
from collections import deque
from functools import wraps
from logging.handlers import RotatingFileHandler
from pathlib import Path

import bcrypt
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from mysql.connector import Error, IntegrityError

curr_file = Path(__file__).resolve()
project_root = curr_file.parent.parent
frontend_dir = project_root / "frontend"

# Load environment variables before importing backend modules
load_dotenv(project_root / ".env")

import database  # noqa: E402
from CSV_uploader import CSVUploader  # noqa: E402
from CSV_validator import CSV_validator  # noqa: E402
from user import User  # noqa: E402

# Import the chart generator to process chart data
from chart_generator import ChartGenerator  # noqa: E402

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", project_root / "uploads"))

# static_url_path="/frontend" so the "/frontend/style.css", "/frontend/js/..."
# and "/frontend/images/..." URLs used by the HTML pages actually resolve.
app = Flask(
    __name__,
    template_folder=str(frontend_dir),
    static_folder=str(frontend_dir),
    static_url_path="/frontend",
)

app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_BYTES", 10 * 1024 * 1024))
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.secret_key = os.getenv("SECRET_KEY")
if not app.secret_key:
    # Fine for local dev, but sessions are invalidated on every restart and
    # are not shared between workers. Set SECRET_KEY for anything real.
    app.secret_key = secrets.token_hex(32)
    app.logger.warning("SECRET_KEY is not set; using a temporary random key.")

# A valid bcrypt hash used to keep login timing similar for unknown usernames.
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt())


# Folder holding auth.log; shared by the logger and the admin log viewer.
LOG_DIR = Path(os.getenv("LOG_DIR", project_root / "logs"))
AUTH_LOG_FILE = LOG_DIR / "auth.log"

# One log line looks like: 2026-12-06 19:48:30,801 INFO [auth] message
_LOG_LINE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ (\w+) \[auth\] (.*)$")


def _setup_auth_logger() -> logging.Logger:
    """Logger for login/logout events: console plus a rotating file."""
    logger = logging.getLogger("auth")
    if logger.handlers:
        return logger  # already configured (e.g. module imported twice)

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s [auth] %(message)s")

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    log_dir = LOG_DIR
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            AUTH_LOG_FILE, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        logger.warning("Could not create log file in %s; logging to console only.", log_dir)

    return logger


auth_logger = _setup_auth_logger()


def _client_ip() -> str:
    """Address of the client making the current request."""
    return request.remote_addr or "unknown"


def init_database() -> None:
    """Wait for MySQL, then make sure the bootstrap admin account exists."""
    database.wait_for_database()
    try:
        database.ensure_admin_user(
            os.getenv("ADMIN_USERNAME", ""), os.getenv("ADMIN_PASSWORD", "")
        )
    except IntegrityError:
        pass  # another worker created it first


init_database()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def current_user():
    """Return a User for the logged-in session, or None."""
    if "user_id" not in session:
        return None
    return User(session["user_id"], session["username"], session["role"])


def api_login_required(permission=None):
    """Require a logged-in user; optionally require a User.can_*() permission."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                return jsonify(success=False, message="Please log in first."), 401
            if permission and not getattr(user, permission)():
                return jsonify(success=False, message="You do not have permission to do that."), 403
            return view(*args, user=user, **kwargs)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@app.route("/")
def pushToLoginPage():
    return render_template("LoginPage.html")


@app.route("/health/db", methods=["GET"])
def database_health():
    """Small endpoint for checking that Flask can reach MySQL."""
    try:
        if database.check_database_connection():
            return jsonify({"status": "ok", "database": "connected"}), 200
        return jsonify({"status": "error", "database": "unavailable"}), 503
    except Error:
        app.logger.exception("Database health check failed")
        return jsonify({"status": "error", "database": "unavailable"}), 503


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    try:
        row = database.get_user_by_username(username)
    except Error:
        app.logger.exception("Login lookup failed")
        # %r quotes the username so newlines can't be used to forge log lines
        auth_logger.error("Login error (database unavailable) for %r from %s", username, _client_ip())
        return render_template(
            "LoginPage.html", error="The database is unavailable. Try again shortly."
        ), 503

    stored_hash = row["password_hash"].encode("utf-8") if row else _DUMMY_HASH
    valid = bcrypt.checkpw(password.encode("utf-8"), stored_hash)

    if row and valid and row["is_active"]:
        session.clear()
        session["user_id"] = row["user_id"]
        session["username"] = row["username"]
        session["role"] = row["role"]
        session["dep_id"] = row["dep_id"]
        auth_logger.info(
            "Login success: user_id=%s username=%r role=%s from %s",
            row["user_id"], row["username"], row["role"], _client_ip(),
        )
        return redirect(url_for("dashboard"))

    # The page shows one generic message; the log records the real reason.
    # Passwords are never logged.
    reason = "unknown username" if row is None else "wrong password"
    auth_logger.warning("Login failed (%s) for %r from %s", reason, username, _client_ip())
    return render_template("LoginPage.html", error="Invalid username or password."), 401


@app.route("/logout")
def logout():
    if "user_id" in session:
        auth_logger.info(
            "Logout: user_id=%s username=%r from %s",
            session["user_id"], session.get("username"), _client_ip(),
        )
    session.clear()
    return redirect(url_for("pushToLoginPage"))


@app.route("/dashboard")
def dashboard():
    if current_user() is None:
        return redirect(url_for("pushToLoginPage"))
    return render_template("Student Data Dashboard.html")


# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------

def _count_csv_rows(path: str) -> int:
    """Number of data rows (header excluded)."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return max(sum(1 for _ in csv.reader(handle)) - 1, 0)


@app.route("/upload-route", methods=["POST"])
@api_login_required("can_upload")
def upload_file(user):
    uploaded_file = request.files.get("dataUpload")
    original_name = getattr(uploaded_file, "filename", "") or ""
    dataset_name = (request.form.get("datasetName") or "").strip() or Path(original_name).stem
    # fieldsToOmit / columnOrRow are collected by the form but not applied yet.

    if not dataset_name:
        return jsonify(success=False, message="Enter a dataset name."), 400

    try:
        if database.get_csv_by_dataset_name(dataset_name):
            return jsonify(success=False, message=f"A dataset named '{dataset_name}' already exists."), 409

        uploader = CSVUploader(CSV_validator(), UPLOAD_DIR)
        result = uploader.upload_file(uploaded_file, user_id=user.user_id)
        if not result["success"]:
            return jsonify(result), 400

        saved_path = result["file_path"]
        try:
            database.insert_csv_file(
                dataset_name=dataset_name,
                file_name=original_name,
                file_path=saved_path,
                file_size_bytes=os.path.getsize(saved_path),
                row_count=_count_csv_rows(saved_path),
                uploader_id=user.user_id,
                dep_id=session.get("dep_id"),
            )
        except Exception:
            # Don't leave an orphaned file on disk if the DB write fails.
            Path(saved_path).unlink(missing_ok=True)
            raise
    except IntegrityError:
        return jsonify(success=False, message=f"A dataset named '{dataset_name}' already exists."), 409
    except Error:
        app.logger.exception("Upload failed: database error")
        return jsonify(success=False, message="Database error while saving the upload."), 500

    result["dataset_name"] = dataset_name
    return jsonify(result)


@app.route("/create-account", methods=["POST"])
@api_login_required("can_manage_accounts")
def createAccount(user):
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    userrole = data.get("role")
    if userrole not in User.VALID_ROLES:
        return jsonify(success=False, message="Choose a valid account role."), 400

    if not username or not password:
        return jsonify(success=False, message="Enter both a username and password."), 400
    if len(username) > 100:
        return jsonify(success=False, message="Username must be 100 characters or fewer."), 400
    if len(password) < 8:
        return jsonify(success=False, message="Password must be at least 8 characters."), 400
    if len(password.encode("utf-8")) > 72:
        return jsonify(success=False, message="Password must be 72 bytes or fewer."), 400

    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    try:
        database.create_user(username, hashed, role=userrole, dep_id=session.get("dep_id"))
    except IntegrityError:
        return jsonify(success=False, message=f"The username '{username}' is already taken."), 409
    except Error:
        app.logger.exception("Create account failed")
        return jsonify(success=False, message="Database error while creating the account."), 500

    return jsonify(success=True, message=f"Account '{username}' created.")


@app.route("/delete-data", methods=["POST"])
@api_login_required()
def deleteData(user):
    data = request.get_json(silent=True) or {}
    dataset_name = (data.get("datasetName") or "").strip()
    if not dataset_name:
        return jsonify(success=False, message="Enter the dataset name."), 400

    try:
        record = database.get_csv_by_dataset_name(dataset_name)
        if record is None:
            return jsonify(success=False, message=f"No dataset named '{dataset_name}'."), 404
        if not user.can_delete_dataset(record["uploader_id"]):
            return jsonify(success=False, message="You do not have permission to delete this dataset."), 403

        database.delete_csv_file(record["csv_id"])
    except Error:
        app.logger.exception("Delete failed")
        return jsonify(success=False, message="Database error while deleting the dataset."), 500

    Path(record["file_path"]).unlink(missing_ok=True)
    return jsonify(success=True, message=f"Dataset '{dataset_name}' deleted.")


@app.route("/create-chart", methods=["POST"])
@api_login_required()
def retrieveDataSet(user):

    # Retrieve the JSON data sent from the frontend
    data = request.get_json(silent=True)

    # Make sure the request contains a valid JSON object
    if not isinstance(data, dict):
        return jsonify(
            success=False,
            message="Invalid chart request."
        ), 400

    # Retrieve the requested action
    action = data.get("action")

    # Retrieve the selected dataset name
    dataset_name = data.get("datasetName")

    # Check whether the requested action is supported
    # Check whether the requested action is supported
    if action not in ["get_columns", "generate_chart", "save_chart"]:
        return jsonify(
            success=False,
            message="Unknown chart action."
        ), 400

    # Check whether the user selected a valid dataset name
    if not isinstance(dataset_name, str) or not dataset_name.strip():
        return jsonify(
            success=False,
            message="Choose a dataset."
        ), 400

    # Remove unnecessary spaces from the dataset name
    dataset_name = dataset_name.strip()

    try:

        # Retrieve the selected dataset information from MySQL
        record = database.get_csv_by_dataset_name(dataset_name)

        # Check whether the selected dataset exists
        if record is None:
            return jsonify(
                success=False,
                message="Dataset not found."
            ), 404

        # Create a ChartGenerator object
        chart_generator = ChartGenerator()

        # Retrieve the CSV file location
        file_path = record["file_path"]

        # ACTION 1: Retrieve available columns
        if action == "get_columns":

            # Retrieve all column names from the CSV file
            columns = chart_generator.get_columns(file_path)

            # Retrieve columns that contain numerical data
            numeric_columns = chart_generator.get_numeric_columns(file_path)

            # Return the available columns to the frontend
            return jsonify(
                success=True,
                columns=columns,
                numeric_columns=numeric_columns
            )

        # ACTION 2 and 3: Generate or save chart data
        elif action in ["generate_chart", "save_chart"]:

            # Retrieve the chart name entered by the user
            chart_name = data.get("chartName")

            # Retrieve the selected chart type
            chart_type = data.get("chartType")

            # Retrieve the selected aggregation method
            aggregation = data.get("aggregation")

            # Retrieve the selected grouping column
            group_column = data.get("groupColumn")

            # Retrieve the selected numerical columns
            numeric_columns = data.get("numericColumns", [])

            # Check whether the user entered a chart name
            if not isinstance(chart_name, str) or not chart_name.strip():
                return jsonify(
                    success=False,
                    message="Enter a chart name."
                ), 400

            # Remove unnecessary spaces from the chart name
            chart_name = chart_name.strip()

            # Make sure the chart name fits in the database
            if len(chart_name) > 255:
                return jsonify(
                    success=False,
                    message="Chart name must be 255 characters or fewer."
                ), 400

            # Check whether the selected chart type is supported
            if chart_type not in ["bar", "line", "pie"]:
                return jsonify(
                    success=False,
                    message="Invalid chart type."
                ), 400

            # Check whether the aggregation method is supported
            if aggregation not in ["sum", "average", "count", "min", "max"]:
                return jsonify(
                    success=False,
                    message="Invalid aggregation method."
                ), 400

            # Allow the user to generate a chart without grouping
            if group_column == "":
                group_column = None

            # Check whether the grouping column has a valid format
            if group_column is not None and not isinstance(group_column, str):
                return jsonify(
                    success=False,
                    message="Invalid grouping column."
                ), 400

            # Make sure the grouping column fits in the database
            if action == "save_chart" and group_column is not None:
                if len(group_column) > 255:
                    return jsonify(
                        success=False,
                        message="Grouping column must be 255 characters or fewer."
                    ), 400

            # Check whether numerical columns were provided as a list
            if not isinstance(numeric_columns, list):
                return jsonify(
                    success=False,
                    message="Invalid numerical column selection."
                ), 400

            # Make sure every selected column is a string
            if any(not isinstance(column, str) for column in numeric_columns):
                return jsonify(
                    success=False,
                    message="Invalid numerical column selection."
                ), 400

            # Count does not require any numerical columns
            if aggregation == "count":
                numeric_columns = []

            # Other operations require at least one numerical column
            elif not numeric_columns:
                return jsonify(
                    success=False,
                    message="Select at least one numerical column."
                ), 400

            # Pie charts only support one numerical dataset
            if chart_type == "pie" and len(numeric_columns) > 1:
                return jsonify(
                    success=False,
                    message="Pie charts only support one numerical column."
                ), 400

            # Generate the chart data using the backend chart generator
            chart_data = chart_generator.generate_chart_data(
                file_path=file_path,
                group_column=group_column,
                numeric_columns=numeric_columns,
                aggregation=aggregation
            )

            # Prevent negative values from being displayed in pie charts
            if chart_type == "pie":
                for dataset in chart_data["datasets"]:
                    for value in dataset["data"]:
                        if value is not None and value < 0:
                            return jsonify(
                                success=False,
                                message="Pie charts cannot contain negative values."
                            ), 400

            # Save the chart if the user selected Add to Dashboard
            if action == "save_chart":

                # Retrieve the department of the logged-in user
                dep_id = session.get("dep_id")

                # Use the default department if the user has no department
                if dep_id is None:
                    dep_id = database.get_department_id()

                # Make sure a valid department is available
                if dep_id is None:
                    return jsonify(
                        success=False,
                        message="No department is available for this chart."
                    ), 400

                # Save the chart configuration and its dataset relationship
                figure_id = database.save_chart(
                    csv_id=record["csv_id"],
                    dep_id=dep_id,
                    created_by=user.user_id,
                    chart_name=chart_name,
                    chart_type=chart_type,
                    aggregation=aggregation,
                    group_column=group_column,
                    numeric_columns=numeric_columns,
                    visibility="shared"
                )

                # Return confirmation that the chart was saved
                return jsonify(
                    success=True,
                    message="Chart added to dashboard successfully.",
                    figure_id=figure_id
                ), 201

            # Return the chart configuration and calculated data
            return jsonify(
                success=True,
                chart_name=chart_name,
                chart_type=chart_type,
                aggregation=aggregation,
                labels=chart_data["labels"],
                datasets=chart_data["datasets"]
            )

    # Handle errors related to the database
    except Error:
        app.logger.exception("Database error loading dataset")

        return jsonify(
            success=False,
            message="Database error loading the dataset."
        ), 500

    # Handle errors related to reading the CSV file
    except (OSError, UnicodeError, csv.Error):
        app.logger.exception("Could not read dataset file")

        return jsonify(
            success=False,
            message="Could not read the dataset file."
        ), 500

    # Handle invalid chart configurations or calculation errors
    except ValueError as error:
        return jsonify(
            success=False,
            message=str(error)
        ), 400

# Retrieve all saved charts for the main dashboard
@app.route("/saved-charts", methods=["GET"])
@api_login_required()
def retrieveSavedCharts(user):

    try:

        # Retrieve all saved chart configurations from MySQL
        saved_charts = database.get_saved_charts()

        # Create a ChartGenerator object
        chart_generator = ChartGenerator()

        # Store the successfully generated charts
        charts = []

        # Store information about charts that could not be generated
        failed_charts = []

        # Go through every saved chart
        for chart in saved_charts:

            try:

                # Generate the chart data using its saved configuration
                chart_data = chart_generator.generate_chart_data(
                    file_path=chart["file_path"],
                    group_column=chart["group_column"],
                    numeric_columns=chart["numeric_columns"],
                    aggregation=chart["aggregation"]
                )

                # Prevent negative values in pie charts
                if chart["chart_type"] == "pie":

                    for dataset in chart_data["datasets"]:

                        for value in dataset["data"]:

                            if value is not None and value < 0:
                                raise ValueError(
                                    "Pie charts cannot contain negative values."
                                )

                # Store the chart information and calculated data
                charts.append({
                    "figure_id": chart["figure_id"],
                    "chart_name": chart["chart_name"],
                    "chart_type": chart["chart_type"],
                    "dataset_name": chart["dataset_name"],
                    "aggregation": chart["aggregation"],
                    "group_column": chart["group_column"],
                    "numeric_columns": chart["numeric_columns"],
                    "labels": chart_data["labels"],
                    "datasets": chart_data["datasets"]
                })

            # Handle errors affecting an individual chart
            except (OSError, UnicodeError, csv.Error, ValueError):

                # Record the error in the Flask application logs
                app.logger.exception(
                    "Could not generate saved chart %s",
                    chart["figure_id"]
                )

                # Record which chart could not be generated
                failed_charts.append({
                    "figure_id": chart["figure_id"],
                    "chart_name": chart["chart_name"],
                    "message": "Could not generate this chart."
                })

        # Return the saved charts to the frontend
        return jsonify(
            success=True,
            charts=charts,
            failed_charts=failed_charts
        ), 200

    # Handle database errors
    except Error:

        # Record the database error
        app.logger.exception("Could not retrieve saved charts")

        # Return an error message to the frontend
        return jsonify(
            success=False,
            message="Could not retrieve saved charts."
        ), 500

# Delete a saved chart from the dashboard
@app.route("/delete-chart/<int:figure_id>", methods=["DELETE"])
@api_login_required()
def deleteChart(user, figure_id):

    try:

        # Check whether the figure ID is valid
        if figure_id <= 0:
            return jsonify(
                success=False,
                message="Invalid chart ID."
            ), 400

        # Delete the selected chart from the database
        deleted = database.delete_chart(figure_id)

        # Check whether the chart exists
        if not deleted:
            return jsonify(
                success=False,
                message="Chart not found."
            ), 404

        # Notify the frontend that the chart was deleted
        return jsonify(
            success=True,
            message="Chart deleted successfully.",
            figure_id=figure_id
        ), 200

    except Error:

        # Record the database error
        app.logger.exception("Could not delete chart %s", figure_id)

        # Notify the frontend that deletion failed
        return jsonify(
            success=False,
            message="Unable to delete chart."
        ), 500

@app.route("/auth-logs", methods=["GET"])
@api_login_required("can_view_logs")
def view_auth_logs(user):
    """Admin only: return the most recent login/logout log entries (newest first)."""
    level = (request.args.get("level") or "").upper()
    search = (request.args.get("search") or "").strip().lower()
    try:
        limit = min(max(int(request.args.get("limit", 200)), 1), 1000)
    except ValueError:
        limit = 200

    entries = []
    # auth.log is the newest file; auth.log.1, .2, ... are older rotated files.
    files = [AUTH_LOG_FILE] + [AUTH_LOG_FILE.with_name(f"auth.log.{n}") for n in range(1, 6)]
    try:
        for log_file in files:
            if not log_file.exists():
                continue
            with open(log_file, encoding="utf-8", errors="replace") as handle:
                lines = deque(handle, maxlen=5000)  # only keep the end of big files

            file_entries = []
            for line in lines:
                line = line.rstrip("\n")
                match = _LOG_LINE.match(line)
                if match:
                    file_entries.append(
                        {"time": match.group(1), "level": match.group(2), "message": match.group(3)}
                    )
                elif file_entries:
                    # A line that doesn't start a new entry continues the previous one
                    file_entries[-1]["message"] += " " + line

            for entry in reversed(file_entries):
                if level and entry["level"] != level:
                    continue
                if search and search not in entry["message"].lower():
                    continue
                entries.append(entry)
                if len(entries) >= limit:
                    break
            if len(entries) >= limit:
                break
    except OSError:
        app.logger.exception("Could not read the auth log")
        return jsonify(success=False, message="Could not read the log file."), 500

    return jsonify(success=True, entries=entries)


@app.route("/datasets", methods=["GET"])
@api_login_required()
def list_datasets(user):
    try:
        datasets = database.get_all_csv_datasets()
    except Error:
        app.logger.exception("Could not load dataset names")
        return jsonify(success=False, message="Could not load datasets."), 500

    return jsonify(success=True, datasets=datasets)

@app.route("/fetchAccounts", methods=["GET"])
@api_login_required("can_manage_accounts")
def fetchAvailableAccounts(user):
    try:
        accounts = database.get_all_users()
    except Error:
        app.logger.exception("Could not load accounts")
        return jsonify(success=False, message="Could not load accounts."), 500

    return jsonify(success=True, accounts=accounts)


@app.route("/modifyAccount", methods=["POST"])
@api_login_required("can_manage_accounts")
def modifyAccount(user):
    data = request.get_json(silent=True) or {}
    account_id = data.get("user_id")
    is_active = data.get("is_active")

    if not isinstance(account_id, int) or isinstance(account_id, bool):
        return jsonify(success=False, message="Choose a valid account."), 400
    if not isinstance(is_active, bool):
        return jsonify(success=False, message="Specify whether the account should be active."), 400
    if account_id == user.user_id and not is_active:
        return jsonify(success=False, message="You cannot deactivate your own account."), 400

    protected_username = (os.getenv("ADMIN_USERNAME") or "admin").strip() or "admin"

    try:
        target_account = database.get_user_by_id(account_id)
        if not target_account:
            return jsonify(success=False, message="Account not found."), 404

        if (
            not is_active
            and target_account["username"].casefold() == protected_username.casefold()
        ):
            return jsonify(
                success=False,
                message="The configured administrator account cannot be deactivated.",
            ), 403

        updated = database.set_user_active(account_id, is_active)
    except Error:
        app.logger.exception("Could not update account status")
        return jsonify(success=False, message="Could not update account status."), 500

    if not updated:
        return jsonify(success=False, message="Account not found."), 404

    status = "activated" if is_active else "deactivated"
    return jsonify(success=True, message=f"Account {status}.")

@app.route("/modifyAccountRole", methods=["POST"])
@api_login_required("can_manage_accounts")
def modifyAccountRole(user):
    data = request.get_json(silent=True) or {}
    account_id = data.get("user_id")
    new_role = data.get("role")

    if not isinstance(account_id, int) or isinstance(account_id, bool):
        return jsonify(success=False, message="Choose a valid account."), 400
    if not isinstance(new_role, str):
        return jsonify(success=False, message="Choose a valid role."), 400

    new_role = new_role.strip().lower()
    if new_role not in User.VALID_ROLES:
        return jsonify(success=False, message="Choose a valid role."), 400

    if account_id == user.user_id and new_role != "admin":
        return jsonify(
            success=False,
            message="You cannot demote your own account.",
        ), 403

    protected_username = (os.getenv("ADMIN_USERNAME") or "admin").strip() or "admin"

    try:
        target_account = database.get_user_by_id(account_id)
        if not target_account:
            return jsonify(success=False, message="Account not found."), 404

        if (
            target_account["username"].casefold() == protected_username.casefold()
            and new_role != "admin"
        ):
            return jsonify(
                success=False,
                message="The configured administrator account cannot be demoted.",
            ), 403

        if target_account["role"] == new_role:
            return jsonify(
                success=True,
                message="The account already has that role.",
                role=new_role,
            )

        updated = database.set_user_role(account_id, new_role)
    except Error:
        app.logger.exception("Could not update account role")
        return jsonify(success=False, message="Could not update account role."), 500

    if not updated:
        return jsonify(success=False, message="Account not found."), 404

    return jsonify(
        success=True,
        message=f"Account role changed to {new_role}.",
        role=new_role,
    )

if __name__ == "__main__":
    app.run(
        host=os.getenv("FLASK_HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )