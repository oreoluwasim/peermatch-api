# C:\Users\USER\peermatch-api\migrate.py
import sqlite3

conn = sqlite3.connect("peermatch.db")
cursor = conn.cursor()

# Add columns only if they don't already exist
existing = [row[1] for row in cursor.execute("PRAGMA table_info(tutor_verifications)")]

if "credential_file_2" not in existing:
    cursor.execute("ALTER TABLE tutor_verifications ADD COLUMN credential_file_2 TEXT")
    print("Added credential_file_2")
else:
    print("credential_file_2 already exists")

if "declaration" not in existing:
    cursor.execute("ALTER TABLE tutor_verifications ADD COLUMN declaration TEXT")
    print("Added declaration")
else:
    print("declaration already exists")

conn.commit()
conn.close()
print("Migration complete")