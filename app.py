from flask import Flask, render_template, request, redirect, url_for, session, flash, g, abort
from functools import wraps
from pathlib import Path
from datetime import date
import sqlite3
import os
import secrets
import csv
import io
from flask import Response

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY') or secrets.token_hex(32)
app.config['DATABASE'] = str(Path(__file__).with_name('hw13.db'))


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return wrapper


@app.route('/')
def index():
    return redirect(url_for('dashboard' if session.get('logged_in') else 'login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form.get('username') == 'admin' and request.form.get('password') == 'password':
            session.clear()
            session['logged_in'] = True
            return redirect(url_for('dashboard'))
        flash('Incorrect username or password.', 'error')
        return redirect(url_for('login'))
    return render_template('login.html')


@app.post('/logout')
@login_required
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    students = db.execute("""SELECT students.*, COUNT(results.quiz_id) AS completed,
        AVG(results.score) AS average FROM students LEFT JOIN results
        ON students.id = results.student_id GROUP BY students.id ORDER BY students.id""").fetchall()
    quizzes = db.execute("""SELECT q.*, COUNT(r.student_id) AS completed, AVG(r.score) AS average
        FROM quizzes q LEFT JOIN results r ON q.id=r.quiz_id GROUP BY q.id ORDER BY q.quiz_date DESC, q.id""").fetchall()
    stats = db.execute('SELECT COUNT(*) AS graded, AVG(score) AS average FROM results').fetchone()
    distribution = db.execute("""SELECT SUM(score>=90) AS a, SUM(score BETWEEN 80 AND 89) AS b,
        SUM(score BETWEEN 70 AND 79) AS c, SUM(score BETWEEN 60 AND 69) AS d, SUM(score<60) AS f FROM results""").fetchone()
    possible = len(students)*len(quizzes)
    return render_template('dashboard.html', students=students, quizzes=quizzes, stats=stats,
                           distribution=distribution, completion=100*stats['graded']/possible if possible else 0)


@app.route('/student/add', methods=['GET', 'POST'])
@login_required
def add_student():
    if request.method == 'POST':
        first = request.form.get('first_name', '').strip()
        last = request.form.get('last_name', '').strip()
        try:
            if not first or not last:
                raise ValueError('Both names are required.')
            with get_db() as db:
                db.execute('INSERT INTO students (first_name, last_name) VALUES (?, ?)', (first, last))
            flash('Student added successfully.', 'success')
            return redirect(url_for('dashboard'))
        except (ValueError, sqlite3.Error) as error:
            flash(str(error), 'error')
    return render_template('add_student.html')


@app.route('/quiz/add', methods=['GET', 'POST'])
@login_required
def add_quiz():
    if request.method == 'POST':
        try:
            subject = request.form.get('subject', '').strip()
            questions = int(request.form.get('number_of_questions', ''))
            quiz_date = date.fromisoformat(request.form.get('quiz_date', '')).isoformat()
            if not subject or questions <= 0:
                raise ValueError('Enter a subject and a positive number of questions.')
            with get_db() as db:
                db.execute('INSERT INTO quizzes (subject, number_of_questions, quiz_date) VALUES (?, ?, ?)', (subject, questions, quiz_date))
            flash('Quiz added successfully.', 'success')
            return redirect(url_for('dashboard'))
        except (ValueError, sqlite3.Error, OverflowError):
            flash('Enter a valid subject, positive number of questions and date.', 'error')
    return render_template('add_quiz.html')


@app.route('/student/<int:id>')
@login_required
def student_results(id):
    db = get_db()
    student = db.execute('SELECT * FROM students WHERE id = ?', (id,)).fetchone()
    if student is None:
        abort(404)
    results = db.execute('SELECT quizzes.id AS quiz_id, subject, quiz_date, score FROM results JOIN quizzes ON results.quiz_id = quizzes.id WHERE student_id = ? ORDER BY quizzes.id', (id,)).fetchall()
    return render_template('student_results.html', student=student, results=results)


@app.route('/results/add', methods=['GET', 'POST'])
@login_required
def add_result():
    db = get_db()
    if request.method == 'POST':
        try:
            student_id = int(request.form.get('student_id', ''))
            quiz_id = int(request.form.get('quiz_id', ''))
            score = int(request.form.get('score', ''))
            if not 0 <= score <= 100:
                raise ValueError('Score must be between 0 and 100.')
            with db:
                db.execute('INSERT INTO results (student_id, quiz_id, score) VALUES (?, ?, ?)', (student_id, quiz_id, score))
            flash('Quiz result added successfully.', 'success')
            return redirect(url_for('dashboard'))
        except (ValueError, OverflowError):
            flash('Select a student and quiz, and enter a whole-number score from 0 to 100.', 'error')
        except sqlite3.IntegrityError:
            flash('Invalid student or quiz, or a result already exists for this student and quiz.', 'error')
        except sqlite3.Error:
            flash('Unable to save the result.', 'error')
    return render_template('add_result.html', students=db.execute('SELECT * FROM students ORDER BY id').fetchall(), quizzes=db.execute('SELECT * FROM quizzes ORDER BY id').fetchall())


@app.route('/quiz/<int:id>/grade', methods=['GET', 'POST'])
@login_required
def bulk_grade(id):
    db = get_db()
    quiz = db.execute('SELECT * FROM quizzes WHERE id=?', (id,)).fetchone()
    if quiz is None:
        abort(404)
    students = db.execute("""SELECT s.*, r.score FROM students s LEFT JOIN results r
        ON s.id=r.student_id AND r.quiz_id=? ORDER BY s.last_name, s.first_name, s.id""", (id,)).fetchall()
    if request.method == 'POST':
        try:
            changes = []
            for student in students:
                raw = request.form.get(f"score_{student['id']}", '').strip()
                if not raw:
                    continue
                score = int(raw)
                if not 0 <= score <= 100:
                    raise ValueError()
                if score != student['score']:
                    changes.append((student['id'], id, score))
            with db:
                db.executemany("""INSERT INTO results(student_id, quiz_id, score) VALUES (?, ?, ?)
                    ON CONFLICT(student_id, quiz_id) DO UPDATE SET score=excluded.score""", changes)
            flash(f'{len(changes)} grade(s) saved.', 'success')
            return redirect(url_for('dashboard'))
        except (ValueError, OverflowError):
            flash('All grades must be whole numbers from 0 to 100. No changes saved.', 'error')
        except sqlite3.Error:
            flash('Unable to save grades. No changes saved.', 'error')
    return render_template('bulk_grade.html', quiz=quiz, students=students)


@app.route('/results/export')
@login_required
def export_results():
    rows = get_db().execute("""SELECT s.id, s.first_name, s.last_name, q.id, q.subject, q.quiz_date, r.score
        FROM results r JOIN students s ON s.id=r.student_id JOIN quizzes q ON q.id=r.quiz_id
        ORDER BY s.last_name, s.first_name, q.quiz_date""")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Student ID', 'First Name', 'Last Name', 'Quiz ID', 'Subject', 'Quiz Date', 'Score'])
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r', '\n')):
            return "'" + value
        return value
    writer.writerows([safe(value) for value in row] for row in rows)
    return Response(output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=classtrack_grades.csv'})


if __name__ == '__main__':
    app.run()
