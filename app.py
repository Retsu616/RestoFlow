from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector
from mysql.connector import Error

# =====================================================================
# 1. НАЛАШТУВАННЯ ДОДАТКА ТА БАЗИ ДАНИХ
# =====================================================================

app = Flask(__name__)
app.secret_key = 'restoflow_emergency_secret_key'

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '1Art0M3mKo!hj', 
    'database': 'restoflow_db'
}

def create_db_connection():
    try:
        connection = mysql.connector.connect(**db_config)
        return connection
    except Error as e:
        print(f"Помилка підключення до бази: {e}")
        return None


# =====================================================================
# 2. ЗАГАЛЬНІ СТОРІНКИ ТА АВТОРИЗАЦІЯ
# =====================================================================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        input_username = request.form['username']
        input_phone = request.form['phone']
        input_password = request.form['password']
        
        conn = create_db_connection()
        if conn:
            try:
                cursor = conn.cursor()
                insert_query = "INSERT INTO users (username, phone, password_hash, role) VALUES (%s, %s, %s, 'client')"
                cursor.execute(insert_query, (input_username, input_phone, input_password))
                conn.commit()
                cursor.close()
                conn.close()
                return redirect(url_for('login'))
            except Error as e:
                print(f"Помилка реєстрації: {e}")
                return "<h3 style='text-align:center; color:red; margin-top:50px;'>Помилка: такий телефон вже зареєстровано!</h3>"
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        input_phone = request.form['phone']
        input_password = request.form['password']
        
        conn = create_db_connection()
        if conn:
            try:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT id, username, role FROM users WHERE phone = %s AND password_hash = %s", (input_phone, input_password))
                user = cursor.fetchone()
                cursor.close()
                conn.close()
                
                if user:
                    session['user_id'] = user['id']
                    session['username'] = user['username']
                    session['role'] = user['role']
                    return redirect(url_for('index'))
                else:
                    return "<h3 style='text-align:center; color:red; margin-top:50px;'>Невірний телефон або пароль!</h3>"
            except Error as e:
                print(f"Помилка авторизації: {e}")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))
    
    
@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = create_db_connection()
    bookings_data = []
    
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT b.id as booking_id, 
                       DATE_FORMAT(b.reservation_date, '%d.%m.%Y') as res_date, 
                       TIME_FORMAT(b.reservation_time, '%H:%i') as res_time, 
                       b.status, 
                       t.table_number, 
                       r.name as restaurant_name
                FROM bookings b
                JOIN restaurant_tables t ON b.table_id = t.id
                JOIN restaurants r ON t.restaurant_id = r.id
                WHERE b.user_id = %s
                ORDER BY b.reservation_date DESC, b.reservation_time DESC
            """, (session['user_id'],))
            bookings_data = cursor.fetchall()
        except Error as e:
            print(f"Помилка завантаження профілю: {e}")
        finally:
            cursor.close()
            conn.close()
            
       
    return render_template('profile.html', bookings=bookings_data)


# =====================================================================
# 3. ОСНОВНИЙ ПОТІК КЛІЄНТА
# =====================================================================

@app.route('/venues')
def venues():
    conn = create_db_connection()
    venues_data = []
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM restaurants")
        venues_data = cursor.fetchall()
        cursor.close()
        conn.close()
    return render_template('venues.html', venues=venues_data)

@app.route('/tables/<int:venue_id>')
def tables(venue_id):
    conn = create_db_connection()
    tables_data = []
    venue_name = ""
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT name FROM restaurants WHERE id = %s", (venue_id,))
        venue = cursor.fetchone()
        if venue: venue_name = venue['name']
            
        cursor.execute("SELECT id, table_number, capacity, current_status FROM restaurant_tables WHERE restaurant_id = %s ORDER BY table_number", (venue_id,))
        tables_data = cursor.fetchall()
        cursor.close()
        conn.close()
    return render_template('tables.html', tables=tables_data, venue_name=venue_name)

@app.route('/book/<int:table_id>', methods=['GET', 'POST'])
def book(table_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = create_db_connection()
    if not conn:
        return "Помилка підключення до бази даних."

    try:
        cursor = conn.cursor(dictionary=True)

        if request.method == 'POST':
            reservation_date = request.form.get('reservation_date')
            reservation_time = request.form.get('reservation_time')
            selected_items = request.form.getlist('menu_items') 
            user_id = session['user_id']


            cursor.execute("""
                INSERT INTO bookings (user_id, table_id, reservation_date, reservation_time, status)
                VALUES (%s, %s, %s, %s, 'active')
            """, (user_id, table_id, reservation_date, reservation_time))
            
            booking_id = cursor.lastrowid

            if selected_items:
                for item_id in selected_items:
                    cursor.execute("""
                        INSERT INTO booking_orders (booking_id, menu_item_id) 
                        VALUES (%s, %s)
                    """, (booking_id, item_id))

            
            
            conn.commit()
            return """
            <!DOCTYPE html>
            <html lang="uk">
            <head>
                <meta charset="UTF-8">
                <title>Успішне бронювання - RestoFlow</title>
                <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@300;400;500&family=Playfair+Display:ital,wght@0,500;0,700;1,500&display=swap" rel="stylesheet">
                <style>
                    body { background-color: #0b0c10; color: #d1d8e0; font-family: 'Montserrat', sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
                    .success-box { background: rgba(255,255,255,0.03); padding: 50px; border-radius: 12px; border-top: 5px solid #f1c40f; text-align: center; max-width: 550px; box-shadow: 0 10px 40px rgba(0,0,0,0.5); }
                    h1 { font-family: 'Playfair Display', serif; color: #f1c40f; margin-bottom: 20px; font-size: 2.5rem; }
                    p { font-size: 1.2rem; line-height: 1.6; margin-bottom: 40px; color: #a9b1bc; }
                    .btn-gold { display: inline-block; padding: 15px 40px; background-color: #f1c40f; color: #0b0c10; text-decoration: none; font-weight: 500; font-size: 1rem; border-radius: 4px; transition: all 0.3s ease; text-transform: uppercase; letter-spacing: 1px; }
                    .btn-gold:hover { background-color: #f39c12; transform: translateY(-2px); box-shadow: 0 5px 15px rgba(241, 196, 15, 0.4); }
                </style>
            </head>
            <body>
                <div class="success-box">
                    <h1>Ваш столик заброньовано!</h1>
                    <p>Замовлення успішно збережено в нашій системі. Адміністратор вже отримав інформацію. Чекаємо на вас!</p>
                    <a href="/venues" class="btn-gold">Повернутися до закладів</a>
                </div>
            </body>
            </html>
            """

        # === ОБРОБКА GET-ЗАПИТУ (Вивід на екран) ===
        
        cursor.execute("""
            SELECT t.table_number, t.capacity, r.name as restaurant_name 
            FROM restaurant_tables t
            JOIN restaurants r ON t.restaurant_id = r.id
            WHERE t.id = %s
        """, (table_id,))
        table_info = cursor.fetchone()

        cursor.execute("""
            SELECT DATE_FORMAT(reservation_date, '%d.%m.%Y') as reservation_date, 
                   TIME_FORMAT(reservation_time, '%H:%i') as reservation_time 
            FROM bookings 
            WHERE table_id = %s AND status != 'completed'
            ORDER BY reservation_date, reservation_time
        """, (table_id,))
        booked_times = cursor.fetchall()

        cursor.execute("SELECT * FROM menu_items WHERE category='mains'")
        mains = cursor.fetchall()

        cursor.execute("SELECT * FROM menu_items WHERE category='salads'")
        salads = cursor.fetchall()

        cursor.execute("SELECT * FROM menu_items WHERE category='appetizers'")
        appetizers = cursor.fetchall()

        cursor.execute("SELECT * FROM menu_items WHERE category='desserts'")
        desserts = cursor.fetchall()

        cursor.execute("SELECT * FROM menu_items WHERE category='drinks'")
        drinks = cursor.fetchall()

        cursor.execute("SELECT * FROM menu_items WHERE category='soups'")
        soups = cursor.fetchall()

    except Error as e:
        print(f"Помилка БД у бронюванні: {e}")
        return f"Сталася помилка БД: {e}"
    finally:
        cursor.close()
        conn.close()

    return render_template('book.html', 
                           table_id=table_id, 
                           table_info=table_info, 
                           booked_times=booked_times, 
                           mains=mains, 
                           salads=salads, 
                           appetizers=appetizers, 
                           desserts=desserts, 
                           drinks=drinks, 
                           soups=soups)


# =====================================================================
# 4. ЗВОРОТНИЙ ЗВ'ЯЗОК (ВІДГУКИ)
# =====================================================================

@app.route('/review', methods=['GET', 'POST'])
def review():
    if request.method == 'POST':
        phone = request.form.get('phone')
        rating = request.form.get('rating')
        comment = request.form.get('comment')
        
        conn = create_db_connection()
        if conn:
            try:
                cursor = conn.cursor(dictionary=True)
                
                cursor.execute("SELECT * FROM users WHERE phone = %s", (phone,))
                user = cursor.fetchone()
                
                if not user:
                    return "<h2 style='text-align:center; color:white; margin-top:50px;'>Відгуки можуть залишати тільки зареєстровані клієнти!</h2><div style='text-align:center;'><a href='/review' style='color:gold; font-size:20px;'>Спробувати ще раз</a></div>"
                
                client_name = user.get('username') or 'Клієнт'
                
                cursor.execute("INSERT INTO reviews (phone, client_name, rating, comment) VALUES (%s, %s, %s, %s)", (phone, client_name, rating, comment))
                conn.commit()
                return redirect(url_for('reviews_list'))
            except Error as e:
                print(f"Помилка БД: {e}")
            finally:
                cursor.close()
                conn.close()
                
    return render_template('review.html')

@app.route('/reviews_list')
def reviews_list():
    conn = create_db_connection()
    reviews_data = []
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT client_name, rating, comment, DATE_FORMAT(created_at, '%d.%m.%Y %H:%i') as date FROM reviews ORDER BY id DESC")
            reviews_data = cursor.fetchall()
        except Error as e:
            print(f"Помилка БД: {e}")
        finally:
            cursor.close()
            conn.close()
            
    return render_template('reviews_list.html', reviews=reviews_data)


# =====================================================================
# 5. ПАНЕЛЬ АДМІНІСТРАТОРА
# =====================================================================

@app.route('/admin')
def admin_panel():
    if session.get('role') != 'admin':
        return "<h2 style='text-align:center; color:red; margin-top:50px;'>Доступ заборонено!</h2>"
        
    conn = create_db_connection()
    bookings_data, users_data = [], []
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM admin_dashboard_view")
            bookings_data = cursor.fetchall()
            
            cursor.execute("SELECT id, username, phone, role, created_at FROM users ORDER BY created_at DESC")
            users_data = cursor.fetchall()
        except Error as e:
            print(f"Помилка адмінки: {e}")
        finally:
            cursor.close()
            conn.close()
            
    return render_template('admin.html', bookings=bookings_data, users=users_data)

@app.route('/admin/complete/<int:booking_id>', methods=['POST'])
def admin_complete(booking_id):
    if session.get('role') != 'admin': return "Access Denied", 403
    conn = create_db_connection()
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT table_id FROM bookings WHERE id = %s", (booking_id,))
            booking = cursor.fetchone()
            if booking:
                cursor.execute("UPDATE bookings SET status = 'completed' WHERE id = %s", (booking_id,))
                cursor.execute("UPDATE restaurant_tables SET current_status = 'available' WHERE id = %s", (booking['table_id'],))
                conn.commit()
        finally:
            cursor.close()
            conn.close()
    return redirect(url_for('admin_panel'))


# =====================================================================
# 6. ЗАПУСК ПРОЄКТУ
# =====================================================================

if __name__ == '__main__':
    print("Запуск сервера RestoFlow...")
    app.run(debug=True)