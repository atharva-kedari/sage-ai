"""
Small helper module that manages MySQL connections for the app.
Uses one connection per request (Flask's `g` object) so it is
opened and closed cleanly automatically.
"""

import mysql.connector
from flask import g
from config import Config


def get_db():
    """Return a MySQL connection stored on Flask's application context."""
    if "db" not in g:
        g.db = mysql.connector.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
        )
        g.db.cursor().execute("SET time_zone = '+00:00'")
    return g.db


def close_db(e=None):
    """Close the DB connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=None, fetchone=False, fetchall=False, commit=False):
    """
    Small convenience wrapper around cursor execution.
    Returns a list of dict rows (or a single dict row) when reading,
    or the new row id when inserting.
    """
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(sql, params or ())

    result = None
    if fetchone:
        result = cursor.fetchone()
    elif fetchall:
        result = cursor.fetchall()

    if commit:
        conn.commit()
        result = cursor.lastrowid

    cursor.close()
    return result


def init_app(app):
    """Register the close_db function to run after every request."""
    app.teardown_appcontext(close_db)
