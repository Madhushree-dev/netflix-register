from flask import Flask, render_template, request, redirect, url_for, flash
import psycopg2
import os
import bcrypt
from dotenv import load_dotenv


# -----------------------------------------------------------------------------
# Environment and Flask application setup
# -----------------------------------------------------------------------------

# Load variables from a local .env file if present. This is safe in development
# and on Railway (where real env vars will override .env if both exist).
load_dotenv(dotenv_path=".env")


# Debug print to verify environment variables are loaded
print("Loaded DB_HOST:", os.getenv("DB_HOST"))

app = Flask(__name__)

# Secret key is used for securely signing the session and flash messages.
# In production, override this with a strong random value via environment.
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-me")


# -----------------------------------------------------------------------------
# Database configuration (Aiven PostgreSQL via environment variables)
# -----------------------------------------------------------------------------
DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT")) if os.getenv("DB_PORT") else None,
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
 
}


def get_db_connection():
    """
    Create and return a new PostgreSQL database connection using environment
    variables. This uses the Aiven / Railway‑friendly settings:
      - DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

    If any of these variables are missing, a clear message is printed and
    None is returned so the Flask app can continue running.
    """
    host = DB_CONFIG["host"]
    port = DB_CONFIG["port"]
    name = DB_CONFIG["dbname"]
    user = DB_CONFIG["user"]
    password = DB_CONFIG["password"]

    missing = [
        var_name
        for var_name, value in [
            ("DB_HOST", host),
            ("DB_PORT", port),
            ("DB_NAME", name),
            ("DB_USER", user),
            ("DB_PASSWORD", password),
        ]
        if not value
    ]

    if missing:
        print(
            "Database configuration error: missing environment variables: "
            + ", ".join(missing)
        )
        # Do not attempt to connect; return None so callers can handle it.
        return None

    try:
        return psycopg2.connect(
            host=host,
            port=port,
            database=name,
            user=user,
            password=password,
            sslmode="require",
        )
    except psycopg2.OperationalError as exc:
        # Avoid crashing the app if the DB is unreachable; log the error
        # and return None so route handlers can show a friendly message.
        print(f"Database connection failed: {exc}")
        return None


def init_db():
    """
    Initialize the database by creating the 'users' table if it does not exist.
    The table stores user_id, user_name, hashed password, email, and phone.
    """
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS users (
        user_id   VARCHAR(255) PRIMARY KEY,
        user_name VARCHAR(255) UNIQUE NOT NULL,
        password  VARCHAR(255) NOT NULL,
        email     VARCHAR(255),
        phone     VARCHAR(50)
    );
    """
    conn = get_db_connection()
    if conn is None:
        # Configuration or connectivity problem; skip table creation but allow
        # the Flask app to keep running.
        print("init_db skipped: database connection not available.")
        return

    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(create_table_sql)
    finally:
        conn.close()


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------


def create_tables():
    """
    Helper function to ensure required database tables exist.
    This wraps init_db() so it can be safely called at import time without
    using Flask decorators that were removed in Flask 3.x.
    """
    try:
        init_db()
    except Exception as exc:
        # Avoid crashing the app on startup if the database is temporarily
        # unavailable. Instead, log the error so it can be investigated.
        print(f"Warning: could not initialize database tables: {exc}")


# Run database table creation once at import time so it also executes when
# the app is started by a WSGI server (e.g., gunicorn) and not via __main__.
create_tables()


@app.route("/")
def index():
    """
    Default route: redirect users to the login page.
    """
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """
    Registration route.
    - GET: render the registration form.
    - POST: validate input, hash password with bcrypt, and store user in DB.
    """
    if request.method == "POST":
        # Collect form data
        user_id = request.form.get("user_id", "").strip()
        user_name = request.form.get("user_name", "").strip()
        password = request.form.get("password", "")
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()

        # Basic required field validation
        if not user_id or not user_name or not password:
            flash("user_id, user_name and password are required.", "error")
            return render_template("register.html")

        # Hash the password using bcrypt before storing it
        hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode(
            "utf-8"
        )

        insert_sql = """
        INSERT INTO users (user_id, user_name, password, email, phone)
        VALUES (%s, %s, %s, %s, %s)
        """

        conn = get_db_connection()
        if conn is None:
            flash(
                "Registration temporarily unavailable: database connection error.",
                "error",
            )
            return render_template("register.html")

        try:
            # Insert the new user into the database
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        insert_sql,
                        (user_id, user_name, hashed_pw, email, phone),
                    )
            flash("Registration successful. Please log in.", "success")
            # After successful registration, redirect to the login page
            return redirect(url_for("login"))
        except psycopg2.Error as e:
            # For example, duplicate user_name / primary key violations
            flash(f"Registration failed: {e.pgerror or str(e)}", "error")
            return render_template("register.html")
        finally:
            conn.close()

    # For GET requests, render the registration form
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """
    Login route.
    - GET: render the login form.
    - POST: validate credentials against stored bcrypt-hashed password.
    """
    if request.method == "POST":
        # Collect form data
        user_name = request.form.get("user_name", "").strip()
        password = request.form.get("password", "")

        # Basic required field validation
        if not user_name or not password:
            flash("user_name and password are required.", "error")
            return render_template("login.html")

        # Look up the user by user_name and retrieve the stored hash
        select_sql = "SELECT password FROM users WHERE user_name = %s"

        conn = get_db_connection()
        if conn is None:
            flash(
                "Login temporarily unavailable: database connection error.",
                "error",
            )
            return render_template("login.html")

        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(select_sql, (user_name,))
                    row = cur.fetchone()

            # If no user was found, or the password does not match, show error
            if not row:
                flash("Invalid username or password.", "error")
                return render_template("login.html")

            stored_hash = row[0]
            if bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8")):
                # On successful login, redirect to the Netflix landing page
                return redirect("https://netflix-clone-lac-iota-44.vercel.app/")
            else:
                flash("Invalid username or password.", "error")
                return render_template("login.html")
        finally:
            conn.close()

    # For GET requests, render the login form
    return render_template("login.html")


# -----------------------------------------------------------------------------
# Application entry point for local development and some platforms
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    # Ensure the users table exists before serving requests
    init_db()

    # Run the Flask development server.
    # Host is 0.0.0.0 so it is accessible externally if needed.
    # Port is taken from the PORT environment variable (used by many PaaS
    # providers) and falls back to 5000 for local development.
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
