from flask import Flask, render_template, request, redirect, url_for, session, flash
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "change-this-secret-key-in-production"

# ----------------------------------------------------------------------
# IN-MEMORY DATA STORE  (resets when the server restarts — expected)
# ----------------------------------------------------------------------

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

books = [
    {"id": 1, "title": "The Alchemist", "author": "Paulo Coelho", "category": "Fiction",
     "total_copies": 3, "available_copies": 2},
    {"id": 2, "title": "Clean Code", "author": "Robert C. Martin", "category": "Technology",
     "total_copies": 2, "available_copies": 2},
    {"id": 3, "title": "Sapiens", "author": "Yuval Noah Harari", "category": "History",
     "total_copies": 4, "available_copies": 3},
    {"id": 4, "title": "Atomic Habits", "author": "James Clear", "category": "Self-Help",
     "total_copies": 2, "available_copies": 1},
]
next_book_id = 5
 
members     = {
    # username: {name, email, password}
}

issued_records = []
next_record_id = 1

FINE_PER_DAY = 5      # Rs. 5/day late fine
LOAN_PERIOD_DAYS = 14


# ----------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------

def is_logged_in():
    return "username" in session

def is_admin():
    return session.get("role") == "admin"

def find_book(book_id):
    return next((b for b in books if b["id"] == book_id), None)

def get_member_records(username, active_only=False):
    recs = [r for r in issued_records if r["username"] == username]
    if active_only:
        recs = [r for r in recs if r["return_date"] is None]
    return recs
 
def calculate_fine(due_date, return_date):
    due = datetime.strptime(due_date, "%Y-%m-%d")
    ret = datetime.strptime(return_date, "%Y-%m-%d")
    late_days = (ret - due).days
    return late_days * FINE_PER_DAY if late_days > 0 else 0

def is_overdue(record):
    if record["return_date"] is not None:
        return False
    due = datetime.strptime(record["due_date"], "%Y-%m-%d")
    return datetime.now() > due


# ----------------------------------------------------------------------
# LOGIN REQUIRED DECORATORS (simple function checks, no extra imports)
# ----------------------------------------------------------------------

def require_login():
    if not is_logged_in():
        flash("Please log in to continue.", "error")
        return redirect(url_for("login"))
    return None

def require_admin():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))
    return None


# ----------------------------------------------------------------------
# ROUTES: HOME / AUTH
# ----------------------------------------------------------------------

@app.route("/")
def home():
    if is_logged_in():
        if is_admin():
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not name or not email or not password:
            flash("All fields are required.", "error")
            return redirect(url_for("register"))

        if username == ADMIN_USERNAME or username in members:
            flash("Username already taken. Choose another.", "error")
            return redirect(url_for("register"))

        members[username] = {"name": name, "email": email, "password": password}
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["username"] = username
            session["role"] = "admin"
            flash("Welcome back, Admin!", "success")
            return redirect(url_for("admin_dashboard"))

        member = members.get(username)
        if member and member["password"] == password:
            session["username"] = username
            session["role"] = "member"
            flash(f"Welcome back, {member['name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# ----------------------------------------------------------------------
# ROUTES: CATALOG (shared by both roles)
# ----------------------------------------------------------------------

@app.route("/catalog")
def catalog():
    redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp

    query = request.args.get("q", "").strip().lower()
    if query:
        results = [b for b in books
                   if query in b["title"].lower() or query in b["author"].lower()]
    else:
        results = books

    return render_template("catalog.html", books=results, query=query)


# ----------------------------------------------------------------------
# ROUTES: MEMBER DASHBOARD
# ----------------------------------------------------------------------

@app.route("/dashboard")
def dashboard():
    redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp
    if is_admin():
        return redirect(url_for("admin_dashboard"))

    username = session["username"]
    my_records = get_member_records(username)

    enriched = []
    total_fine = 0
    for r in my_records:
        book = find_book(r["book_id"])
        overdue = is_overdue(r)
        fine = r["fine"] if r["return_date"] else (
            calculate_fine(r["due_date"], datetime.now().strftime("%Y-%m-%d")) if overdue else 0
        )
        if r["return_date"] is None:
            total_fine += fine
        enriched.append({
            **r,
            "title": book["title"] if book else "Unknown",
            "author": book["author"] if book else "",
            "overdue": overdue,
            "current_fine": fine,
        })

    return render_template("dashboard.html", records=enriched, total_fine=total_fine,
                            member=members[username])


@app.route("/profile", methods=["GET", "POST"])
def profile():
    redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp
    if is_admin():
        return redirect(url_for("admin_dashboard"))

    username = session["username"]
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        if name:
            members[username]["name"] = name
        if email:
            members[username]["email"] = email
        if password:
            members[username]["password"] = password

        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile"))

    return render_template("profile.html", member=members[username], username=username)


# ----------------------------------------------------------------------
# ROUTES: ADMIN DASHBOARD
# ----------------------------------------------------------------------

@app.route("/admin/dashboard")
def admin_dashboard():
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp

    total_books = len(books)
    total_members = len(members)
    currently_issued = [r for r in issued_records if r["return_date"] is None]
    overdue_count = sum(1 for r in currently_issued if is_overdue(r))

    return render_template("admin_dashboard.html",
                            total_books=total_books,
                            total_members=total_members,
                            issued_count=len(currently_issued),
                            overdue_count=overdue_count)


# ----------------------------------------------------------------------
# ROUTES: ADMIN — BOOK CRUD
# ----------------------------------------------------------------------

@app.route("/admin/books/add", methods=["GET", "POST"])
def add_book():
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp 

    global next_book_id
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        category = request.form.get("category", "").strip()
        total_copies = request.form.get("total_copies", "0").strip()

        if not title or not author or not total_copies.isdigit() or int(total_copies) < 1:
            flash("Please fill all fields correctly.", "error")
            return redirect(url_for("add_book"))

        total_copies = int(total_copies)
        books.append({
            "id": next_book_id,
            "title": title,
            "author": author,
            "category": category or "General",
            "total_copies": total_copies,
            "available_copies": total_copies,
        })
        next_book_id += 1
        flash(f'Book "{title}" added successfully.', "success")
        return redirect(url_for("catalog"))

    return render_template("book_form.html", book=None, action="Add")


@app.route("/admin/books/edit/<int:book_id>", methods=["GET", "POST"])
def edit_book(book_id):
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp

    book = find_book(book_id)
    if not book:
        flash("Book not found.", "error")
        return redirect(url_for("catalog"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        category = request.form.get("category", "").strip()
        total_copies = request.form.get("total_copies", "0").strip()

        if not title or not author or not total_copies.isdigit() or int(total_copies) < 0:
            flash("Please fill all fields correctly.", "error")
            return redirect(url_for("edit_book", book_id=book_id))

        old_total = book["total_copies"]
        new_total = int(total_copies)
        issued_out = old_total - book["available_copies"]

        book["title"] = title
        book["author"] = author
        book["category"] = category or "General"
        book["total_copies"] = new_total
        book["available_copies"] = max(new_total - issued_out, 0)

        flash(f'Book "{title}" updated successfully.', "success")
        return redirect(url_for("catalog"))

    return render_template("book_form.html", book=book, action="Edit")


@app.route("/admin/books/delete/<int:book_id>")
def delete_book(book_id):
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp

    global books
    book = find_book(book_id)
    if book:
        books = [b for b in books if b["id"] != book_id]
        flash(f'Book "{book["title"]}" removed.', "success")
    else:
        flash("Book not found.", "error")

    return redirect(url_for("catalog"))


# ----------------------------------------------------------------------
# ROUTES: ADMIN — ISSUE / RETURN
# ----------------------------------------------------------------------

@app.route("/admin/issue", methods=["GET", "POST"])
def issue_book():
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp

    global next_record_id
    if request.method == "POST":
        username = request.form.get("username")
        book_id = request.form.get("book_id")

        if not username or not book_id:
            flash("Select both a member and a book.", "error")
            return redirect(url_for("issue_book"))

        book_id = int(book_id)
        book = find_book(book_id)

        if username not in members:
            flash("Selected member does not exist.", "error")
            return redirect(url_for("issue_book"))
        if not book or book["available_copies"] < 1:
            flash("Selected book is not available.", "error")
            return redirect(url_for("issue_book"))

        issue_date = datetime.now()
        due_date = issue_date + timedelta(days=LOAN_PERIOD_DAYS)

        issued_records.append({
            "record_id": next_record_id,
            "book_id": book_id,
            "username": username,
            "issue_date": issue_date.strftime("%Y-%m-%d"),
            "due_date": due_date.strftime("%Y-%m-%d"),
            "return_date": None,
            "fine": 0,
        })
        next_record_id += 1
        book["available_copies"] -= 1

        flash(f'"{book["title"]}" issued to {members[username]["name"]}. Due {due_date.strftime("%Y-%m-%d")}.',
              "success")
        return redirect(url_for("admin_dashboard"))

    available_books = [b for b in books if b["available_copies"] > 0]
    return render_template("issue_book.html", members=members, books=available_books)


@app.route("/admin/return/<int:record_id>")
def return_book(record_id):
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp

    record = next((r for r in issued_records if r["record_id"] == record_id), None)
    if not record:
        flash("Issue record not found.", "error")
        return redirect(url_for("view_issued"))

    if record["return_date"] is not None:
        flash("This book was already returned.", "error")
        return redirect(url_for("view_issued"))

    return_date = datetime.now().strftime("%Y-%m-%d")
    fine = calculate_fine(record["due_date"], return_date)

    record["return_date"] = return_date
    record["fine"] = fine

    book = find_book(record["book_id"])
    if book:
        book["available_copies"] += 1

    if fine > 0:
        flash(f"Book returned late. Fine of Rs. {fine} recorded.", "error")
    else:
        flash("Book returned on time. No fine.", "success")

    return redirect(url_for("view_issued"))


@app.route("/admin/issued")
def view_issued():
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp

    enriched = []
    for r in issued_records:
        book = find_book(r["book_id"])
        member = members.get(r["username"], {"name": "Unknown"})
        enriched.append({
            **r,
            "title": book["title"] if book else "Deleted book",
            "member_name": member["name"],
            "overdue": is_overdue(r),
        })
    enriched.sort(key=lambda r: r["return_date"] is not None)
    return render_template("view_issued.html", records=enriched)


@app.route("/admin/members")
def view_members():
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp
    return render_template("view_members.html", members=members)


if __name__ == "__main__":
    app.run(debug=True)