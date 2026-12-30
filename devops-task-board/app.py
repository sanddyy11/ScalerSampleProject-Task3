
import json
import logging
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row


# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout
)

logger = logging.getLogger("devops-task-board")
logger.setLevel(logging.INFO)

ROOT = Path(__file__).resolve().parent


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_connection():
    """Create a new PostgreSQL database connection."""

    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode=os.environ.get("DB_SSLMODE", "require"),
        row_factory=dict_row,
        connect_timeout=5
    )


# ==================================================
# DATABASE INITIALIZATION
# ==================================================

def initialize_database():
    """Create the tasks table and insert initial tasks."""

    initial_tasks = [
        ("Build Docker image", True),
        ("Deploy application to Kubernetes", False),
        ("Configure Prometheus monitoring", False)
    ]

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id BIGSERIAL PRIMARY KEY,
                    title VARCHAR(120) NOT NULL,
                    done BOOLEAN NOT NULL DEFAULT FALSE
                )
            """)

            cur.execute("SELECT COUNT(*) AS total FROM tasks")

            if cur.fetchone()["total"] == 0:
                cur.executemany(
                    """
                    INSERT INTO tasks (title, done)
                    VALUES (%s, %s)
                    """,
                    initial_tasks
                )

    logger.info("Database initialized successfully")


# ==================================================
# DATABASE OPERATIONS
# ==================================================

def check_database():
    """Check database connectivity."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")

    return True


def get_tasks():
    """Retrieve all tasks."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, title, done
                FROM tasks
                ORDER BY id
            """)

            return cur.fetchall()


def create_task(title):
    """Insert a new task."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tasks (title, done)
                VALUES (%s, FALSE)
                RETURNING id, title, done
                """,
                (title,)
            )

            return cur.fetchone()


def update_task(task_id, done):
    """Update task completion status."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE tasks
                SET done = %s
                WHERE id = %s
                RETURNING id, title, done
                """,
                (done, task_id)
            )

            return cur.fetchone()


def delete_task(task_id):
    """Delete a task."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM tasks
                WHERE id = %s
                RETURNING id
                """,
                (task_id,)
            )

            return cur.fetchone() is not None


# ==================================================
# HTTP HANDLER
# ==================================================

class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        logger.info(
            "%s %s",
            self.address_string(),
            fmt % args
        )

    def send_bytes(
        self,
        code,
        body,
        content_type="application/json; charset=utf-8"
    ):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def respond(self, code, obj):
        self.send_bytes(
            code,
            json.dumps(obj).encode("utf-8")
        )

    def read_json(self):
        try:
            size = int(
                self.headers.get("Content-Length", "0")
            )

            if not 0 < size <= 4096:
                return None

            obj = json.loads(self.rfile.read(size))

            return obj if isinstance(obj, dict) else None

        except (ValueError, json.JSONDecodeError):
            return None

    def database_error(self):
        logger.exception("Database operation failed")

        return self.respond(
            503,
            {"error": "Database temporarily unavailable"}
        )

    # ==================================================
    # GET
    # ==================================================

    def do_GET(self):

        path = urlparse(self.path).path

        # Liveness check: application process is alive
        if path == "/healthcheck":

            return self.respond(
                200,
                {
                    "status": "healthy",
                    "timestamp": datetime.now(
                        timezone.utc
                    ).isoformat()
                }
            )

        # Readiness check: database must be reachable
        if path == "/readyz":

            try:
                check_database()

                return self.respond(
                    200,
                    {
                        "status": "ready",
                        "timestamp": datetime.now(
                            timezone.utc
                        ).isoformat()
                    }
                )

            except psycopg.Error:
                return self.database_error()

        # Retrieve tasks
        if path == "/api/tasks":

            try:
                tasks = get_tasks()

                return self.respond(
                    200,
                    {"tasks": tasks}
                )

            except psycopg.Error:
                return self.database_error()

        # Frontend and static files
        files = {
            "/": (
                "index.html",
                "text/html; charset=utf-8"
            ),
            "/static/styles.css": (
                "static/styles.css",
                "text/css; charset=utf-8"
            ),
            "/static/app.js": (
                "static/app.js",
                "application/javascript; charset=utf-8"
            ),
            "/static/images/logo.svg": (
                "static/images/logo.svg",
                "image/svg+xml"
            ),
            "/static/images/empty-state.svg": (
                "static/images/empty-state.svg",
                "image/svg+xml"
            )
        }

        if path not in files:
            return self.respond(
                404,
                {"error": "Not found"}
            )

        filename, content_type = files[path]

        try:
            return self.send_bytes(
                200,
                (ROOT / filename).read_bytes(),
                content_type
            )

        except OSError:
            return self.respond(
                404,
                {"error": "Not found"}
            )

    # ==================================================
    # POST
    # ==================================================

    def do_POST(self):

        if urlparse(self.path).path != "/api/tasks":
            return self.respond(
                404,
                {"error": "Not found"}
            )

        obj = self.read_json()
        title = obj.get("title") if obj else None

        if (
            not isinstance(title, str)
            or not title.strip()
            or len(title.strip()) > 120
        ):
            return self.respond(
                400,
                {
                    "error":
                    "Title must contain 1–120 characters"
                }
            )

        try:
            task = create_task(title.strip())

            logger.info(
                "Created task id=%s",
                task["id"]
            )

            return self.respond(201, task)

        except psycopg.Error:
            return self.database_error()

    # ==================================================
    # PATCH
    # ==================================================

    def do_PATCH(self):

        path = urlparse(self.path).path

        if not path.startswith("/api/tasks/"):
            return self.respond(
                404,
                {"error": "Not found"}
            )

        try:
            task_id = int(path.rsplit("/", 1)[-1])

        except ValueError:
            return self.respond(
                404,
                {"error": "Not found"}
            )

        obj = self.read_json()

        if (
            not obj
            or not isinstance(obj.get("done"), bool)
        ):
            return self.respond(
                400,
                {"error": "done must be boolean"}
            )

        try:
            task = update_task(
                task_id,
                obj["done"]
            )

            if task is None:
                return self.respond(
                    404,
                    {"error": "Task not found"}
                )

            return self.respond(200, task)

        except psycopg.Error:
            return self.database_error()

    # ==================================================
    # DELETE
    # ==================================================

    def do_DELETE(self):

        path = urlparse(self.path).path

        if not path.startswith("/api/tasks/"):
            return self.respond(
                404,
                {"error": "Not found"}
            )

        try:
            task_id = int(path.rsplit("/", 1)[-1])

        except ValueError:
            return self.respond(
                404,
                {"error": "Not found"}
            )

        try:
            deleted = delete_task(task_id)

            if not deleted:
                return self.respond(
                    404,
                    {"error": "Task not found"}
                )

            return self.respond(
                200,
                {"deleted": task_id}
            )

        except psycopg.Error:
            return self.database_error()


# ==================================================
# APPLICATION ENTRY POINT
# ==================================================

if __name__ == "__main__":

    port = int(os.environ.get("PORT", "8080"))

    initialize_database()

    server = ThreadingHTTPServer(
        ("0.0.0.0", port),
        Handler
    )

    logger.info(
        "DevOps Task Board listening on port %s",
        port
    )

    try:
        server.serve_forever()

    except KeyboardInterrupt:
        pass

    finally:
        server.server_close()
