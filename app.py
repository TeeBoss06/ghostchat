from flask import Flask, render_template, request, redirect, session
from flask_bcrypt import Bcrypt
import sqlite3
import random
import string 

anonymous_names = [
    "Ghost",
    "Shadow",
    "Phantom",
    "Unknown",
    "Mystery",
    "Cipher",
    "Silent",
    "Echo"
]


app = Flask(__name__)

app.secret_key = "supersecretkey"

bcrypt = Bcrypt(app)


# DATABASE SETUP
def init_db():

    conn = sqlite3.connect("database.db")

    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS groups(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_name TEXT,
        group_code TEXT UNIQUE,
        creator TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_code TEXT,
        anonymous_name TEXT,
        message TEXT
)
""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS group_members(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        group_code TEXT,
        anonymous_name TEXT
)
""")

    conn.commit()
    conn.close()


init_db()


# HOME PAGE
@app.route("/")
def home():
    return render_template("index.html")


# SIGNUP
@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        conn = sqlite3.connect("database.db")

        cursor = conn.cursor()

        try:

            cursor.execute(
                "INSERT INTO users(username, password) VALUES(?, ?)",
                (username, hashed_password)
            )

            conn.commit()

            return redirect("/login")

        except:
            return "Username already exists"

        finally:
            conn.close()

    return render_template("signup.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")

        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        )

        user = cursor.fetchone()

        conn.close()

        if user and bcrypt.check_password_hash(user[2], password):

            session["username"] = username

            return redirect("/dashboard")

        else:
            return "Invalid username or password"

    return render_template("login.html")


# DASHBOARD
@app.route("/dashboard")
def dashboard():

    if "username" not in session:
        return redirect("/login")

    return render_template(
        "dashboard.html",
        username=session["username"]
    )

# CREATE GROUP
@app.route("/create_group", methods=["GET", "POST"])
def create_group():

    if "username" not in session:
        return redirect("/login")

    if request.method == "POST":

        group_name = request.form["group_name"]

        group_code = ''.join(
            random.choices(
                string.ascii_uppercase + string.digits,
                k=6
            )
        )

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        # CREATE GROUP
        cursor.execute(
            """
            INSERT INTO groups(group_name, group_code, creator)
            VALUES(?, ?, ?)
            """,
            (
                group_name,
                group_code,
                session["username"]
            )
        )

        # CREATE ANONYMOUS IDENTITY FOR CREATOR
        anonymous_name = (
            random.choice(anonymous_names)
            + str(random.randint(100, 999))
        )

        cursor.execute(
            """
            INSERT INTO group_members(
                username,
                group_code,
                anonymous_name
            )
            VALUES(?, ?, ?)
            """,
            (
                session["username"],
                group_code,
                anonymous_name
            )
        )

        conn.commit()
        conn.close()

        return redirect(f"/group/{group_code}")

    return render_template("create_group.html")

# JOIN GROUP
@app.route("/join_group", methods=["GET", "POST"])
def join_group():

    if "username" not in session:
        return redirect("/login")

    if request.method == "POST":

        group_code = request.form["group_code"]

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        # CHECK IF GROUP EXISTS
        cursor.execute(
            "SELECT * FROM groups WHERE group_code=?",
            (group_code,)
        )

        group = cursor.fetchone()

        if group:

            # CHECK IF USER ALREADY HAS ANONYMOUS NAME
            cursor.execute(
                """
                SELECT * FROM group_members
                WHERE username=? AND group_code=?
                """,
                (
                    session["username"],
                    group_code
                )
            )

            existing_member = cursor.fetchone()

            # CREATE NEW ANONYMOUS NAME
            if not existing_member:

                anonymous_name = (
                    random.choice(anonymous_names)
                    + str(random.randint(100, 999))
                )

                cursor.execute(
                    """
                    INSERT INTO group_members(
                        username,
                        group_code,
                        anonymous_name
                    )
                    VALUES(?, ?, ?)
                    """,
                    (
                        session["username"],
                        group_code,
                        anonymous_name
                    )
                )

                conn.commit()

            conn.close()

            return redirect(f"/group/{group_code}")

        conn.close()

        return "Group not found"

    return render_template("join_group.html")

# GROUP CHAT
@app.route("/group/<group_code>", methods=["GET", "POST"])
def group_chat(group_code):

    if "username" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    # CHECK IF GROUP EXISTS
    cursor.execute(
        "SELECT * FROM groups WHERE group_code=?",
        (group_code,)
    )

    group = cursor.fetchone()

    if not group:
        conn.close()
        return "Group does not exist"

    # SEND MESSAGE
    if request.method == "POST":

        message = request.form["message"]

        # GET USER'S SAVED ANONYMOUS NAME
        cursor.execute(
            """
            SELECT anonymous_name
            FROM group_members
            WHERE username=? AND group_code=?
            """,
            (
                session["username"],
                group_code
            )
        )

        anonymous_user = cursor.fetchone()

        anonymous_name = anonymous_user[0]

        # SAVE MESSAGE
        cursor.execute(
            """
            INSERT INTO messages(
                group_code,
                anonymous_name,
                message
            )
            VALUES(?, ?, ?)
            """,
            (
                group_code,
                anonymous_name,
                message
            )
        )

        conn.commit()
        conn.close()

        # IMPORTANT FIX
        return redirect(f"/group/{group_code}")

    # GET ALL MESSAGES
    cursor.execute(
        """
        SELECT anonymous_name, message
        FROM messages
        WHERE group_code=?
        """,
        (group_code,)
    )

    messages = cursor.fetchall()

    conn.close()

    return render_template(
        "group_chat.html",
        group_name=group[1],
        group_code=group[2],
        messages=messages
    )

# LOGOUT
@app.route("/logout")
def logout():

    session.pop("username", None)

    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)