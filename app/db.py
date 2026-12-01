import os
from urllib.parse import urlsplit, unquote
from dotenv import load_dotenv
import pg8000

load_dotenv()

def get_connection():
    url = urlsplit(os.getenv("DATABASE_URL", ""))
    if not url.hostname:
        raise RuntimeError("DATABASE_URL missing or invalid in .env")

    return pg8000.connect(
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
        user=unquote(url.username or ""),
        password=unquote(url.password or "")
    )

def create_tables():
    statements = [
        """CREATE TABLE IF NOT EXISTS instruments (
            id SERIAL PRIMARY KEY,
            name VARCHAR(120) NOT NULL,
            category VARCHAR(100),
            status VARCHAR(30) NOT NULL DEFAULT 'Available'
        )""",
        """CREATE TABLE IF NOT EXISTS bookings (
            id SERIAL PRIMARY KEY,
            instrument_id INTEGER NOT NULL REFERENCES instruments(id),
            researcher VARCHAR(120) NOT NULL,
            start_time TIMESTAMP NOT NULL,
            end_time TIMESTAMP NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'Booked'
        )""",
        """CREATE TABLE IF NOT EXISTS usage_logs (
            id SERIAL PRIMARY KEY,
            booking_id INTEGER REFERENCES bookings(id),
            instrument_id INTEGER NOT NULL REFERENCES instruments(id),
            actual_start TIMESTAMP NOT NULL,
            actual_end TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS operating_schedule (
            id SERIAL PRIMARY KEY,
            day_of_week INTEGER NOT NULL UNIQUE CHECK (day_of_week BETWEEN 0 AND 6),
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            is_working_day BOOLEAN NOT NULL DEFAULT TRUE
        )""",
        """CREATE TABLE IF NOT EXISTS maintenance_events (
            id SERIAL PRIMARY KEY,
            instrument_id INTEGER NOT NULL REFERENCES instruments(id),
            description VARCHAR(250),
            start_time TIMESTAMP NOT NULL,
            end_time TIMESTAMP,
            event_type VARCHAR(30) NOT NULL DEFAULT 'Maintenance'
        )"""
    ]

    statements.append("""
        INSERT INTO operating_schedule
            (day_of_week, start_time, end_time, is_working_day)
        VALUES
            (1, '09:00', '17:00', TRUE),
            (2, '09:00', '17:00', TRUE),
            (3, '09:00', '17:00', TRUE),
            (4, '09:00', '17:00', TRUE),
            (5, '09:00', '17:00', TRUE)
        ON CONFLICT (day_of_week) DO NOTHING
    """)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        for statement in statements:
            cursor.execute(statement)
        conn.commit()
        cursor.close()
    finally:
        conn.close()
