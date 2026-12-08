import os
import time
from datetime import datetime
from functools import wraps

import pymysql
from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, abort)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

import config

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ----------------------------------------------------------------
#  Database helpers
# ----------------------------------------------------------------
def get_conn():
    return pymysql.connect(host=config.DB_HOST, user=config.DB_USER,
                           password=config.DB_PASSWORD, database=config.DB_NAME,
                           charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor)


def query(sql, args=(), one=False):
    """Run a SELECT and return rows (or one row)."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, args)
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows
    finally:
        conn.close()


def execute(sql, args=()):
    """Run INSERT / UPDATE / DELETE."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, args)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


# ----------------------------------------------------------------
#  Helpers
# ----------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "admin" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def save_image(file):
    """Save an uploaded image; return 'uploads/filename' or None."""
    if not file or file.filename == "":
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXT:
        return None
    name = f"{int(time.time())}_{secure_filename(file.filename)}"
    file.save(os.path.join(UPLOAD_FOLDER, name))
    return "uploads/" + name


@app.context_processor
def inject_categories():
    try:
        cats = query("SELECT * FROM category ORDER BY category_name")
    except Exception:
        cats = []
    return {"nav_categories": cats}


# ----------------------------------------------------------------
#  Reader pages
# ----------------------------------------------------------------
@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", type=int)

    sql = ("SELECT n.*, c.category_name FROM news n "
           "LEFT JOIN category c ON n.category_id = c.category_id "
           "WHERE n.status = 'published'")
    args = []
    if q:
        sql += " AND n.title LIKE %s"
        args.append(f"%{q}%")
    if cat:
        sql += " AND n.category_id = %s"
        args.append(cat)
    sql += " ORDER BY n.publication_date DESC"

    news = query(sql, args)
    return render_template("home.html", news=news, q=q, selected_cat=cat)


@app.route("/news/<int:news_id>")
def news_detail(news_id):
    item = query("SELECT n.*, c.category_name FROM news n "
                 "LEFT JOIN category c ON n.category_id = c.category_id "
                 "WHERE n.news_id = %s", (news_id,), one=True)
    if not item or (item["status"] != "published" and "admin" not in session):
        abort(404)
    return render_template("news_detail.html", item=item)


# ----------------------------------------------------------------
#  Admin: login / logout / dashboard
# ----------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = query("SELECT * FROM admin WHERE username = %s", (username,), one=True)
        if user and check_password_hash(user["password"], password):
            session["admin"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/admin")
@login_required
def dashboard():
    total = query("SELECT COUNT(*) AS n FROM news", one=True)["n"]
    published = query("SELECT COUNT(*) AS n FROM news WHERE status='published'", one=True)["n"]
    cats = query("SELECT COUNT(*) AS n FROM category", one=True)["n"]
    return render_template("admin/dashboard.html", total=total,
                           published=published, drafts=total - published, cats=cats)


# ----------------------------------------------------------------
#  Admin: news management (add / edit / publish / delete)
# ----------------------------------------------------------------
@app.route("/admin/news")
@login_required
def manage_news():
    news = query("SELECT n.*, c.category_name FROM news n "
                 "LEFT JOIN category c ON n.category_id = c.category_id "
                 "ORDER BY n.publication_date DESC")
    return render_template("admin/manage_news.html", news=news)


@app.route("/admin/news/add", methods=["GET", "POST"])
@login_required
def add_news():
    categories = query("SELECT * FROM category ORDER BY category_name")
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        category_id = request.form.get("category_id", type=int)
        status = "published" if request.form.get("status") == "published" else "draft"
        if not title or not content or not category_id:
            flash("Title, category and content are required.", "error")
            return render_template("admin/news_form.html", categories=categories,
                                   item=None, mode="Add")
        image_path = save_image(request.files.get("image"))
        execute("INSERT INTO news (title, content, category_id, publication_date, status, image_path) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (title, content, category_id, datetime.now(), status, image_path))
        flash("News report added.", "success")
        return redirect(url_for("manage_news"))
    return render_template("admin/news_form.html", categories=categories, item=None, mode="Add")


@app.route("/admin/news/<int:news_id>/edit", methods=["GET", "POST"])
@login_required
def edit_news(news_id):
    item = query("SELECT * FROM news WHERE news_id = %s", (news_id,), one=True)
    if not item:
        abort(404)
    categories = query("SELECT * FROM category ORDER BY category_name")
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        category_id = request.form.get("category_id", type=int)
        status = "published" if request.form.get("status") == "published" else "draft"
        if not title or not content or not category_id:
            flash("Title, category and content are required.", "error")
            return render_template("admin/news_form.html", categories=categories,
                                   item=item, mode="Edit")
        image_path = save_image(request.files.get("image")) or item["image_path"]
        execute("UPDATE news SET title=%s, content=%s, category_id=%s, status=%s, image_path=%s "
                "WHERE news_id=%s",
                (title, content, category_id, status, image_path, news_id))
        flash("News report updated.", "success")
        return redirect(url_for("manage_news"))
    return render_template("admin/news_form.html", categories=categories, item=item, mode="Edit")


@app.route("/admin/news/<int:news_id>/toggle", methods=["POST"])
@login_required
def toggle_news(news_id):
    item = query("SELECT status FROM news WHERE news_id = %s", (news_id,), one=True)
    if not item:
        abort(404)
    new_status = "draft" if item["status"] == "published" else "published"
    execute("UPDATE news SET status=%s WHERE news_id=%s", (new_status, news_id))
    flash(f"News is now {new_status}.", "success")
    return redirect(url_for("manage_news"))


@app.route("/admin/news/<int:news_id>/delete", methods=["POST"])
@login_required
def delete_news(news_id):
    execute("DELETE FROM news WHERE news_id = %s", (news_id,))
    flash("News report deleted.", "success")
    return redirect(url_for("manage_news"))


# ----------------------------------------------------------------
#  Admin: category management
# ----------------------------------------------------------------
@app.route("/admin/categories", methods=["GET", "POST"])
@login_required
def manage_categories():
    if request.method == "POST":
        name = request.form.get("category_name", "").strip()
        if not name:
            flash("Category name cannot be empty.", "error")
        elif query("SELECT 1 FROM category WHERE category_name = %s", (name,), one=True):
            flash("That category already exists.", "error")
        else:
            execute("INSERT INTO category (category_name) VALUES (%s)", (name,))
            flash("Category added.", "success")
        return redirect(url_for("manage_categories"))
    cats = query("SELECT c.*, (SELECT COUNT(*) FROM news n WHERE n.category_id = c.category_id) AS total "
                 "FROM category c ORDER BY c.category_name")
    return render_template("admin/manage_categories.html", cats=cats)


@app.route("/admin/categories/<int:category_id>/delete", methods=["POST"])
@login_required
def delete_category(category_id):
    execute("DELETE FROM category WHERE category_id = %s", (category_id,))
    flash("Category deleted.", "success")
    return redirect(url_for("manage_categories"))


if __name__ == "__main__":
    app.run(debug=True)
