import jwt,hashlib,re
from datetime import datetime,timedelta,timezone
from fastapi import Depends,HTTPException
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from app.config import settings
from app.database import db
bearer=HTTPBearer()
def hash_password(p,cid):return 'pbkdf2$'+hashlib.pbkdf2_hmac('sha256',p.encode(),cid.encode(),200000).hex()
def verify_password(p,stored,cid):return __import__('hmac').compare_digest(hash_password(p,cid),stored)
def token(cid,bid):return jwt.encode({'sub':cid,'bank_id':bid,'exp':datetime.now(timezone.utc)+timedelta(hours=8)},settings.jwt_secret,algorithm='HS256')
def current_user(c:HTTPAuthorizationCredentials=Depends(bearer)):
 try:p=jwt.decode(c.credentials,settings.jwt_secret,algorithms=['HS256'])
 except Exception:raise HTTPException(401,'Invalid or expired session')
 with db() as d:r=d.execute('SELECT customer_id,name,email,account_number,account_type,balance,loan_amount,loan_type FROM customers WHERE customer_id=?',(p['sub'],)).fetchone()
 if not r:raise HTTPException(401,'Unknown user')
 return {**dict(r),'bank_id':p['bank_id']}
def guard(text,cid):
 ids=set(re.findall(r'\bCUST\d{3,}\b',text.upper()))-{cid}
 with db() as d: rows=d.execute('SELECT customer_id,name,email,account_number FROM customers WHERE customer_id!=?',(cid,)).fetchall()
 low=text.lower()
 private=any(str(v).lower() in low for row in rows for v in row if v)
 if ids or private:
  with db() as d:d.execute("INSERT INTO security_events(customer_id,event,detail) VALUES(?,?,?)",(cid,'ACCESS_DENIED','Cross-customer identifier or private data requested'))
  raise HTTPException(403,'Access denied. You are not authorized to access this customer’s information.')
