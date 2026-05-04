import sqlite3
import os

db_path = 'notifications.db'

if not os.path.exists(db_path):
    print("数据库不存在")
    exit()

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("=== confirmations 表结构 ===")
cursor.execute('PRAGMA table_info(confirmations)')
for row in cursor.fetchall():
    print(row)

print("\n=== confirmations 索引 ===")
cursor.execute('SELECT name, sql FROM sqlite_master WHERE type="index" AND tbl_name="confirmations"')
for row in cursor.fetchall():
    print(row)

print("\n=== confirmations 外键 ===")
cursor.execute('PRAGMA foreign_key_list(confirmations)')
for row in cursor.fetchall():
    print(row)

print("\n=== confirmations 表中的数据 ===")
cursor.execute('SELECT * FROM confirmations')
for row in cursor.fetchall():
    print(row)

print("\n=== notifications 表中的数据 ===")
cursor.execute('SELECT id, title, created_at FROM notifications ORDER BY created_at')
for row in cursor.fetchall():
    print(f"ID: {row[0]}, 创建时间: {row[2]}, 标题: {row[1]}")

conn.close()
