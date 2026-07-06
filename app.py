from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = 'dev-secret-key-change-this-in-production'
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'database.db')

TITLE_OPTIONS = [
    "Bug Fix",
    "Feature Development",
    "Testing & QA",
    "Documentation",
    "Code Review",
    "Meeting",
    "Design",
    "Research",
    "Deployment",
    "Other",
]

COMPLETED_OPTIONS = ["Pending", "In Progress", "Completed"]


def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_name TEXT NOT NULL,
            title TEXT NOT NULL,
            completed TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    conn.commit()
    conn.close()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please sign in to continue.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('tasks'))
    return redirect(url_for('register'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('tasks'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not email or not password or not confirm_password:
            flash('All fields are required.', 'error')
            return render_template('register.html', username=username, email=email)

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('register.html', username=username, email=email)

        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('register.html', username=username, email=email)

        conn = get_db()
        try:
            conn.execute(
                'INSERT INTO users (username, email, password) VALUES (?, ?, ?)',
                (username, email, generate_password_hash(password))
            )
            conn.commit()
        except sqlite3.IntegrityError:
            flash('Username or email already exists.', 'error')
            conn.close()
            return render_template('register.html', username=username, email=email)
        conn.close()

        flash('Registration successful! Please sign in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('tasks'))

    if request.method == 'POST':
        identifier = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        conn = get_db()
        user = conn.execute(
            'SELECT * FROM users WHERE username = ? OR email = ?',
            (identifier, identifier.lower())
        ).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('tasks'))

        flash('Invalid username/email or password.', 'error')
        return render_template('login.html', username=identifier)

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been signed out.', 'success')
    return redirect(url_for('login'))


@app.route('/tasks', methods=['GET', 'POST'])
@login_required
def tasks():
    conn = get_db()

    if request.method == 'POST':
        employee_name = request.form.get('employee_name', '').strip()
        title = request.form.get('title', '')
        completed = request.form.get('completed', '')

        if employee_name and title in TITLE_OPTIONS and completed in COMPLETED_OPTIONS:
            conn.execute(
                'INSERT INTO tasks (employee_name, title, completed, user_id) VALUES (?, ?, ?, ?)',
                (employee_name, title, completed, session['user_id'])
            )
            conn.commit()
            flash('Task added successfully.', 'success')
        else:
            flash('Please fill out all fields correctly.', 'error')

    task_list = conn.execute(
        'SELECT * FROM tasks WHERE user_id = ? ORDER BY id DESC',
        (session['user_id'],)
    ).fetchall()
    conn.close()

    stats = {
        'total': len(task_list),
        'completed': sum(1 for t in task_list if t['completed'] == 'Completed'),
        'in_progress': sum(1 for t in task_list if t['completed'] == 'In Progress'),
        'pending': sum(1 for t in task_list if t['completed'] == 'Pending'),
    }

    return render_template(
        'tasks.html',
        tasks=task_list,
        username=session.get('username'),
        title_options=TITLE_OPTIONS,
        completed_options=COMPLETED_OPTIONS,
        stats=stats,
    )


@app.route('/update_status/<int:task_id>', methods=['POST'])
@login_required
def update_status(task_id):
    new_status = request.form.get('completed', '')
    if new_status in COMPLETED_OPTIONS:
        conn = get_db()
        conn.execute(
            'UPDATE tasks SET completed = ? WHERE id = ? AND user_id = ?',
            (new_status, task_id, session['user_id'])
        )
        conn.commit()
        conn.close()
    return redirect(url_for('tasks'))


@app.route('/delete_task/<int:task_id>')
@login_required
def delete_task(task_id):
    conn = get_db()
    conn.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?', (task_id, session['user_id']))
    conn.commit()
    conn.close()
    flash('Task deleted.', 'success')
    return redirect(url_for('tasks'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
