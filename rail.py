from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3


app = Flask(__name__)
app.secret_key = "railway_secret"

def get_db_connection():
    conn = sqlite3.connect('railway.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DROP TABLE IF EXISTS users")
    cursor.execute("DROP TABLE IF EXISTS trains")
    cursor.execute("DROP TABLE IF EXISTS bookings")
    cursor.execute("DROP TABLE IF EXISTS feedback")

    cursor.execute('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            full_name TEXT,
            age INTEGER,
            email TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE trains (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            source TEXT,
            destination TEXT,
            departure_time TEXT,
            travel_date TEXT,
            available_seats INTEGER,
            route TEXT,
            food_available TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            train_id INTEGER,
            passenger_name TEXT,
            age INTEGER,
            email TEXT,
            travel_date TEXT,
            booking_date TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(train_id) REFERENCES trains(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    sample_trains = [
        ("Malnad Express", "BASAVANI", "TIRTHAHALLI", "08:00 AM", "2025-04-10", 50, "Basavani → Tirthahalli", "yes"),
        ("Shivamogga Connector", "TIRTHAHALLI", "SHIVAMOGGA", "09:30 AM", "2025-04-10", 45, "Tirthahalli → Shivamogga", "yes"),
        ("Green Valley Link", "SHIVAMOGGA", "KOPPA", "11:00 AM", "2025-04-10", 40, "Shivamogga → Koppa", "yes"),
        ("Western Ghat Special", "KOPPA", "SAKLESHPURA", "01:00 PM", "2025-04-10", 35, "Koppa → Sakleshpur", "yes"),
        ("Coffee Curve Express", "SAKLESHPURA", "MUDIGERE", "02:30 PM", "2025-04-10", 30, "Sakleshpur → Mudigere", "yes"),
        ("Hillside Passenger", "MUDIGERE", "HASANA", "04:00 PM", "2025-04-10", 25, "Mudigere → Hasana", "yes")
    ]

    cursor.executemany('''
        INSERT INTO trains 
        (name, source, destination, departure_time, travel_date, available_seats, route, food_available)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', sample_trains)

    conn.commit()
    conn.close()

@app.route('/')
def home():
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # Hash the password before storing it
        hashed_password = generate_password_hash(request.form['password'])

        data = {
            "username": request.form['username'],
            "password": hashed_password,
            "full_name": request.form['full_name'],
            "age": request.form['age'],
            "email": request.form['email']
        }
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password, full_name, age, email) VALUES (?, ?, ?, ?, ?)",
                           (data['username'], data['password'], data['full_name'], data['age'], data['email']))
            conn.commit()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return "Username already exists"
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):  # Check hashed password
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        return "Invalid credentials"
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/search', methods=['GET', 'POST'])
def search_trains():
    trains = None
    if request.method == 'POST':
        source = request.form['source']
        destination = request.form['destination']
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM trains WHERE source = ? AND destination = ?", (source, destination))
        trains = cur.fetchall()
        conn.close()
    return render_template('search.html', trains=trains)

@app.route('/book/<int:train_id>', methods=['GET', 'POST'])
def book(train_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM trains WHERE id = ?", (train_id,))
    train = cur.fetchone()
    conn.close()

    if train is None:
        return "Train not found", 404

    return render_template("book_ticket.html", train=train)

@app.route('/payment/<int:train_id>', methods=['POST'])
def payment(train_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    passenger_name = request.form['passenger_name']
    age = request.form['age']
    email = request.form['email']
    booking_date = datetime.now().strftime('%Y-%m-%d')

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM trains WHERE id = ?", (train_id,))
    train = cur.fetchone()

    if train and train['available_seats'] > 0:
        cur.execute('''
            INSERT INTO bookings (
                user_id, train_id, passenger_name, age, email, travel_date, booking_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            session['user_id'], train_id, passenger_name, age, email,
            train['travel_date'], booking_date
        ))

        cur.execute("UPDATE trains SET available_seats = available_seats - 1 WHERE id = ?", (train_id,))
        conn.commit()
        conn.close()
        return redirect(url_for('my_bookings'))

    conn.close()
    return "Booking failed. No seats available.", 400

@app.route('/my_bookings')
def my_bookings():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    con = get_db_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT b.id, t.id AS train_id, t.name, t.source, t.destination, t.departure_time, 
               b.passenger_name, b.age, b.booking_date
        FROM bookings b
        JOIN trains t ON b.train_id = t.id
        WHERE b.user_id = ?
    """, (session['user_id'],))
    bookings = cur.fetchall()

    con.close()
    return render_template('my_bookings.html', bookings=bookings)

@app.route('/cancel/<int:booking_id>', methods=['POST'])
def cancel_booking(booking_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM bookings WHERE id = ? AND user_id = ?", (booking_id, session['user_id']))
    booking = cur.fetchone()

    if booking:
        train_id = booking['train_id']
        cur.execute("UPDATE trains SET available_seats = available_seats + 1 WHERE id = ?", (train_id,))
        cur.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        conn.commit()

    conn.close()
    return redirect(url_for('my_bookings'))

@app.route('/feedback')
def feedback():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT message FROM feedback')
    feedbacks = cur.fetchall()
    conn.close()
    return render_template('feedback.html', feedbacks=feedbacks)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)
