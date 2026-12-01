PRAGMA foreign_keys = ON;
CREATE TABLE students (
    id INTEGER PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL
);
CREATE TABLE quizzes (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,
    number_of_questions INTEGER NOT NULL CHECK(number_of_questions > 0),
    quiz_date TEXT NOT NULL
);
CREATE TABLE results (
    student_id INTEGER NOT NULL REFERENCES students(id),
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id),
    score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100),
    PRIMARY KEY(student_id, quiz_id)
);
INSERT INTO students VALUES (1, 'John', 'Smith');
INSERT INTO quizzes VALUES (1, 'Python Basics', 5, '2015-02-05');
INSERT INTO results VALUES (1, 1, 85);

CREATE INDEX idx_results_quiz ON results(quiz_id, student_id);
