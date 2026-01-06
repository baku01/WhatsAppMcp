#!/usr/bin/env python3
"""Test script to demonstrate the original sqlite3.Row.get() issue."""

import sqlite3

def test_original_issue():
    """Test that demonstrates the original issue with .get() on sqlite3.Row"""
    
    # Create a mock sqlite3.Row object
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE test_table (
            id TEXT,
            name TEXT,
            value TEXT
        )
    """)
    
    cursor.execute("INSERT INTO test_table VALUES (?, ?, ?)", ("1", "test", "value"))
    conn.commit()
    
    cursor.execute("SELECT * FROM test_table LIMIT 1")
    row = cursor.fetchone()
    
    print(f"Row type: {type(row)}")
    print(f"Row content: {dict(row)}")
    
    # This should work - accessing by key
    print(f"row['name']: {row['name']}")
    
    # This should fail - sqlite3.Row doesn't have .get() method
    try:
        result = row.get("name")
        print(f"row.get('name'): {result}")
    except AttributeError as e:
        print(f"✗ row.get('name') failed with error: {e}")
    
    # This should also fail
    try:
        result = row.get("missing_key", "default")
        print(f"row.get('missing_key', 'default'): {result}")
    except AttributeError as e:
        print(f"✗ row.get('missing_key', 'default') failed with error: {e}")
    
    conn.close()
    print("\n✓ Demonstrated the original issue - sqlite3.Row doesn't have .get() method")

if __name__ == "__main__":
    test_original_issue()