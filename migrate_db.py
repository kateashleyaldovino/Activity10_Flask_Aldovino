
import os
import sqlite3
from app import app

# Get the existing database location
db_path = os.path.join(app.instance_path, 'app.db')

# Connect to the existing database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check existing columns in the users table
cursor.execute("PRAGMA table_info(users)")
columns = [column[1] for column in cursor.fetchall()]

# Add missing columns only
if 'role' not in columns:
    cursor.execute("""
        ALTER TABLE users
        ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'viewer'
    """)
    print("Added role column.")

if 'display_name' not in columns:
    cursor.execute("""
        ALTER TABLE users
        ADD COLUMN display_name VARCHAR(100)
    """)
    print("Added display_name column.")

if 'image_filename' not in columns:
    cursor.execute("""
        ALTER TABLE users
        ADD COLUMN image_filename VARCHAR(255)
    """)
    print("Added image_filename column.")

conn.commit()
conn.close()

print("Database migration completed successfully!")
