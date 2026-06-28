import sqlite3
import os

db_path = "sentinel.db"

def fix_database():
    if not os.path.exists(db_path):
        print(f"Error: {db_path} not found.")
        return

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Verificar si la columna ya existe
        cursor.execute("PRAGMA table_info(genomicsample)")
        columns = [row[1] for row in cursor.fetchall()]
        
        expected_columns = ["hospital_sector", "clinical_suggestion"]
        
        for col in expected_columns:
            if col not in columns:
                print(f"Adding '{col}' column to 'genomicsample' table...")
                cursor.execute(f"ALTER TABLE genomicsample ADD COLUMN {col} TEXT DEFAULT 'N/A'")
                conn.commit()
                print(f"Column '{col}' added successfully.")
            else:
                print(f"Column '{col}' already exists.")
            
        conn.close()
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    fix_database()
