"""
RouteRush — Premium Bus Ticket Booking Platform
=================================================
Backend Application (Flask)

JUSTIFICATION FOR SERVLETS (Flask Routes):
------------------------------------------
Flask routes serve the same purpose as Java Servlets — they handle HTTP
requests and produce HTTP responses.  Each route below acts as a dedicated
"servlet" responsible for a single concern:

  • LoginServlet   (/login)          – Authenticates users via POST, creates
                                       server-side sessions.
  • RegisterServlet(/register)       – Validates & persists new user accounts.
  • BookingServlet (/booking, /api/search) – Serves the search UI and
                                       returns matching buses via AJAX/JSON.
  • SeatServlet   (/seats, /api/seats)   – Renders the interactive seat map
                                       and reports real-time availability.
  • DetailsServlet(/details)         – Collects passenger information and
                                       writes it to the database.
  • PaymentServlet(/payment, /api/payment) – Simulates secure payment
                                       processing and updates booking status.
  • TicketServlet (/ticket)          – Generates the e-ticket view and
                                       provides a downloadable version.

JUSTIFICATION FOR JSON / AJAX:
-------------------------------
  • JSON is the data-interchange format between the browser and the server.
    Bus search results, seat availability maps, and payment confirmations are
    all transferred as lightweight JSON objects — far more efficient than
    full-page reloads.
  • AJAX (Asynchronous JavaScript and XML — now predominantly JSON) allows
    the seat-selection page to check availability WITHOUT refreshing, the
    search page to display results dynamically, and the payment page to
    process transactions in the background, giving users real-time feedback.
"""

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, jsonify, flash, make_response
)
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import json
import os
import uuid
import random
from datetime import datetime, timedelta
from functools import wraps

# ── App Configuration ────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = "routerush-super-secret-key-2026"
app.config["DATABASE"] = os.path.join(os.path.dirname(__file__), "routerush.db")

# ── Database Helpers ─────────────────────────────────────────────────────────

def get_db():
    """Return a connection with Row factory for dict-like access."""
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def query_db(query, args=(), one=False):
    """Execute a read query and return results."""
    conn = get_db()
    cur = conn.execute(query, args)
    rv = cur.fetchall()
    conn.close()
    return (rv[0] if rv else None) if one else rv


def execute_db(query, args=()):
    """Execute a write query and commit."""
    conn = get_db()
    conn.execute(query, args)
    conn.commit()
    conn.close()


# ── Database Initialisation ─────────────────────────────────────────────────

def init_db():
    """Create tables and seed demo data on first run."""
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT    UNIQUE NOT NULL,
            email         TEXT    UNIQUE NOT NULL,
            password_hash TEXT    NOT NULL,
            full_name     TEXT,
            phone         TEXT,
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS buses (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            bus_name        TEXT    NOT NULL,
            bus_number      TEXT    NOT NULL,
            bus_type        TEXT    NOT NULL,
            operator        TEXT    NOT NULL,
            from_city       TEXT    NOT NULL,
            to_city         TEXT    NOT NULL,
            departure_time  TEXT    NOT NULL,
            arrival_time    TEXT    NOT NULL,
            duration        TEXT    NOT NULL,
            price           REAL   NOT NULL,
            total_seats     INTEGER NOT NULL,
            rating          REAL   DEFAULT 4.0,
            amenities       TEXT,
            bus_image       TEXT
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id       TEXT    UNIQUE NOT NULL,
            user_id          INTEGER NOT NULL,
            bus_id           INTEGER NOT NULL,
            travel_date      TEXT    NOT NULL,
            total_passengers INTEGER NOT NULL,
            total_amount     REAL   NOT NULL,
            status           TEXT   DEFAULT 'confirmed',
            created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (bus_id)  REFERENCES buses(id)
        );

        CREATE TABLE IF NOT EXISTS passengers (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id  TEXT    NOT NULL,
            name        TEXT    NOT NULL,
            age         INTEGER NOT NULL,
            gender      TEXT    NOT NULL,
            seat_number TEXT    NOT NULL,
            FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
        );

        CREATE TABLE IF NOT EXISTS booked_seats (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            bus_id      INTEGER NOT NULL,
            travel_date TEXT    NOT NULL,
            seat_number TEXT    NOT NULL,
            booking_id  TEXT    NOT NULL,
            FOREIGN KEY (bus_id)     REFERENCES buses(id),
            FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
        );

        CREATE TABLE IF NOT EXISTS payments (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id      TEXT    NOT NULL,
            amount          REAL   NOT NULL,
            payment_method  TEXT    NOT NULL,
            transaction_id  TEXT    UNIQUE NOT NULL,
            status          TEXT   DEFAULT 'success',
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
        );
    """)

    # Only seed if the buses table is empty
    if cur.execute("SELECT COUNT(*) FROM buses").fetchone()[0] == 0:
        _seed_buses(cur)

    conn.commit()
    conn.close()


def _seed_buses(cur):
    """Insert comprehensive bus data covering Tamil Nadu and major Indian routes."""
    buses = [
        # ── Tamil Nadu Intra-State Routes ─────────────────────────────────
        # Chennai ↔ Madurai
        ("RouteRush Express",     "RR-1001", "AC Sleeper",       "RouteRush Premium",   "Chennai",       "Madurai",       "21:00", "05:30", "8h 30m",  899, 36, 4.6, "WiFi,Charging,Blanket,Water Bottle"),
        ("RouteRush Economy",     "RE-1002", "Non-AC Seater",    "RouteRush",           "Chennai",       "Madurai",       "14:00", "22:00", "8h 00m",  499, 50, 4.0, "Charging,Water Bottle"),
        ("SRS Travels Deluxe",    "SR-1003", "Volvo Multi-Axle", "SRS Travels",         "Chennai",       "Madurai",       "22:30", "06:30", "8h 00m",  999, 45, 4.5, "WiFi,AC,Blanket,Snacks"),
        ("Parveen Travels",       "PV-1004", "AC Seater",        "Parveen Travels",     "Madurai",       "Chennai",       "20:00", "04:30", "8h 30m",  749, 45, 4.2, "AC,Charging,Water Bottle"),
        ("KPN Travels",           "KP-1005", "AC Sleeper",       "KPN Travels",         "Madurai",       "Chennai",       "21:30", "06:00", "8h 30m",  849, 36, 4.4, "WiFi,Blanket,Charging,Snacks"),
        ("Vel Murugan Travels",   "VM-1006", "Non-AC Seater",    "Vel Murugan",         "Madurai",       "Chennai",       "08:00", "16:30", "8h 30m",  399, 50, 3.9, "Charging,Water Bottle"),

        # Chennai ↔ Coimbatore
        ("Omni Bus Luxury",       "OB-2001", "AC Sleeper",       "Omni Bus",            "Chennai",       "Coimbatore",    "22:00", "05:30", "7h 30m",  849, 36, 4.3, "WiFi,Blanket,Charging,Water Bottle"),
        ("KPN Super Deluxe",      "KP-2002", "Volvo Multi-Axle", "KPN Travels",         "Chennai",       "Coimbatore",    "21:00", "05:00", "8h 00m",  949, 45, 4.5, "WiFi,AC,TV,Blanket,Snacks"),
        ("SRS Night Rider",       "SR-2003", "AC Seater",        "SRS Travels",         "Chennai",       "Coimbatore",    "23:00", "06:30", "7h 30m",  699, 45, 4.1, "AC,Charging,Water Bottle"),
        ("Parveen Express",       "PV-2004", "AC Sleeper",       "Parveen Travels",     "Coimbatore",    "Chennai",       "21:00", "05:00", "8h 00m",  799, 36, 4.3, "WiFi,Blanket,Charging"),
        ("RouteRush CBE",         "RR-2005", "Volvo Multi-Axle", "RouteRush Premium",   "Coimbatore",    "Chennai",       "22:00", "06:00", "8h 00m",  899, 45, 4.6, "WiFi,AC,Blanket,Dinner"),

        # Chennai ↔ Trichy (Tiruchirappalli)
        ("RouteRush Trichy",      "RR-3001", "AC Sleeper",       "RouteRush Premium",   "Chennai",       "Trichy",        "22:30", "05:00", "6h 30m",  749, 36, 4.4, "WiFi,Blanket,Charging"),
        ("Setc Ultra Deluxe",     "SE-3002", "AC Seater",        "SETC",                "Chennai",       "Trichy",        "10:00", "16:30", "6h 30m",  549, 45, 4.0, "AC,Charging"),
        ("KPN Trichy Express",    "KP-3003", "Volvo Multi-Axle", "KPN Travels",         "Trichy",        "Chennai",       "21:00", "03:30", "6h 30m",  799, 45, 4.3, "WiFi,AC,Blanket,Snacks"),

        # Chennai ↔ Salem
        ("Salem Express",         "SX-4001", "AC Sleeper",       "Salem Travels",       "Chennai",       "Salem",         "22:00", "04:00", "6h 00m",  699, 36, 4.2, "WiFi,Blanket,Charging"),
        ("RouteRush Salem",       "RR-4002", "AC Seater",        "RouteRush",           "Chennai",       "Salem",         "15:00", "21:30", "6h 30m",  549, 45, 4.1, "AC,Charging,Water Bottle"),
        ("Vel Murugan Salem",     "VM-4003", "Non-AC Seater",    "Vel Murugan",         "Salem",         "Chennai",       "07:00", "13:30", "6h 30m",  349, 50, 3.8, "Charging"),

        # Chennai ↔ Tirunelveli
        ("KPN Nellai Express",    "KP-5001", "AC Sleeper",       "KPN Travels",         "Chennai",       "Tirunelveli",   "18:00", "06:00", "12h 00m", 1099, 36, 4.4, "WiFi,Blanket,Dinner,Charging"),
        ("SRS Nellai",            "SR-5002", "Volvo Multi-Axle", "SRS Travels",         "Chennai",       "Tirunelveli",   "19:00", "07:00", "12h 00m", 1199, 45, 4.5, "WiFi,AC,TV,Dinner,Blanket"),
        ("Parveen Nellai",        "PV-5003", "AC Seater",        "Parveen Travels",     "Tirunelveli",   "Chennai",       "17:00", "05:00", "12h 00m", 899, 45, 4.1, "AC,Charging,Water Bottle"),

        # Chennai ↔ Vellore
        ("Vellore Flyer",         "VF-6001", "AC Seater",        "SVR Travels",         "Chennai",       "Vellore",       "06:00", "09:30", "3h 30m",  349, 45, 4.0, "AC,Charging"),
        ("RouteRush Vellore",     "RR-6002", "AC Seater",        "RouteRush",           "Vellore",       "Chennai",       "16:00", "19:30", "3h 30m",  349, 45, 4.2, "AC,Charging,Water Bottle"),

        # Chennai ↔ Pondicherry
        ("Pondy Beach Express",   "PB-7001", "AC Seater",        "Pondy Travels",       "Chennai",       "Pondicherry",   "06:00", "09:30", "3h 30m",  299, 45, 4.1, "AC,Charging"),
        ("RouteRush Pondy",       "RR-7002", "Volvo Multi-Axle", "RouteRush Premium",   "Pondicherry",   "Chennai",       "17:00", "20:30", "3h 30m",  449, 45, 4.4, "WiFi,AC,Charging"),

        # Chennai ↔ Kanchipuram
        ("Kanchi Shuttle",        "KS-8001", "Non-AC Seater",    "SETC",                "Chennai",       "Kanchipuram",   "08:00", "10:00", "2h 00m",  149, 50, 3.9, "Charging"),

        # Madurai ↔ Coimbatore
        ("Pollachi Express",      "PE-9001", "AC Seater",        "Pollachi Travels",    "Madurai",       "Coimbatore",    "06:00", "12:30", "6h 30m",  499, 45, 4.0, "AC,Charging,Water Bottle"),
        ("KPN Madurai-CBE",       "KP-9002", "AC Sleeper",       "KPN Travels",         "Coimbatore",    "Madurai",       "22:00", "04:30", "6h 30m",  649, 36, 4.3, "WiFi,Blanket,Charging"),

        # Madurai ↔ Trichy
        ("Trichy Link",           "TL-1101", "Non-AC Seater",    "SETC",                "Madurai",       "Trichy",        "06:00", "09:00", "3h 00m",  199, 50, 4.0, "Charging"),
        ("RouteRush MDU-TRI",     "RR-1102", "AC Seater",        "RouteRush",           "Trichy",        "Madurai",       "14:00", "17:00", "3h 00m",  299, 45, 4.2, "AC,Charging,Water Bottle"),

        # Madurai ↔ Tirunelveli
        ("Nellai Star",           "NS-1201", "AC Seater",        "Star Travels",        "Madurai",       "Tirunelveli",   "08:00", "12:00", "4h 00m",  349, 45, 4.1, "AC,Charging"),
        ("RouteRush MDU-NEL",     "RR-1202", "AC Sleeper",       "RouteRush Premium",   "Tirunelveli",   "Madurai",       "20:00", "00:00", "4h 00m",  499, 36, 4.4, "WiFi,Blanket,Charging"),

        # Coimbatore ↔ Ooty
        ("Ooty Hill Express",     "OH-1301", "Non-AC Seater",    "SETC",                "Coimbatore",    "Ooty",          "06:30", "10:30", "4h 00m",  249, 50, 4.0, "Water Bottle"),
        ("RouteRush Nilgiris",    "RR-1302", "AC Seater",        "RouteRush",           "Ooty",          "Coimbatore",    "15:00", "19:00", "4h 00m",  399, 45, 4.3, "AC,Charging,Blanket"),

        # Coimbatore ↔ Salem / Erode
        ("Erode Connector",       "EC-1401", "Non-AC Seater",    "SETC",                "Coimbatore",    "Erode",         "07:00", "09:30", "2h 30m",  179, 50, 3.9, "Charging"),
        ("Salem Sprint",          "SS-1402", "AC Seater",        "Salem Travels",       "Coimbatore",    "Salem",         "08:00", "12:00", "4h 00m",  349, 45, 4.0, "AC,Charging"),
        ("RouteRush CBE-SLM",     "RR-1403", "AC Seater",        "RouteRush",           "Salem",         "Coimbatore",    "13:00", "17:00", "4h 00m",  349, 45, 4.1, "AC,Charging,Water Bottle"),

        # Thanjavur / Kumbakonam routes
        ("Temple City Express",   "TC-1501", "AC Seater",        "Temple Travels",      "Chennai",       "Thanjavur",     "22:00", "05:00", "7h 00m",  649, 45, 4.2, "AC,Blanket,Charging"),
        ("Kumbakonam Classic",    "KC-1502", "Non-AC Seater",    "SETC",                "Chennai",       "Kumbakonam",    "20:00", "04:00", "8h 00m",  449, 50, 3.9, "Charging,Water Bottle"),
        ("RouteRush Thanjavur",   "RR-1503", "AC Sleeper",       "RouteRush Premium",   "Thanjavur",     "Chennai",       "21:00", "04:00", "7h 00m",  749, 36, 4.5, "WiFi,Blanket,Charging"),

        # Thoothukudi / Nagercoil
        ("Tuticorin Express",     "TE-1601", "AC Seater",        "Southern Travels",    "Chennai",       "Thoothukudi",   "18:00", "07:00", "13h 00m", 1099, 45, 4.1, "AC,Dinner,Charging"),
        ("Cape Express",          "CE-1602", "AC Sleeper",       "Cape Travels",        "Chennai",       "Nagercoil",     "17:00", "07:00", "14h 00m", 1299, 36, 4.3, "WiFi,Blanket,Dinner,Charging"),
        ("Nagercoil Star",        "NS-1603", "Volvo Multi-Axle", "Star Travels",        "Nagercoil",     "Chennai",       "16:00", "06:00", "14h 00m", 1399, 45, 4.5, "WiFi,AC,TV,Dinner,Blanket"),
        ("Madurai-Nagercoil",     "MN-1604", "AC Seater",        "Southern Travels",    "Madurai",       "Nagercoil",     "08:00", "14:00", "6h 00m",  449, 45, 4.0, "AC,Charging"),

        # Hosur / Dindigul / Pollachi
        ("Hosur Shuttle",         "HS-1701", "Non-AC Seater",    "SETC",                "Chennai",       "Hosur",         "06:00", "12:00", "6h 00m",  349, 50, 3.8, "Charging"),
        ("Dindigul Express",      "DG-1702", "AC Seater",        "Dindigul Travels",    "Madurai",       "Dindigul",      "09:00", "10:30", "1h 30m",  149, 45, 4.0, "AC"),
        ("Pollachi Link",         "PL-1703", "Non-AC Seater",    "Pollachi Travels",    "Coimbatore",    "Pollachi",      "08:00", "09:30", "1h 30m",  99,  50, 3.9, "Water Bottle"),

        # Erode / Tirupur
        ("Tirupur Textile City",  "TT-1801", "AC Seater",        "Tirupur Travels",     "Chennai",       "Tirupur",       "21:00", "04:00", "7h 00m",  649, 45, 4.1, "AC,Charging,Water Bottle"),
        ("Erode Green Express",   "EG-1802", "AC Seater",        "Erode Travels",       "Chennai",       "Erode",         "22:00", "04:30", "6h 30m",  599, 45, 4.0, "AC,Charging"),
        ("RouteRush Tirupur",     "RR-1803", "AC Sleeper",       "RouteRush Premium",   "Tirupur",       "Chennai",       "21:30", "04:30", "7h 00m",  749, 36, 4.4, "WiFi,Blanket,Charging"),

        # ── Tamil Nadu ↔ Other States ─────────────────────────────────────
        # Chennai ↔ Bangalore
        ("RouteRush BLR",         "RR-2101", "AC Sleeper",       "RouteRush Premium",   "Chennai",       "Bangalore",     "22:00", "06:00", "8h 00m",  899, 36, 4.5, "WiFi,Charging,Blanket,Water Bottle"),
        ("Phoenix Flyer",         "PF-2102", "AC Sleeper",       "Phoenix Travels",     "Bangalore",     "Chennai",       "23:00", "05:30", "6h 30m",  849, 36, 4.5, "WiFi,Blanket,Water Bottle,Charging"),
        ("SRS Bangalore",         "SR-2103", "Volvo Multi-Axle", "SRS Travels",         "Chennai",       "Bangalore",     "21:00", "05:00", "8h 00m",  999, 45, 4.6, "WiFi,AC,Blanket,Snacks,TV"),
        ("Green Line BLR",        "GL-2104", "Volvo Multi-Axle", "Green Line Travels",  "Bangalore",     "Chennai",       "22:30", "06:30", "8h 00m",  949, 45, 4.4, "WiFi,AC,Charging,Blanket"),

        # Chennai ↔ Hyderabad
        ("Blue Sky Express",      "BS-2201", "AC Sleeper",       "Blue Sky Travels",    "Chennai",       "Hyderabad",     "19:00", "05:00", "10h 00m", 1099, 36, 4.4, "WiFi,TV,Blanket,Dinner"),
        ("Sapphire Cruiser",      "SC-2202", "Volvo Multi-Axle", "Sapphire Travels",    "Hyderabad",     "Chennai",       "20:00", "06:00", "10h 00m", 1199, 45, 4.6, "WiFi,AC,TV,Dinner,Blanket"),

        # Other Inter-State Routes
        ("Royal Cruiser",         "RC-3001", "Volvo Multi-Axle", "Royal Travels",       "Mumbai",        "Pune",          "08:00", "11:30", "3h 30m",  549, 45, 4.2, "AC,WiFi,Charging Point"),
        ("Eagle Superfast",       "EG-3002", "AC Seater",        "Eagle Travels",       "Delhi",         "Jaipur",        "06:30", "12:00", "5h 30m",  699, 45, 4.0, "AC,Charging Point,Reading Light"),
        ("Star Line Deluxe",      "SL-3003", "AC Sleeper",       "Star Line Travels",   "Hyderabad",     "Vijayawada",    "21:30", "04:30", "7h 00m",  799, 36, 4.3, "WiFi,Blanket,Snacks,Water Bottle"),
        ("Green Line Premium",    "GL-3004", "Volvo Multi-Axle", "Green Line Travels",  "Bangalore",     "Hyderabad",     "22:30", "06:30", "8h 00m",  999, 45, 4.6, "WiFi,AC,Charging,Blanket,Snacks"),
        ("Night Rider PRO",       "NR-3005", "AC Sleeper",       "Night Travels",       "Mumbai",        "Bangalore",     "18:00", "08:00", "14h 00m", 1299, 36, 4.7, "WiFi,AC,TV,Dinner,Blanket,Pillow"),
        ("RouteRush Platinum",    "RP-3006", "AC Sleeper",       "RouteRush Premium",   "Mumbai",        "Goa",           "20:00", "06:00", "10h 00m", 1499, 36, 4.8, "WiFi,AC,TV,Dinner,Breakfast,Blanket,Pillow"),

        # Coimbatore / Madurai ↔ Bangalore
        ("CBE-BLR Express",       "CB-4001", "AC Sleeper",       "SRS Travels",         "Coimbatore",    "Bangalore",     "22:00", "05:00", "7h 00m",  749, 36, 4.3, "WiFi,Blanket,Charging"),
        ("Madurai-BLR Night",     "MB-4002", "Volvo Multi-Axle", "KPN Travels",         "Madurai",       "Bangalore",     "20:00", "06:00", "10h 00m", 999, 45, 4.4, "WiFi,AC,Blanket,Dinner"),
        ("RouteRush BLR-MDU",     "RR-4003", "AC Sleeper",       "RouteRush Premium",   "Bangalore",     "Madurai",       "21:00", "07:00", "10h 00m", 949, 36, 4.5, "WiFi,Blanket,Dinner,Charging"),
        ("Bangalore-CBE Runner",  "BC-4004", "AC Seater",        "Green Line Travels",  "Bangalore",     "Coimbatore",    "08:00", "15:00", "7h 00m",  599, 45, 4.1, "AC,Charging,Water Bottle"),

        # Trichy / Salem ↔ Bangalore
        ("Trichy-BLR Express",    "TB-4101", "AC Sleeper",       "Parveen Travels",     "Trichy",        "Bangalore",     "21:00", "05:00", "8h 00m",  799, 36, 4.2, "WiFi,Blanket,Charging"),
        ("Salem-BLR Runner",      "SB-4102", "AC Seater",        "Salem Travels",       "Salem",         "Bangalore",     "06:00", "12:00", "6h 00m",  549, 45, 4.0, "AC,Charging"),
    ]

    for b in buses:
        cur.execute(
            """INSERT INTO buses
               (bus_name, bus_number, bus_type, operator, from_city, to_city,
                departure_time, arrival_time, duration, price, total_seats,
                rating, amenities)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            b,
        )


# ── Auth Decorator ───────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ── ROUTES / "SERVLETS" ─────────────────────────────────────────────────────

# ── Landing Page ─────────────────────────────────────────────────────────────

@app.route("/")
def landing():
    """Render the landing page with 3-D bus animation & parallax effect."""
    popular_routes = [
        {"from": "Chennai", "to": "Madurai", "price": 499, "buses": 42},
        {"from": "Chennai", "to": "Coimbatore", "price": 699, "buses": 38},
        {"from": "Chennai", "to": "Bangalore", "price": 849, "buses": 55},
        {"from": "Madurai", "to": "Chennai", "price": 399, "buses": 35},
        {"from": "Chennai", "to": "Trichy", "price": 549, "buses": 28},
        {"from": "Coimbatore", "to": "Chennai", "price": 799, "buses": 32},
    ]
    cities = _get_all_cities()
    return render_template("landing.html", popular_routes=popular_routes, cities=cities)


# ── Login Servlet ────────────────────────────────────────────────────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = query_db("SELECT * FROM users WHERE username = ? OR email = ?",
                        (username, username), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"] or user["username"]
            flash("Welcome back, " + session["full_name"] + "!", "success")
            return redirect(url_for("booking"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


# ── Register Servlet ─────────────────────────────────────────────────────────

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username  = request.form.get("username", "").strip()
        email     = request.form.get("email", "").strip()
        full_name = request.form.get("full_name", "").strip()
        phone     = request.form.get("phone", "").strip()
        password  = request.form.get("password", "")
        confirm   = request.form.get("confirm_password", "")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("register.html")

        try:
            execute_db(
                """INSERT INTO users (username, email, password_hash, full_name, phone)
                   VALUES (?, ?, ?, ?, ?)""",
                (username, email, generate_password_hash(password), full_name, phone),
            )
            flash("Account created successfully! Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username or email already exists.", "danger")

    return render_template("register.html")


# ── Logout ───────────────────────────────────────────────────────────────────

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("landing"))


# ── Booking Servlet (search page) ───────────────────────────────────────────

@app.route("/booking")
@login_required
def booking():
    cities = _get_all_cities()
    return render_template("booking.html", cities=cities)


# ── Search API (AJAX / JSON) ────────────────────────────────────────────────

@app.route("/api/search", methods=["POST"])
def api_search():
    """Return matching buses as JSON.  Called via AJAX from the booking page."""
    data = request.get_json()
    from_city = data.get("from", "")
    to_city   = data.get("to", "")
    date      = data.get("date", "")
    bus_type  = data.get("bus_type", "all")

    query = """SELECT * FROM buses
               WHERE LOWER(from_city) = LOWER(?)
                 AND LOWER(to_city)   = LOWER(?)"""
    params = [from_city, to_city]

    if bus_type and bus_type != "all":
        query += " AND LOWER(bus_type) = LOWER(?)"
        params.append(bus_type)

    query += " ORDER BY price ASC"
    buses = query_db(query, params)

    results = []
    for b in buses:
        # Count already-booked seats for the requested date
        booked = query_db(
            "SELECT COUNT(*) as cnt FROM booked_seats WHERE bus_id=? AND travel_date=?",
            (b["id"], date), one=True
        )
        booked_count = booked["cnt"] if booked else 0
        available = b["total_seats"] - booked_count

        results.append({
            "id":             b["id"],
            "bus_name":       b["bus_name"],
            "bus_number":     b["bus_number"],
            "bus_type":       b["bus_type"],
            "operator":       b["operator"],
            "from_city":      b["from_city"],
            "to_city":        b["to_city"],
            "departure_time": b["departure_time"],
            "arrival_time":   b["arrival_time"],
            "duration":       b["duration"],
            "price":          b["price"],
            "total_seats":    b["total_seats"],
            "available_seats": available,
            "rating":         b["rating"],
            "amenities":      b["amenities"].split(",") if b["amenities"] else [],
        })

    return jsonify({"buses": results, "count": len(results)})


# ── Seat Selection Servlet ───────────────────────────────────────────────────

@app.route("/seats/<int:bus_id>")
@login_required
def seats(bus_id):
    travel_date = request.args.get("date", "")
    bus = query_db("SELECT * FROM buses WHERE id = ?", (bus_id,), one=True)
    if not bus:
        flash("Bus not found.", "danger")
        return redirect(url_for("booking"))

    session["current_bus_id"]   = bus_id
    session["current_travel_date"] = travel_date
    return render_template("seats.html", bus=bus, travel_date=travel_date)


# ── Seat Availability API (AJAX / JSON) ─────────────────────────────────────

@app.route("/api/seats/<int:bus_id>")
def api_seats(bus_id):
    """Return booked seats for a bus on a given date."""
    travel_date = request.args.get("date", "")
    booked = query_db(
        "SELECT seat_number FROM booked_seats WHERE bus_id=? AND travel_date=?",
        (bus_id, travel_date),
    )
    return jsonify({"booked_seats": [s["seat_number"] for s in booked]})


# ── Passenger Details Servlet ────────────────────────────────────────────────

@app.route("/details", methods=["GET", "POST"])
@login_required
def details():
    if request.method == "POST":
        data = request.get_json()
        session["selected_seats"] = data.get("seats", [])
        session["passenger_count"] = len(session["selected_seats"])
        return jsonify({"status": "ok"})

    bus_id = session.get("current_bus_id")
    bus = query_db("SELECT * FROM buses WHERE id = ?", (bus_id,), one=True)
    selected_seats = session.get("selected_seats", [])
    return render_template(
        "details.html", bus=bus,
        selected_seats=selected_seats,
        travel_date=session.get("current_travel_date", ""),
    )


# ── Payment Servlet ─────────────────────────────────────────────────────────

@app.route("/payment")
@login_required
def payment():
    bus_id = session.get("current_bus_id")
    bus = query_db("SELECT * FROM buses WHERE id = ?", (bus_id,), one=True)
    selected_seats = session.get("selected_seats", [])
    total = bus["price"] * len(selected_seats) if bus else 0
    return render_template(
        "payment.html", bus=bus,
        selected_seats=selected_seats,
        total=total,
        travel_date=session.get("current_travel_date", ""),
    )


# ── Process Payment API (AJAX / JSON) ───────────────────────────────────────

@app.route("/api/payment", methods=["POST"])
@login_required
def api_payment():
    """Process payment, create booking, save passengers & booked seats."""
    data = request.get_json()
    passengers     = data.get("passengers", [])
    payment_method = data.get("payment_method", "card")

    bus_id      = session.get("current_bus_id")
    travel_date = session.get("current_travel_date")
    user_id     = session["user_id"]

    bus = query_db("SELECT * FROM buses WHERE id=?", (bus_id,), one=True)
    if not bus:
        return jsonify({"status": "error", "message": "Bus not found"}), 400

    selected_seats = [p["seat"] for p in passengers]
    total_amount   = bus["price"] * len(passengers)
    booking_id     = "RR" + uuid.uuid4().hex[:8].upper()
    transaction_id = "TXN" + uuid.uuid4().hex[:10].upper()

    conn = get_db()
    cur = conn.cursor()
    try:
        # 1. Create booking
        cur.execute(
            """INSERT INTO bookings
               (booking_id, user_id, bus_id, travel_date, total_passengers, total_amount, status)
               VALUES (?,?,?,?,?,?,?)""",
            (booking_id, user_id, bus_id, travel_date, len(passengers), total_amount, "confirmed"),
        )

        # 2. Save passengers
        for p in passengers:
            cur.execute(
                "INSERT INTO passengers (booking_id, name, age, gender, seat_number) VALUES (?,?,?,?,?)",
                (booking_id, p["name"], p["age"], p["gender"], p["seat"]),
            )

        # 3. Mark seats as booked
        for seat in selected_seats:
            cur.execute(
                "INSERT INTO booked_seats (bus_id, travel_date, seat_number, booking_id) VALUES (?,?,?,?)",
                (bus_id, travel_date, seat, booking_id),
            )

        # 4. Record payment
        cur.execute(
            """INSERT INTO payments
               (booking_id, amount, payment_method, transaction_id, status)
               VALUES (?,?,?,?,?)""",
            (booking_id, total_amount, payment_method, transaction_id, "success"),
        )

        conn.commit()
    except Exception as e:
        conn.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        conn.close()

    session["last_booking_id"] = booking_id
    return jsonify({
        "status":         "success",
        "booking_id":     booking_id,
        "transaction_id": transaction_id,
        "total_amount":   total_amount,
    })


# ── Ticket Servlet ───────────────────────────────────────────────────────────

@app.route("/ticket/<booking_id>")
@login_required
def ticket(booking_id):
    booking = query_db("SELECT * FROM bookings WHERE booking_id=?", (booking_id,), one=True)
    if not booking:
        flash("Booking not found.", "danger")
        return redirect(url_for("booking"))

    bus = query_db("SELECT * FROM buses WHERE id=?", (booking["bus_id"],), one=True)
    passengers = query_db("SELECT * FROM passengers WHERE booking_id=?", (booking_id,))
    payment = query_db("SELECT * FROM payments WHERE booking_id=?", (booking_id,), one=True)

    return render_template(
        "ticket.html",
        booking=booking, bus=bus,
        passengers=passengers, payment=payment,
    )


# ── My Bookings (bonus) ─────────────────────────────────────────────────────

@app.route("/my-bookings")
@login_required
def my_bookings():
    bookings = query_db(
        """SELECT b.*, bus.bus_name, bus.from_city, bus.to_city,
                  bus.departure_time, bus.arrival_time
           FROM bookings b
           JOIN buses bus ON b.bus_id = bus.id
           WHERE b.user_id = ?
           ORDER BY b.created_at DESC""",
        (session["user_id"],),
    )
    return render_template("my_bookings.html", bookings=bookings)


# ── Admin: Database Management Panel ────────────────────────────────────────

@app.route("/admin")
@login_required
def admin():
    users = query_db("SELECT id, username, email, full_name, phone, created_at FROM users")
    buses = query_db("SELECT * FROM buses")
    bookings = query_db(
        """SELECT b.*, u.username, bus.bus_name
           FROM bookings b
           JOIN users u ON b.user_id = u.id
           JOIN buses bus ON b.bus_id = bus.id
           ORDER BY b.created_at DESC"""
    )
    payments = query_db(
        """SELECT p.*, b.booking_id as bid
           FROM payments p
           JOIN bookings b ON p.booking_id = b.booking_id
           ORDER BY p.created_at DESC"""
    )
    return render_template("admin.html", users=users, buses=buses,
                           bookings=bookings, payments=payments)


# ── Admin API — CRUD for buses ───────────────────────────────────────────────

@app.route("/api/admin/bus", methods=["POST"])
@login_required
def admin_add_bus():
    data = request.get_json()
    execute_db(
        """INSERT INTO buses
           (bus_name, bus_number, bus_type, operator, from_city, to_city,
            departure_time, arrival_time, duration, price, total_seats, rating, amenities)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (data["bus_name"], data["bus_number"], data["bus_type"], data["operator"],
         data["from_city"], data["to_city"], data["departure_time"], data["arrival_time"],
         data["duration"], data["price"], data["total_seats"], data.get("rating", 4.0),
         data.get("amenities", "")),
    )
    return jsonify({"status": "ok"})


@app.route("/api/admin/bus/<int:bus_id>", methods=["DELETE"])
@login_required
def admin_delete_bus(bus_id):
    execute_db("DELETE FROM buses WHERE id = ?", (bus_id,))
    return jsonify({"status": "ok"})


# ── Utility ──────────────────────────────────────────────────────────────────

def _get_all_cities():
    rows = query_db("SELECT DISTINCT from_city FROM buses UNION SELECT DISTINCT to_city FROM buses")
    return sorted(set(r[0] for r in rows))


# ── Startup ──────────────────────────────────────────────────────────────────

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
