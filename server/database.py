"""
SQL Server Database
"""

import pyodbc
import hashlib
import uuid
from datetime import datetime
from config import config

class Database:
    def __init__(self):
        self.conn = None
        self.connect()
        self.create_tables()
    
    def connect(self):
        try:
            conn_str = config.get_connection_string()
            self.conn = pyodbc.connect(conn_str)
            print("✅ SQL Server Connected")
        except Exception as e:
            print(f"❌ SQL Server Error: {e}")
            raise
    
    def create_tables(self):
        cursor = self.conn.cursor()
        
        # Clients table
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='clients' AND xtype='U')
            CREATE TABLE clients (
                id NVARCHAR(50) PRIMARY KEY,
                name NVARCHAR(100),
                ip NVARCHAR(50),
                status NVARCHAR(20),
                last_seen DATETIME,
                token NVARCHAR(50)
            )
        ''')
        
        # Sessions table - 🔴 FIXED column names
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='sessions' AND xtype='U')
            CREATE TABLE sessions (
                id NVARCHAR(50) PRIMARY KEY,
                requester_id NVARCHAR(50),   -- 🔴 requester_id
                target_id NVARCHAR(50),      -- 🔴 target_id
                status NVARCHAR(20),
                created_at DATETIME
            )
        ''')
        
        self.conn.commit()
        print("✅ Tables created")
    
    def register_client(self, client_id, name, ip):
        token = hashlib.md5(f"{client_id}{uuid.uuid4()}".encode()).hexdigest()[:16]
        
        cursor = self.conn.cursor()
        cursor.execute('''
            IF EXISTS (SELECT 1 FROM clients WHERE id = ?)
                UPDATE clients SET name=?, ip=?, status='online', last_seen=GETDATE(), token=?
                WHERE id=?
            ELSE
                INSERT INTO clients (id, name, ip, status, last_seen, token)
                VALUES (?, ?, ?, 'online', GETDATE(), ?)
        ''', (client_id, name, ip, token, client_id, client_id, name, ip, token))
        
        self.conn.commit()
        return token
    
    def update_status(self, client_id, status):
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE clients SET status=?, last_seen=GETDATE() WHERE id=?
        ''', (status, client_id))
        self.conn.commit()
    
    def get_online_clients(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT id, name, ip FROM clients 
            WHERE status='online' 
            AND last_seen > DATEADD(second, -30, GETDATE())
        ''')
        
        rows = cursor.fetchall()
        return [{'id': row[0], 'name': row[1], 'ip': row[2]} for row in rows]
    
    def get_client(self, client_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT id, name, ip, status, token FROM clients WHERE id = ?', (client_id,))
        row = cursor.fetchone()
        
        if row:
            return {
                'id': row[0],
                'name': row[1],
                'ip': row[2],
                'status': row[3],
                'token': row[4]
            }
        return None
    
    def is_client_online(self, client_id):
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT 1 FROM clients 
            WHERE id = ? AND status = 'online' 
            AND last_seen > DATEADD(second, -30, GETDATE())
        ''', (client_id,))
        return cursor.fetchone() is not None
    
    # ========== FIXED: create_session ==========
    
    def create_session(self, session_id, requester, target):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO sessions (id, requester_id, target_id, status, created_at)
            VALUES (?, ?, ?, 'pending', GETDATE())
        ''', (session_id, requester, target))
        self.conn.commit()
    
    def update_session(self, session_id, status):
        cursor = self.conn.cursor()
        cursor.execute('UPDATE sessions SET status=? WHERE id=?', (status, session_id))
        self.conn.commit()
    
    # ========== FIXED: get_session ==========
    
    def get_session(self, session_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT id, requester_id, target_id, status, created_at FROM sessions WHERE id = ?', (session_id,))
        row = cursor.fetchone()
        
        if row:
            return {
                'id': row[0],
                'requester': row[1],   # requester_id se requester
                'target': row[2],      # target_id se target
                'status': row[3],
                'created_at': row[4]
            }
        return None
    
    def cleanup_inactive(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE clients SET status='offline' 
            WHERE status='online' 
            AND last_seen < DATEADD(second, -60, GETDATE())
        ''')
        self.conn.commit()
        return cursor.rowcount

db = Database()