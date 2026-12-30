import json
import os

import mysql.connector
from mysql.connector import IntegrityError
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FOOD_FILE = os.path.join(BASE_DIR, "seed", "foods.json")

# AWS RDS MySQL connection settings.
# Set these environment variables on your EC2 instance before starting Flask.
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", ""),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "admin"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "foodie_cloud"),
    "connection_timeout": 10,
}


def get_db():
    """Return a connection to the AWS RDS MySQL database."""
    if not DB_CONFIG["host"]:
        raise RuntimeError("DB_HOST is not set. Add your AWS RDS endpoint first.")
    if not DB_CONFIG["password"]:
        raise RuntimeError("DB_PASSWORD is not set. Add your RDS master password.")
    return mysql.connector.connect(**DB_CONFIG)


def load_foods():
    if not os.path.isfile(FOOD_FILE):
        raise FileNotFoundError(f"Food data file not found: {FOOD_FILE}")
    with open(FOOD_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


@app.route("/")
def home():
    return render_template("index.html", foods=load_foods())


@app.route("/menu")
def menu():
    all_foods = load_foods()
    foods = all_foods
    search = request.args.get("search", "").strip().lower()
    category = request.args.get("category", "").strip()

    if search:
        foods = [food for food in foods if search in food.get("name", "").lower()]
    if category:
        foods = [food for food in foods if food.get("category") == category]

    categories = sorted({
        food.get("category", "")
        for food in all_foods
        if food.get("category")
    })
    return render_template("menu.html", foods=foods, categories=categories)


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

        conn = None
        cursor = None
        try:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, generate_password_hash(password)),
            )
            conn.commit()
            flash("Registration successful! Please login.")
        except IntegrityError:
            flash("Email already registered.")
        except mysql.connector.Error:
            app.logger.exception("Registration failed")
            flash("Registration failed. Please try again.")
        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = None
        cursor = None
        user = None
        try:
            conn = get_db()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cursor.fetchone()
        except mysql.connector.Error:
            app.logger.exception("Login database query failed")
            flash("Unable to login right now. Please try again.")
            return render_template("login.html")
        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = user.get("role", "customer")
            flash("Login successful!")
            return redirect(url_for("home"))
        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/add_to_cart/<int:food_id>", methods=["POST"])
def add_to_cart(food_id):
    if "user_id" not in session:
        flash("Please login to add items to cart.")
        return redirect(url_for("login"))

    food = next(
        (item for item in load_foods() if int(item["id"]) == food_id),
        None,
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
            cart_items.append({"food": food, "quantity": quantity, "subtotal": subtotal})
            total += subtotal
    return render_template("cart.html", cart_items=cart_items, total=total)


@app.route("/remove_from_cart/<int:food_id>", methods=["POST"])
def remove_from_cart(food_id):
    cart_data = session.get("cart", {})
    cart_data.pop(str(food_id), None)
    session["cart"] = cart_data
    session.modified = True
    flash("Item removed from cart.")
    return redirect(url_for("cart"))


@app.route("/increase_quantity/<int:food_id>", methods=["POST"])
def increase_quantity(food_id):
    cart_data = session.get("cart", {})
    food_key = str(food_id)
    if food_key in cart_data:
        cart_data[food_key] = int(cart_data[food_key]) + 1
    session["cart"] = cart_data
    session.modified = True
    return redirect(url_for("cart"))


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
            cart_items.append({"food": food, "quantity": quantity, "subtotal": subtotal})
            total += subtotal

    if not cart_items:
        flash("Your cart is empty.")
        return redirect(url_for("menu"))
    return render_template("checkout.html", cart_items=cart_items, total=total)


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
                "subtotal": subtotal,
            })
            total += subtotal

    if not order_items:
        flash("Your cart is empty.")
        return redirect(url_for("menu"))

    conn = None
    cursor = None
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO orders
               (user_id, customer_name, phone, address, payment_method, items, total)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                session["user_id"], customer_name, phone, address,
                payment_method, json.dumps(order_items), total,
            ),
        )
        order_id = cursor.lastrowid
        conn.commit()
    except mysql.connector.Error:
        if conn and conn.is_connected():
            conn.rollback()
        app.logger.exception("Unable to save order to RDS")
        flash("Unable to place your order. Please try again.")
        return redirect(url_for("checkout"))
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

    session["cart"] = {}
    session.modified = True
    return redirect(url_for("order_success", order_id=order_id))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("home"))


@app.route("/order_success/<int:order_id>", methods=["GET"])
def order_success(order_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = None
    cursor = None
    order = None
    try:
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM orders WHERE id = %s AND user_id = %s",
            (order_id, session["user_id"]),
        )
        order = cursor.fetchone()
    except mysql.connector.Error:
        app.logger.exception("Unable to retrieve order")
        flash("Unable to retrieve your order right now.")
        return redirect(url_for("home"))
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

    if order is None:
        flash("Order not found.")
        return redirect(url_for("home"))
    return render_template("order_success.html", order=order)


if __name__ == "__main__":
    # Keep debug=False on the public EC2 server.
    app.run(host="0.0.0.0", port=5001, debug=False)
