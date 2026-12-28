import json
import os
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "foodie_cloud_secret_key_2026")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FOOD_FILE = os.path.join(BASE_DIR, "seed", "foods.json")
DB_FILE = os.path.join(BASE_DIR, "foodie.db")


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLES
def init_db():
    conn = get_db()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer'
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                items TEXT NOT NULL,
                total REAL NOT NULL,
                status TEXT DEFAULT 'Pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Add role to an existing users table if it does not already exist.
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "role" not in columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'
            """)

        conn.commit()
    finally:
        conn.close()


# Initialize database tables once.
init_db()


# LOAD FOOD DATA
def load_foods():
    if not os.path.isfile(FOOD_FILE):
        raise FileNotFoundError(f"Food data file not found: {FOOD_FILE}")
    with open(FOOD_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


# HOME PAGE
@app.route("/")
def home():
    return render_template("index.html", foods=load_foods())


# FOOD MENU
@app.route("/menu")
def menu():
    all_foods = load_foods()
    foods = all_foods

    search = request.args.get("search", "").strip().lower()
    category = request.args.get("category", "").strip()

    if search:
        foods = [
            food for food in foods
            if search in food.get("name", "").lower()
        ]

    if category:
        foods = [
            food for food in foods
            if food.get("category") == category
        ]

    categories = sorted({
        food.get("category", "")
        for food in all_foods
        if food.get("category")
    })

    return render_template("menu.html", foods=foods, categories=categories)


# REGISTER PAGE
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful! Please login.")
        except sqlite3.IntegrityError:
            flash("Email already registered.")
        finally:
            conn.close()

        return redirect(url_for("login"))

    return render_template("register.html")


# LOGIN PAGE
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()
        try:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()
        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]
            flash("Login successful!")
            return redirect(url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")


# ADD TO CART
@app.route("/add_to_cart/<int:food_id>", methods=["POST"])
def add_to_cart(food_id):
    if "user_id" not in session:
        flash("Please login to add items to cart.")
        return redirect(url_for("login"))

    food = next(
        (item for item in load_foods() if int(item["id"]) == food_id),
        None
    )
    if food is None:
        flash("Food item not found.")
        return redirect(url_for("menu"))

    cart_data = session.get("cart", {})
    food_key = str(food_id)
    cart_data[food_key] = int(cart_data.get(food_key, 0)) + 1
    session["cart"] = cart_data
    session.modified = True

    flash(food["name"] + " added to cart!")
    return redirect(url_for("cart"))


# CART PAGE
@app.route("/cart")
def cart():
    if "user_id" not in session:
        flash("Please login to view your cart.")
        return redirect(url_for("login"))

    cart_data = session.get("cart", {})
    cart_items = []
    total = 0.0

    for food in load_foods():
        food_id = str(food["id"])
        if food_id in cart_data:
            quantity = int(cart_data[food_id])
            subtotal = float(food["price"]) * quantity
            cart_items.append({
                "food": food,
                "quantity": quantity,
                "subtotal": subtotal
            })
            total += subtotal

    return render_template("cart.html", cart_items=cart_items, total=total)


# REMOVE ITEM FROM CART
@app.route("/remove_from_cart/<int:food_id>", methods=["POST"])
def remove_from_cart(food_id):
    cart_data = session.get("cart", {})
    cart_data.pop(str(food_id), None)
    session["cart"] = cart_data
    session.modified = True
    flash("Item removed from cart.")
    return redirect(url_for("cart"))


# INCREASE CART QUANTITY
@app.route("/increase_quantity/<int:food_id>", methods=["POST"])
def increase_quantity(food_id):
    cart_data = session.get("cart", {})
    food_key = str(food_id)
    if food_key in cart_data:
        cart_data[food_key] = int(cart_data[food_key]) + 1
    session["cart"] = cart_data
    session.modified = True
    return redirect(url_for("cart"))


# DECREASE CART QUANTITY
@app.route("/decrease_quantity/<int:food_id>", methods=["POST"])
def decrease_quantity(food_id):
    cart_data = session.get("cart", {})
    food_key = str(food_id)
    if food_key in cart_data:
        cart_data[food_key] = int(cart_data[food_key]) - 1
        if cart_data[food_key] <= 0:
            cart_data.pop(food_key)
    session["cart"] = cart_data
    session.modified = True
    return redirect(url_for("cart"))


# CHECKOUT PAGE
@app.route("/checkout")
def checkout():
    if "user_id" not in session:
        flash("Please login to continue.")
        return redirect(url_for("login"))

    cart_data = session.get("cart", {})
    cart_items = []
    total = 0.0

    for food in load_foods():
        food_id = str(food["id"])
        if food_id in cart_data:
            quantity = int(cart_data[food_id])
            subtotal = float(food["price"]) * quantity
            cart_items.append({
                "food": food,
                "quantity": quantity,
                "subtotal": subtotal
            })
            total += subtotal

    if not cart_items:
        flash("Your cart is empty.")
        return redirect(url_for("menu"))

    return render_template(
        "checkout.html",
        cart_items=cart_items,
        total=total
    )


# PLACE ORDER
@app.route("/place_order", methods=["POST"])
def place_order():
    if "user_id" not in session:
        flash("Please login to place an order.")
        return redirect(url_for("login"))

    customer_name = request.form.get("customer_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    payment_method = request.form.get("payment_method", "")

    if not customer_name or not phone or not address:
        flash("Please fill all required fields.")
        return redirect(url_for("checkout"))

    if not phone.isdigit() or len(phone) != 10:
        flash("Enter a valid 10-digit mobile number.")
        return redirect(url_for("checkout"))

    if payment_method != "Cash on Delivery":
        flash("Invalid payment method.")
        return redirect(url_for("checkout"))

    cart_data = session.get("cart", {})
    order_items = []
    total = 0.0

    for food in load_foods():
        food_id = str(food["id"])
        if food_id in cart_data:
            quantity = int(cart_data[food_id])
            price = float(food["price"])
            subtotal = price * quantity
            order_items.append({
                "food_id": food_id,
                "name": food["name"],
                "price": price,
                "quantity": quantity,
                "subtotal": subtotal
            })
            total += subtotal

    if not order_items:
        flash("Your cart is empty.")
        return redirect(url_for("menu"))

    conn = get_db()
    try:
        cursor = conn.execute(
            """
            INSERT INTO orders
                (user_id, customer_name, phone, address,
                 payment_method, items, total)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                customer_name,
                phone,
                address,
                payment_method,
                json.dumps(order_items),
                total
            )
        )
        order_id = cursor.lastrowid
        conn.commit()
    except Exception:
        conn.rollback()
        app.logger.exception("Unable to save order")
        flash("Unable to place your order. Please try again.")
        return redirect(url_for("checkout"))
    finally:
        conn.close()

    session["cart"] = {}
    session.modified = True
    return redirect(url_for("order_success", order_id=order_id))


# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("home"))


# ORDER SUCCESS PAGE
@app.route("/order_success/<int:order_id>", methods=["GET"])
def order_success(order_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    try:
        order = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?",
            (order_id, session["user_id"])
        ).fetchone()
    finally:
        conn.close()

    if order is None:
        flash("Order not found.")
        return redirect(url_for("home"))

    return render_template("order_success.html", order=order)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
