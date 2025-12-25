from flask import Flask, render_template, request, redirect, url_for, session
import pymysql
import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "supersecretkey"

# ---------- FILE UPLOAD ----------
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------- DATABASE SCHEMA SETUP ----------
def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Products Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            category VARCHAR(100),
            price DECIMAL(10, 2),
            image VARCHAR(255),
            description TEXT
        )
    """)

    # Users Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS shopifyregister (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255),
            email VARCHAR(255) UNIQUE,
            phone VARCHAR(20),
            password VARCHAR(255)
        )
    """)

    # Cart Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT,
            product_name VARCHAR(255),
            price DECIMAL(10, 2),
            image VARCHAR(255),
            quantity INT DEFAULT 1
        )
    """)

    # Orders Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT,
            product_name VARCHAR(255),
            customer_name VARCHAR(255),
            address TEXT,
            payment_type VARCHAR(50),
            price DECIMAL(10, 2),
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Contact Messages Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS contact_messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255),
            email VARCHAR(255),
            message TEXT,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Check for legacy schema (description column)
    try:
        cur.execute("SHOW COLUMNS FROM products LIKE 'description'")
        if not cur.fetchone():
            cur.execute("ALTER TABLE products ADD COLUMN description TEXT AFTER image")
    except:
        pass

    conn.commit()
    cur.close()
    conn.close()

# Run schema check

# ---------- DB CONNECTION ----------
def get_db_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='',
        database='buy_cart',   # ✅ FIXED
        cursorclass=pymysql.cursors.DictCursor
    )

# ---------- HOME ----------
@app.route('/')
def home():
    return render_template("ecom.html")

# ---------- CONTACT ----------
@app.route('/contact_message', methods=['POST'])
def contact():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO contact_messages (name, email, message) VALUES (%s,%s,%s)",
        (request.form['name'], request.form['email'], request.form['message'])
    )
    conn.commit()
    cur.close()
    conn.close()
    return render_template('success.html', title="Message Sent!", message="Thank you for reaching out. We will get back to you soon.")

# ---------- LOGIN PAGE ----------
@app.route('/log_in')
def log_in():
    return render_template('login.html')

# ---------- REGISTER ----------
@app.route('/register', methods=['POST'])
def register():
    name = request.form['name']
    email = request.form['email']
    phone = request.form['phone']
    password = generate_password_hash(request.form['password'])

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO shopifyregister (name,email,phone,password) VALUES (%s,%s,%s,%s)",
        (name, email, phone, password)
    )
    conn.commit()
    cur.close()
    conn.close()
    return redirect('/log_in')

# ---------- LOGIN LOGIC ----------
@app.route('/login_check', methods=['POST'])
def login_check():
    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM shopifyregister WHERE email=%s", (email,))
    user = cur.fetchone()
    cur.close()
    conn.close()

    if user and check_password_hash(user['password'], password):
        session['user_id'] = user['id']
        session['user_name'] = user['name']
        return redirect('/next_page')
    else:
        return "Login Failed"

# ---------- LOGOUT ----------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ---------- ADMIN ----------
@app.route('/admin')
def admin():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Fetch stats
    cur.execute("SELECT COUNT(*) as total FROM products")
    total_products = cur.fetchone()['total']
    
    cur.execute("SELECT COUNT(DISTINCT category) as total FROM products")
    total_categories = cur.fetchone()['total']
    
    cur.execute("SELECT COUNT(*) as total FROM orders")
    total_orders = cur.fetchone()['total']
    
    cur.execute("SELECT * FROM products ORDER BY id DESC")
    products = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('admin.html', 
                          total_products=total_products, 
                          total_categories=total_categories, 
                          total_orders=total_orders,
                          products=products)

# ---------- DELETE PRODUCT ----------
@app.route('/delete_product/<int:pid>')
def delete_product(pid):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get image name to delete file
    cur.execute("SELECT image FROM products WHERE id=%s", (pid,))
    product = cur.fetchone()
    
    if product:
        img_path = os.path.join(app.config['UPLOAD_FOLDER'], product['image'])
        if os.path.exists(img_path):
            os.remove(img_path)
            
        cur.execute("DELETE FROM products WHERE id=%s", (pid,))
        conn.commit()
    
    cur.close()
    conn.close()
    return redirect('/admin')

# ---------- ADD PRODUCT ----------
@app.route('/add_product', methods=['POST'])
def add_product():
    image = request.files['image']
    filename = secure_filename(image.filename)
    image.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO products (name,category,price,image,description) VALUES (%s,%s,%s,%s,%s)",
        (
            request.form['name'],
            request.form['category'].lower(),
            request.form['price'],
            filename,
            request.form['description']
        )
    )
    conn.commit()
    cur.close()
    conn.close()
    return redirect('/admin')

# ---------- PRODUCTS ----------
@app.route('/next_page')
def next_page():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products")
    products = cur.fetchall()
    cur.close()
    conn.close()

    categories = {
        "fashion": [], "beauty": [], "electronics": [], "home": [],
        "appliances": [], "grocery": [], "sports": [], "toys": [],
        "automotive": [], "books": []
    }

    for p in products:
        if p['category'] in categories:
            categories[p['category']].append(p)

    return render_template('nextpage.html', categories=categories)

# ---------- SEARCH ----------
@app.route('/search')
def search():
    query = request.args.get('q', '')
    conn = get_db_connection()
    cur = conn.cursor()
    # Search in name, category and description
    search_query = f"%{query}%"
    cur.execute(
        "SELECT * FROM products WHERE name LIKE %s OR category LIKE %s OR description LIKE %s",
        (search_query, search_query, search_query)
    )
    products = cur.fetchall()
    cur.close()
    conn.close()

    # Re-use nextpage structure but for search results
    return render_template('nextpage.html', products=products, search_query=query)

# ---------- PRODUCT VIEW ----------
@app.route('/product/<int:pid>')
def product(pid):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE id=%s", (pid,))
    product = cur.fetchone()
    cur.close()
    conn.close()
    return render_template('product.html', product=product)

# ---------- ADD TO CART ----------
@app.route('/add_to_cart/<int:pid>')
def add_to_cart(pid):
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM products WHERE id=%s", (pid,))
    product = cur.fetchone()

    cur.execute("SELECT * FROM cart WHERE product_id=%s", (pid,))
    cart_item = cur.fetchone()

    if cart_item:
        cur.execute(
            "UPDATE cart SET quantity=quantity+1 WHERE product_id=%s",
            (pid,)
        )
    else:
        cur.execute(
            "INSERT INTO cart (product_id,product_name,price,image,quantity) VALUES (%s,%s,%s,%s,1)",
            (pid, product['name'], product['price'], product['image'])
        )

    conn.commit()
    cur.close()
    conn.close()
    return redirect('/cart')

# ---------- REMOVE FROM CART ----------
@app.route('/remove_from_cart/<int:cid>')
def remove_from_cart(cid):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM cart WHERE id=%s", (cid,))
    conn.commit()
    cur.close()
    conn.close()
    return redirect('/cart')

# ---------- UPDATE CART QTY ----------
@app.route('/update_cart/<int:cid>/<int:change>')
def update_cart(cid, change):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE cart SET quantity = quantity + %s WHERE id=%s", (change, cid))
    # Delete if quantity becomes 0 or less
    cur.execute("DELETE FROM cart WHERE id=%s AND quantity <= 0", (cid,))
    conn.commit()
    cur.close()
    conn.close()
    return redirect('/cart')

# ---------- VIEW CART ----------
@app.route('/cart')
def cart():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM cart")
    items = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('cart.html', items=items)

# ---------- CHECKOUT FORM ----------
@app.route('/checkout/<int:pid>')
def checkout_form(pid):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE id=%s", (pid,))
    product = cur.fetchone()
    cur.close()
    conn.close()
    return render_template('buypage.html', product=product)

# ---------- PLACE ORDER ----------
@app.route('/place_order', methods=['POST'])
def place_order():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO orders (product_id,product_name,customer_name,address,payment_type,price) VALUES (%s,%s,%s,%s,%s,%s)",
        (
            request.form['product_id'],
            request.form['product_name'],
            request.form['name'],
            request.form['address'],
            request.form['payment_type'],
            request.form['price']
        )
    )
    conn.commit()
    cur.close()
    conn.close()
    return render_template('success.html', title="Order Confirmed!", message="Your order has been placed successfully. You can track your package in your profile.")

# ---------- ERROR HANDLERS ----------
@app.errorhandler(404)
def page_not_found(e):
    return render_template('success.html', title="404 - Not Found", message="Oops! The page you are looking for doesn't exist."), 404

# ---------- RUN ----------
if __name__ == '__main__':
    init_db()  # Initialize database tables
    app.run(debug=True)
