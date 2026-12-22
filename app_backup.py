
from flask import (
    Flask, render_template, jsonify, request,
    redirect, url_for, session
)
import sqlite3
import os
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "smartbus-development-secret-change-this"
)

DATABASE = os.path.join(app.root_path, "smartbus.db")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()

    # Users table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    # Buses table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS buses (
            id INTEGER PRIMARY KEY,
            number TEXT NOT NULL,
            route TEXT NOT NULL,
            status TEXT NOT NULL,
            crowd TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            speed REAL DEFAULT 30
        )
    """)

    # Default admin account
    admin = conn.execute(
        "SELECT id FROM users WHERE username = ?",
        ("admin",)
    ).fetchone()

    if admin is None:
        conn.execute("""
            INSERT INTO users (username, password, role)
            VALUES (?, ?, ?)
        """, (
            "admin",
            generate_password_hash("Admin@12345"),
            "admin"
        ))

    # Initial bus records
    initial_buses = [
        (1, "KA09-1001", "Mysuru - Bengaluru",
         "On Time", "Low", 12.2958, 76.6394, 30),

        (2, "KA09-1002", "Mysuru - Mandya",
         "Delayed", "High", 12.5218, 76.8951, 25),

        (3, "KA09-1003", "Mysuru - Nanjangud",
         "On Time", "Medium", 12.1199, 76.6838, 30)
    ]

    for bus in initial_buses:
        conn.execute("""
            INSERT OR IGNORE INTO buses
            (id, number, route, status, crowd,
             latitude, longitude, speed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, bus)

    conn.commit()
    conn.close()


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Login required"}), 401

        if session.get("role") != "admin":
            return jsonify({"error": "Admin access required"}), 403

        return function(*args, **kwargs)
    return wrapper


def get_all_buses():
    conn = get_db_connection()

    rows = conn.execute(
        "SELECT * FROM buses ORDER BY id"
    ).fetchall()

    conn.close()

    return [dict(row) for row in rows]


# ==========================================
# HOME / PASSENGER DASHBOARD
# ==========================================

@app.route("/")
@login_required
def home():

    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    return render_template(
        "index.html",
        buses=get_all_buses()
    )


# ==========================================
# REGISTER
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get("password", "")

        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if not username or not password:
            return "Username and password are required.", 400

        if password != confirm_password:
            return "Passwords do not match.", 400

        if len(password) < 6:
            return "Password must contain at least 6 characters.", 400

        conn = get_db_connection()

        existing_user = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        if existing_user:
            conn.close()
            return "Username already exists.", 409

        hashed_password = generate_password_hash(password)

        try:
            conn.execute("""
                INSERT INTO users (username, password, role)
                VALUES (?, ?, 'passenger')
            """, (username, hashed_password))

            conn.commit()

        except sqlite3.IntegrityError:
            conn.close()
            return "Username already exists.", 409

        conn.close()

        return redirect(url_for("login"))

    return render_template("register.html")


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get("password", "")

        selected_role = request.form.get("role", "")

        conn = get_db_connection()

        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(
            user["password"], password
        ):

            if user["role"] != selected_role:
                return "Incorrect role selected.", 403

            session.clear()

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("home"))

        return "Invalid username or password.", 401

    return render_template("login.html")


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
@login_required
def admin_dashboard():

    if session.get("role") != "admin":
        return "Access denied", 403

    return render_template(
        "admin.html",
        buses=get_all_buses()
    )


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# GET ALL BUSES
# ==========================================

@app.route("/api/buses", methods=["GET"])
@login_required
def get_buses():

    return jsonify(get_all_buses())


# ==========================================
# UPDATE BUS STATUS AND CROWD
# ==========================================

@app.route("/api/buses/<int:bus_id>", methods=["PUT"])
@admin_required
def update_bus(bus_id):

    data = request.get_json(silent=True) or {}

    allowed_status = [
        "On Time", "Delayed", "Stopped"
    ]

    allowed_crowd = [
        "Low", "Medium", "High"
    ]

    if "status" in data:
        if data["status"] not in allowed_status:
            return jsonify({
                "error": "Invalid bus status"
            }), 400

    if "crowd" in data:
        if data["crowd"] not in allowed_crowd:
            return jsonify({
                "error": "Invalid crowd level"
            }), 400

    if not any(
        key in data for key in ["status", "crowd"]
    ):
        return jsonify({
            "error": "No update information provided"
        }), 400

    conn = get_db_connection()

    bus = conn.execute(
        "SELECT * FROM buses WHERE id = ?",
        (bus_id,)
    ).fetchone()

    if bus is None:
        conn.close()
        return jsonify({
            "error": "Bus not found"
        }), 404

    if "status" in data:
        conn.execute(
            "UPDATE buses SET status = ? WHERE id = ?",
            (data["status"], bus_id)
        )

    if "crowd" in data:
        conn.execute(
            "UPDATE buses SET crowd = ? WHERE id = ?",
            (data["crowd"], bus_id)
        )

    conn.commit()

    updated_bus = conn.execute(
        "SELECT * FROM buses WHERE id = ?",
        (bus_id,)
    ).fetchone()

    conn.close()

    return jsonify({
        **dict(updated_bus),
        "message": "Bus updated successfully"
    }), 200


# ==========================================
# UPDATE BUS LOCATION
# ==========================================

@app.route(
    "/api/buses/<int:bus_id>/location",
    methods=["PUT"]
)
@admin_required
def update_bus_location(bus_id):

    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
    except (KeyError, TypeError, ValueError):
        return jsonify({
            "error": "Valid latitude and longitude are required"
        }), 400

    if not (-90 <= latitude <= 90):
        return jsonify({"error": "Invalid latitude"}), 400

    if not (-180 <= longitude <= 180):
        return jsonify({"error": "Invalid longitude"}), 400

    conn = get_db_connection()

    result = conn.execute("""
        UPDATE buses
        SET latitude = ?, longitude = ?
        WHERE id = ?
    """, (latitude, longitude, bus_id))

    conn.commit()

    if result.rowcount == 0:
        conn.close()
        return jsonify({"error": "Bus not found"}), 404

    updated_bus = conn.execute(
        "SELECT * FROM buses WHERE id = ?",
        (bus_id,)
    ).fetchone()

    conn.close()

    return jsonify({
        **dict(updated_bus),
        "message": "Bus location updated successfully"
    }), 200


# ==========================================
# VERIFY BUS ROUTE
# ==========================================

@app.route("/api/verify-route", methods=["GET"])
@login_required
def verify_route():

    route = request.args.get("route", "").strip()

    if not route:
        return jsonify({
            "verified": False,
            "message": "Please enter a route."
        }), 400

    conn = get_db_connection()

    bus = conn.execute("""
        SELECT * FROM buses
        WHERE LOWER(route) = LOWER(?)
    """, (route,)).fetchone()

    conn.close()

    if bus:
        return jsonify({
            "verified": True,
            "message": "Route found.",
            "bus": dict(bus)
        })

    return jsonify({
        "verified": False,
        "message": "No bus found for this route."
    })


# ==========================================
# DEVOPS DASHBOARD
# ==========================================

@app.route("/devops")
def devops_dashboard():

    return render_template("devops.html")


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/health")
def health():

    return jsonify({
        "status": "online",
        "application": "SmartBus"
    })


# ==========================================
# INITIALIZE AND RUN
# ==========================================

init_db()

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
