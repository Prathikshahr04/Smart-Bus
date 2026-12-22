
from flask import (
    Flask, render_template, jsonify, request,
    redirect, url_for, session
)
import sqlite3
import os
import time
import math
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "smartbus-development-secret-change-this"
)

DATABASE = os.path.join(app.root_path, "smartbus.db")

# Each one-way journey takes 30 minutes.
JOURNEY_DURATION = 30 * 60


# =====================================================
# 1. SMART CITY BUS ROUTES
# =====================================================

BUS_ROUTES = {
    "R1": {
        "name": "Mysuru Bus Stand - Vijayanagar",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Railway Station", 12.3075, 76.6450),
            ("Kuvempunagar", 12.2780, 76.6300),
            ("Vijayanagar", 12.3370, 76.6190)
        ]
    },

    "R2": {
        "name": "Mysuru Bus Stand - Hebbal",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Nazarbad", 12.3150, 76.6650),
            ("Metagalli", 12.3400, 76.6500),
            ("Hebbal", 12.3610, 76.6300)
        ]
    },

    "R3": {
        "name": "Mysuru Bus Stand - Kuvempunagar",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("JSS Hospital", 12.2950, 76.6500),
            ("Ramakrishna Nagar", 12.2800, 76.6450),
            ("Kuvempunagar", 12.2780, 76.6300)
        ]
    },

    "R4": {
        "name": "Mysuru Bus Stand - Nanjangud",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Siddhartha Layout", 12.2700, 76.6600),
            ("Kadakola", 12.1850, 76.6500),
            ("Nanjangud", 12.1199, 76.6838)
        ]
    },

    "R5": {
        "name": "Mysuru Bus Stand - Hootagalli",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Hinkal", 12.3250, 76.6100),
            ("Belavadi", 12.3400, 76.6000),
            ("Hootagalli", 12.3500, 76.5900)
        ]
    },

    "R6": {
        "name": "Mysuru Bus Stand - Bannur",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Lalitha Mahal", 12.2850, 76.6850),
            ("Srirampura", 12.2500, 76.7000),
            ("Bannur", 12.2350, 76.8600)
        ]
    },

    "R7": {
        "name": "Mysuru Bus Stand - Chamundi Hill",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Nazarbad", 12.3150, 76.6650),
            ("Lalitha Mahal", 12.2850, 76.6850),
            ("Chamundi Hill", 12.2720, 76.6730)
        ]
    },

    "R8": {
        "name": "Mysuru Bus Stand - Mandya",
        "stops": [
            ("Mysuru Bus Stand", 12.3051, 76.6551),
            ("Srirangapatna", 12.4220, 76.6840),
            ("Pandavapura", 12.4930, 76.6730),
            ("Mandya", 12.5218, 76.8951)
        ]
    }
}


# =====================================================
# 2. DATABASE CONNECTION
# =====================================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def add_column_if_missing(conn, table, column, definition):
    columns = [
        row["name"]
        for row in conn.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    ]

    if column not in columns:
        conn.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


# =====================================================
# 3. INITIALIZE DATABASE AND CREATE 25 BUSES
# =====================================================

def init_db():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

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

    # Add simulation columns to existing databases.
    add_column_if_missing(
        conn, "buses", "route_id", "TEXT"
    )

    add_column_if_missing(
        conn, "buses", "progress", "REAL NOT NULL DEFAULT 0"
    )

    add_column_if_missing(
        conn, "buses", "direction", "INTEGER NOT NULL DEFAULT 1"
    )

    add_column_if_missing(
        conn, "buses", "paused", "INTEGER NOT NULL DEFAULT 0"
    )

    add_column_if_missing(
        conn, "buses", "last_updated", "REAL"
    )

    # Create default administrator.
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

    # Create 25 buses without duplicates.
    for bus_id in range(1, 26):

        route_id = "R" + str(((bus_id - 1) % 8) + 1)

        route_name = BUS_ROUTES[route_id]["name"]

        number = f"KA09-{1000 + bus_id}"

        crowds = ["Low", "Medium", "High"]

        statuses = ["On Time", "On Time", "Delayed"]

        crowd = crowds[(bus_id - 1) % len(crowds)]

        status = statuses[(bus_id - 1) % len(statuses)]

        # Different starting positions.
        initial_progress = ((bus_id - 1) * 0.137) % 1.0

        first_stop = BUS_ROUTES[route_id]["stops"][0]

        latitude = first_stop[1]
        longitude = first_stop[2]

        conn.execute("""
            INSERT OR IGNORE INTO buses
            (id, number, route, status, crowd,
             latitude, longitude, speed,
             route_id, progress, direction, paused, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            bus_id,
            number,
            route_name,
            status,
            crowd,
            latitude,
            longitude,
            30,
            route_id,
            initial_progress,
            1,
            0,
            time.time()
        ))

        # Assign routes to existing buses if not already assigned.
        conn.execute("""
            UPDATE buses
            SET route_id = ?,
                route = ?,
                progress = CASE
                    WHEN last_updated IS NULL THEN ?
                    ELSE progress
                END,
                last_updated = COALESCE(last_updated, ?)
            WHERE id = ?
              AND route_id IS NULL
        """, (
            route_id,
            route_name,
            initial_progress,
            time.time(),
            bus_id
        ))

    conn.commit()
    conn.close()


# =====================================================
# 4. DISTANCE AND GPS CALCULATIONS
# =====================================================

def calculate_distance(lat1, lon1, lat2, lon2):

    earth_radius = 6371

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    difference_lat = math.radians(lat2 - lat1)
    difference_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(difference_lat / 2) ** 2
        +
        math.cos(lat1)
        * math.cos(lat2)
        * math.sin(difference_lon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius * c


def get_route_details(route_id):

    route = BUS_ROUTES.get(route_id)

    if not route:
        return None

    stops = route["stops"]

    distances = [0.0]

    for i in range(1, len(stops)):

        previous = stops[i - 1]
        current = stops[i]

        distance = calculate_distance(
            previous[1],
            previous[2],
            current[1],
            current[2]
        )

        distances.append(distances[-1] + distance)

    return {
        "name": route["name"],
        "stops": stops,
        "distances": distances,
        "total_distance": distances[-1]
    }


def get_position(route_id, progress):

    details = get_route_details(route_id)

    if not details:
        return 12.2958, 76.6394

    stops = details["stops"]
    distances = details["distances"]
    total_distance = details["total_distance"]

    target_distance = max(
        0,
        min(1, progress)
    ) * total_distance

    for i in range(1, len(stops)):

        if target_distance <= distances[i]:

            segment_start = distances[i - 1]
            segment_end = distances[i]

            segment_length = segment_end - segment_start

            if segment_length == 0:
                fraction = 0
            else:
                fraction = (
                    (target_distance - segment_start)
                    / segment_length
                )

            lat = (
                stops[i - 1][1]
                + fraction * (stops[i][1] - stops[i - 1][1])
            )

            lon = (
                stops[i - 1][2]
                + fraction * (stops[i][2] - stops[i - 1][2])
            )

            return lat, lon

    return stops[-1][1], stops[-1][2]


def get_next_stop(route_id, progress, direction):

    details = get_route_details(route_id)

    if not details:
        return "Unknown", 0

    stops = details["stops"]
    distances = details["distances"]
    total = details["total_distance"]

    current_distance = progress * total

    if direction == 1:

        for i in range(1, len(stops)):
            if distances[i] > current_distance + 0.001:

                eta = (
                    (distances[i] - current_distance)
                    / total
                ) * 30

                return stops[i][0], round(eta, 1)

        return stops[-1][0], 0

    else:

        for i in range(len(stops) - 2, -1, -1):
            if distances[i] < current_distance - 0.001:

                eta = (
                    (current_distance - distances[i])
                    / total
                ) * 30

                return stops[i][0], round(eta, 1)

        return stops[0][0], 0


# =====================================================
# 5. AUTOMATIC BUS MOVEMENT ENGINE
# =====================================================

def advance_bus_simulation(conn):

    now = time.time()

    buses = conn.execute(
        "SELECT * FROM buses"
    ).fetchall()

    for bus in buses:

        route_id = bus["route_id"]

        if route_id not in BUS_ROUTES:
            continue

        if bus["paused"]:
            continue

        last_updated = bus["last_updated"] or now

        elapsed = max(0, now - last_updated)

        if elapsed == 0:
            continue

        # Convert journey progress into a continuous round-trip phase.
        progress = max(0, min(1, bus["progress"]))

        direction = 1 if bus["direction"] >= 0 else -1

        if direction == 1:
            phase = progress
        else:
            phase = 2 - progress

        # A complete cycle is 60 minutes:
        # 30 minutes outward + 30 minutes return.
        phase = (phase + elapsed / JOURNEY_DURATION) % 2

        if phase <= 1:
            new_progress = phase
            new_direction = 1
        else:
            new_progress = 2 - phase
            new_direction = -1

        latitude, longitude = get_position(
            route_id,
            new_progress
        )

        next_stop, eta = get_next_stop(
            route_id,
            new_progress,
            new_direction
        )

        details = get_route_details(route_id)

        # Approximate speed for the simulation.
        speed = (
            details["total_distance"] * 2
        )

        conn.execute("""
            UPDATE buses
            SET progress = ?,
                direction = ?,
                latitude = ?,
                longitude = ?,
                speed = ?,
                last_updated = ?
            WHERE id = ?
        """, (
            new_progress,
            new_direction,
            latitude,
            longitude,
            speed,
            now,
            bus["id"]
        ))

    conn.commit()


# =====================================================
# 6. GET ALL BUSES
# =====================================================

def get_all_buses():

    conn = get_db_connection()

    advance_bus_simulation(conn)

    rows = conn.execute(
        "SELECT * FROM buses ORDER BY id"
    ).fetchall()

    result = []

    for row in rows:

        bus = dict(row)

        next_stop, eta = get_next_stop(
            bus["route_id"],
            bus["progress"],
            bus["direction"]
        )

        bus["next_stop"] = next_stop

        bus["eta_minutes"] = eta

        bus["progress_percent"] = round(
            bus["progress"] * 100, 1
        )

        bus["direction_text"] = (
            "Outbound"
            if bus["direction"] == 1
            else "Returning"
        )

        bus["paused"] = bool(bus["paused"])

        result.append(bus)

    conn.close()

    return result


# =====================================================
# 7. LOGIN AND ADMIN AUTHENTICATION
# =====================================================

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
            return jsonify({
                "error": "Login required"
            }), 401

        if session.get("role") != "admin":
            return jsonify({
                "error": "Admin access required"
            }), 403

        return function(*args, **kwargs)

    return wrapper


# =====================================================
# 8. PASSENGER HOME
# =====================================================

@app.route("/")
@login_required
def home():

    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    return render_template(
        "index.html",
        buses=get_all_buses()
    )


# =====================================================
# 9. REGISTER
# =====================================================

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


# =====================================================
# 10. LOGIN
# =====================================================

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


# =====================================================
# 11. ADMIN DASHBOARD
# =====================================================

@app.route("/admin")
@login_required
def admin_dashboard():

    if session.get("role") != "admin":
        return "Access denied", 403

    return render_template(
        "admin.html",
        buses=get_all_buses()
    )


# =====================================================
# 12. LOGOUT
# =====================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# =====================================================
# 13. LIVE BUS API
# =====================================================

@app.route("/api/buses", methods=["GET"])
@login_required
def get_buses():

    return jsonify(get_all_buses())


# =====================================================
# 14. UPDATE BUS STATUS AND CROWD
# =====================================================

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


# =====================================================
# 15. UPDATE BUS LOCATION MANUALLY
# =====================================================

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
        return jsonify({
            "error": "Invalid latitude"
        }), 400

    if not (-180 <= longitude <= 180):
        return jsonify({
            "error": "Invalid longitude"
        }), 400

    conn = get_db_connection()

    result = conn.execute("""
        UPDATE buses
        SET latitude = ?,
            longitude = ?,
            last_updated = ?
        WHERE id = ?
    """, (
        latitude,
        longitude,
        time.time(),
        bus_id
    ))

    conn.commit()

    if result.rowcount == 0:

        conn.close()

        return jsonify({
            "error": "Bus not found"
        }), 404

    updated_bus = conn.execute(
        "SELECT * FROM buses WHERE id = ?",
        (bus_id,)
    ).fetchone()

    conn.close()

    return jsonify({
        **dict(updated_bus),
        "message": "Bus location updated successfully"
    }), 200


# =====================================================
# 16. PAUSE AND RESUME BUS SIMULATION
# =====================================================

@app.route(
    "/api/buses/<int:bus_id>/simulation",
    methods=["PUT"]
)
@admin_required
def control_bus_simulation(bus_id):

    data = request.get_json(silent=True) or {}

    if "paused" not in data:
        return jsonify({
            "error": "Please provide paused: true or false"
        }), 400

    if not isinstance(data["paused"], bool):
        return jsonify({
            "error": "Paused must be true or false"
        }), 400

    conn = get_db_connection()

    bus = conn.execute(
        "SELECT id FROM buses WHERE id = ?",
        (bus_id,)
    ).fetchone()

    if bus is None:
        conn.close()
        return jsonify({
            "error": "Bus not found"
        }), 404

    conn.execute("""
        UPDATE buses
        SET paused = ?,
            last_updated = ?
        WHERE id = ?
    """, (
        int(data["paused"]),
        time.time(),
        bus_id
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "message": (
            "Bus simulation paused"
            if data["paused"]
            else "Bus simulation resumed"
        ),
        "bus_id": bus_id,
        "paused": data["paused"]
    })


# =====================================================
# 17. GET ALL ROUTES
# =====================================================

@app.route("/api/routes", methods=["GET"])
@login_required
def get_routes():

    routes = []

    for route_id, route in BUS_ROUTES.items():

        routes.append({
            "route_id": route_id,
            "name": route["name"],
            "stops": [
                {
                    "name": stop[0],
                    "latitude": stop[1],
                    "longitude": stop[2]
                }
                for stop in route["stops"]
            ]
        })

    return jsonify(routes)


# =====================================================
# 18. VERIFY BUS ROUTE
# =====================================================

@app.route("/api/verify-route", methods=["GET"])
@login_required
def verify_route():

    route = request.args.get(
        "route", ""
    ).strip().lower()

    if not route:
        return jsonify({
            "verified": False,
            "message": "Please enter a route."
        }), 400

    conn = get_db_connection()

    bus = conn.execute("""
        SELECT * FROM buses
        WHERE LOWER(route) = ?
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


# =====================================================
# 19. DEVOPS DASHBOARD
# =====================================================

@app.route("/devops")
def devops_dashboard():

    return render_template("devops.html")


# =====================================================
# 20. HEALTH CHECK
# =====================================================

@app.route("/health")
def health():

    return jsonify({
        "status": "online",
        "application": "SmartBus",
        "total_buses": 25,
        "simulation": "active"
    })


# =====================================================
# 21. INITIALIZE AND RUN
# =====================================================

init_db()


if __name__ == "__main__":
    print("\nSmartBus Server Started!")
    print("Open your website: http://127.0.0.1:5000/login")
    app.run(host="127.0.0.1", port=5000, debug=True)
