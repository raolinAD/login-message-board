from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from pathlib import Path
from datetime import datetime

app = Flask(__name__)
app.secret_key = "replace-this-with-a-random-secret-key"

DB_FILE = Path("users.db")


def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    conn.commit()
    conn.close()


def get_user_by_username(username):
    conn = get_connection()
    user = conn.execute(
        "SELECT id, username, password_hash FROM users WHERE username = ?",
        (username,)
    ).fetchone()
    conn.close()
    return user


def get_user_by_id(user_id):
    conn = get_connection()
    user = conn.execute(
        "SELECT id, username, password_hash FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    conn.close()
    return user


def create_user(username, password):
    conn = get_connection()
    conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, generate_password_hash(password))
    )
    conn.commit()
    conn.close()


def update_username(user_id, username):
    conn = get_connection()
    conn.execute(
        "UPDATE users SET username = ? WHERE id = ?",
        (username, user_id)
    )
    conn.commit()
    conn.close()


def update_password(user_id, new_password):
    conn = get_connection()
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_password), user_id)
    )
    conn.commit()
    conn.close()


def get_messages_by_user_id(user_id):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT id, content, created_at
        FROM messages
        WHERE user_id = ?
        ORDER BY id DESC
        """,
        (user_id,)
    ).fetchall()
    conn.close()

    return [
        {
            "id": row["id"],
            "content": row["content"],
            "created_at": row["created_at"]
        }
        for row in rows
    ]


def create_message(user_id, content):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO messages (user_id, content, created_at)
        VALUES (?, ?, ?)
        """,
        (user_id, content, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()


def update_message(message_id, user_id, content):
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE messages SET content = ? WHERE id = ? AND user_id = ?",
        (content, message_id, user_id)
    )
    conn.commit()
    updated = cursor.rowcount
    conn.close()
    return updated > 0


def delete_message(message_id, user_id):
    conn = get_connection()
    cursor = conn.execute(
        "DELETE FROM messages WHERE id = ? AND user_id = ?",
        (message_id, user_id)
    )
    conn.commit()
    deleted = cursor.rowcount
    conn.close()
    return deleted > 0


init_db()


@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return redirect(url_for("dashboard"))


@app.route("/register", methods=["GET", "POST"])
def register():
    error = ""

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()

        if not username or not password:
            error = "用户名和密码不能为空。"
        elif get_user_by_username(username) is not None:
            error = "这个用户名已经存在。"
        else:
            create_user(username, password)
            return redirect(url_for("login"))

    return render_template("register.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()

        user = get_user_by_username(username)

        if user is None or not check_password_hash(user["password_hash"], password):
            error = "用户名或密码错误。"
        else:
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

    return render_template("login.html", error=error)


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user = get_user_by_id(session["user_id"])

    if user is None:
        session.clear()
        return redirect(url_for("login"))

    return render_template("dashboard.html", username=user["username"])


@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user = get_user_by_id(session["user_id"])

    if user is None:
        session.clear()
        return redirect(url_for("login"))

    username_error = ""
    password_error = ""
    success = ""

    if request.method == "POST":
        action = request.form.get("action")

        if action == "username":
            new_username = (request.form.get("new_username") or "").strip()

            if not new_username:
                username_error = "新用户名不能为空。"
            else:
                existing_user = get_user_by_username(new_username)

                if existing_user is not None and existing_user["id"] != user["id"]:
                    username_error = "这个用户名已经被别人使用了。"
                else:
                    update_username(user["id"], new_username)
                    success = "用户名修改成功。"
                    user = get_user_by_id(session["user_id"])

        elif action == "password":
            old_password = (request.form.get("old_password") or "").strip()
            new_password = (request.form.get("new_password") or "").strip()

            if not old_password or not new_password:
                password_error = "旧密码和新密码都不能为空。"
            elif not check_password_hash(user["password_hash"], old_password):
                password_error = "旧密码不正确。"
            else:
                update_password(user["id"], new_password)
                success = "密码修改成功。"
                user = get_user_by_id(session["user_id"])

    return render_template(
        "profile.html",
        username=user["username"],
        username_error=username_error,
        password_error=password_error,
        success=success
    )


@app.route("/api/messages", methods=["GET", "POST"])
def messages_api():
    user_id = session.get("user_id")

    if not user_id:
        return {"error": "请先登录。"}, 401

    if request.method == "POST":
        data = request.get_json()
        content = (data.get("content") or "").strip()

        if not content:
            return {"error": "留言不能为空。"}, 400

        create_message(user_id, content)
        return {"messages": get_messages_by_user_id(user_id)}

    return {"messages": get_messages_by_user_id(user_id)}


@app.route("/api/messages/<int:message_id>", methods=["PUT", "DELETE"])
def message_detail(message_id):
    user_id = session.get("user_id")

    if not user_id:
        return {"error": "请先登录。"}, 401

    if request.method == "DELETE":
        deleted = delete_message(message_id, user_id)

        if not deleted:
            return {"error": "留言不存在。"}, 404

        return {"messages": get_messages_by_user_id(user_id)}

    data = request.get_json()
    content = (data.get("content") or "").strip()

    if not content:
        return {"error": "留言不能为空。"}, 400

    updated = update_message(message_id, user_id, content)

    if not updated:
        return {"error": "留言不存在。"}, 404

    return {"messages": get_messages_by_user_id(user_id)}


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
