import sqlite3,hashlib
from pathlib import Path
from contextlib import contextmanager
from app.config import settings
def connect():
 p=Path(settings.database_path);p.parent.mkdir(parents=True,exist_ok=True);c=sqlite3.connect(p);c.row_factory=sqlite3.Row;return c
@contextmanager
def db():
 c=connect()
 try: yield c;c.commit()
 finally:c.close()
def init_db():
 with db() as c:
  c.executescript("CREATE TABLE IF NOT EXISTS customers(customer_id TEXT PRIMARY KEY,name TEXT,email TEXT,account_number TEXT,account_type TEXT,balance REAL,loan_amount REAL,loan_type TEXT,password_hash TEXT);CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id TEXT,bank_id TEXT,recipient TEXT,amount REAL,risk TEXT,auth_method TEXT,status TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS security_events(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id TEXT,bank_id TEXT,event TEXT,detail TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS biometric_profiles(customer_id TEXT PRIMARY KEY,encrypted_reference BLOB NOT NULL,consented_at TEXT NOT NULL,enrolled_at TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS biometric_sessions(session_id TEXT PRIMARY KEY,customer_id TEXT NOT NULL,bank_id TEXT NOT NULL,recipient TEXT NOT NULL,amount REAL NOT NULL,status TEXT NOT NULL DEFAULT 'CREATED',created_at TEXT DEFAULT CURRENT_TIMESTAMP);")
  c.execute("UPDATE transactions SET auth_method='LEGACY_FACE_PRESENCE_ONLY' WHERE auth_method='BIOMETRIC'")
  c.execute("UPDATE security_events SET event='LEGACY_BIOMETRIC_PASSED',detail='Legacy face-presence/prompt check only; no machine-verified liveness or identity match was performed' WHERE event='BIOMETRIC_PASSED'")
  c.execute("UPDATE security_events SET event='LEGACY_BIOMETRIC_FAILED',detail='Legacy face-presence/prompt check only; no machine-verified liveness or identity match was performed' WHERE event='BIOMETRIC_FAILED'")
  c.execute("UPDATE security_events SET detail=REPLACE(detail,'BIOMETRIC','LEGACY FACE PRESENCE ONLY') WHERE event='TRANSFER_APPROVED' AND detail LIKE '%BIOMETRIC%'")
  users=[('CUST001','Aarav Sharma','aarav@example.test','100000000001','Savings',180000,0,'None','demo123'),('CUST002','Mira Patel','mira@example.test','100000000002','Savings',95000,120000,'Education','demo123'),('CUST003','Rahul Verma','rahul@example.test','100000000003','Current',250000,0,'None','demo123')]
  for u in users:c.execute('INSERT OR IGNORE INTO customers VALUES(?,?,?,?,?,?,?,?,?)',(*u[:8],'pbkdf2$'+hashlib.pbkdf2_hmac('sha256',u[8].encode(),u[0].encode(),200000).hex()))
