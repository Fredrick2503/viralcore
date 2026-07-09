import sqlite3

def search():
    conn = sqlite3.connect('ecg_annotations.db')
    cursor = conn.cursor()
    tables = cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    
    uuids = ['5a0ce165-cf0c-431a-bbc4-bdb1e463e3a0', '5ed61efa-7ec4-44ed-a8e9-9db8413f9242', 'ded67ab5-ae83-4842-b053-f88fde4900f3']
    
    print("Searching database for target UUIDs...")
    for (table,) in tables:
        columns = cursor.execute(f"PRAGMA table_info({table})").fetchall()
        for col in columns:
            col_name = col[1]
            col_type = col[2]
            try:
                for target in uuids:
                    # Try direct query
                    query = f"SELECT * FROM {table} WHERE {col_name} = ?"
                    res = cursor.execute(query, (target,)).fetchall()
                    if res:
                        print(f"Table '{table}', Col '{col_name}' matches '{target}':")
                        print("  ", res)
            except Exception as e:
                pass

if __name__ == '__main__':
    search()
