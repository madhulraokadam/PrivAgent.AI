from fastapi import FastAPI,Depends,HTTPException,UploadFile,File,Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from app.database import init_db,db
from app.security import current_user,token,verify_password,guard
from app.config import settings
from app.policies import BANKS,policy,compare
from app.risk import assess
from app.agents import run_workflow
from app.biometrics import aws_configured,create_liveness_session,evaluate_liveness_and_match,seal_reference,validate_reference
import secrets
app=FastAPI(title='PrivAgentAI API',version='1.0.0',description='Policy-aware multi-bank academic prototype')
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])
@app.on_event('startup')
def start():init_db()
class Login(BaseModel):customer_id:str;password:str;bank_id:str
class Question(BaseModel):question:str=Field(min_length=1,max_length=2000)
class Compare(BaseModel):bank_a:str;bank_b:str
class Transfer(BaseModel):recipient:str=Field(min_length=1,max_length=100);amount:float=Field(gt=0,le=10000000)
class BiometricSession(BaseModel):recipient:str=Field(min_length=1,max_length=100);amount:float=Field(gt=0,le=10000000)
@app.get('/')
def root():return {'name':'PrivAgentAI','status':'ready','disclaimer':'Synthetic data; simulated transactions only'}
@app.post('/login')
def login(b:Login):
 if b.bank_id not in BANKS:raise HTTPException(404,'Unknown bank')
 with db() as c:r=c.execute('SELECT password_hash FROM customers WHERE customer_id=?',(b.customer_id.upper(),)).fetchone()
 if not r or not verify_password(b.password,r['password_hash'],b.customer_id.upper()):raise HTTPException(401,'Invalid customer ID or password')
 return {'access_token':token(b.customer_id.upper(),b.bank_id),'token_type':'bearer','bank_id':b.bank_id}
@app.get('/me')
def me(u=Depends(current_user)):return {'customer_id':u['customer_id'],'name':u['name'],'bank_id':u['bank_id']}
@app.get('/my-account')
def account(u=Depends(current_user)):return {k:v for k,v in u.items() if k!='bank_id'}
@app.get('/banks')
def banks(u=Depends(current_user)):return [{'bank_id':k,**v} for k,v in BANKS.items()]
@app.get('/banks/{bank_id}/policies')
def get_policy(bank_id:str,u=Depends(current_user)):
 try:return policy(bank_id)
 except KeyError:raise HTTPException(404,'Unknown bank')
@app.post('/compare-policies')
def compare_api(b:Compare,u=Depends(current_user)):
 if b.bank_a not in BANKS or b.bank_b not in BANKS:raise HTTPException(404,'Unknown bank')
 return compare(b.bank_a,b.bank_b)
@app.post('/ask')
def ask(b:Question,u=Depends(current_user)):
 guard(b.question,u['customer_id']);out,sources=run_workflow(u['bank_id'],b.question,u)
 return {'answer':out,'agent':'router → account/policy/security','bank_id':u['bank_id'],'sources':sources}
@app.post('/transfer')
def transfer(b:Transfer,u=Depends(current_user)):
 risk=assess(u['bank_id'],b.amount)
 if risk.get('blocked'):raise HTTPException(422,'Transfer exceeds this bank’s synthetic daily limit')
 if b.amount>u['balance']:raise HTTPException(422,'Insufficient demo balance')
 if risk['required']:
  return {'status':'verification_required','risk':risk,'message':'Complete AWS face liveness and enrolled-face matching. No transfer is made until both backend checks pass.'}
 auth='JWT'
 with db() as c:
  c.execute('INSERT INTO transactions(customer_id,bank_id,recipient,amount,risk,auth_method,status) VALUES(?,?,?,?,?,?,?)',(u['customer_id'],u['bank_id'],b.recipient,b.amount,risk['risk'],auth,'APPROVED_SIMULATED'))
  c.execute('UPDATE customers SET balance=balance-? WHERE customer_id=?',(b.amount,u['customer_id']))
  c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],u['bank_id'],'TRANSFER_APPROVED',f"{risk['risk']} / {auth} / INR {b.amount:.2f}"))
 return {'status':'approved','label':'SIMULATED TRANSACTION — NO REAL MONEY IS TRANSFERRED','risk':risk,'auth_method':auth}
@app.get('/transactions')
def transactions(u=Depends(current_user)):
 with db() as c:r=c.execute('SELECT id,bank_id,recipient,amount,risk,auth_method,status,created_at FROM transactions WHERE customer_id=? ORDER BY id DESC',(u['customer_id'],)).fetchall()
 return [dict(x) for x in r]
@app.get('/security-status')
def security(u=Depends(current_user)):
 with db() as c:
  e=c.execute('SELECT event,detail,created_at FROM security_events WHERE customer_id=? ORDER BY id DESC LIMIT 30',(u['customer_id'],)).fetchall()
  n=c.execute('SELECT risk,COUNT(*) n FROM transactions WHERE customer_id=? GROUP BY risk',(u['customer_id'],)).fetchall()
  p=c.execute('SELECT 1 FROM biometric_profiles WHERE customer_id=?',(u['customer_id'],)).fetchone()
 return {'session':'ACTIVE','authorization':'ACTIVE','risk_engine':'ACTIVE','biometric':'AWS_REKOGNITION' if aws_configured() else 'NOT_CONFIGURED','face_enrolled':bool(p),'events':[dict(x) for x in e],'analytics':{x['risk']:x['n'] for x in n}}
@app.post('/biometric/enrollment')
async def biometric_enrollment(consent:bool=Form(...),image:UploadFile=File(...),u=Depends(current_user)):
 if not consent:raise HTTPException(400,'Explicit face-enrollment consent is required')
 if image.content_type not in ('image/jpeg','image/png'):raise HTTPException(415,'Choose a JPEG or PNG enrollment image')
 data=await image.read(5_000_001)
 if len(data)>5_000_000:raise HTTPException(413,'Image must be no larger than 5 MB')
 sealed=seal_reference(data)
 validate_reference(data)
 with db() as c:
  c.execute('INSERT INTO biometric_profiles(customer_id,encrypted_reference,consented_at) VALUES(?,?,CURRENT_TIMESTAMP) ON CONFLICT(customer_id) DO UPDATE SET encrypted_reference=excluded.encrypted_reference,consented_at=CURRENT_TIMESTAMP,enrolled_at=CURRENT_TIMESTAMP',(u['customer_id'],sealed))
  c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],u['bank_id'],'FACE_REFERENCE_ENROLLED','User opted in; one encrypted reference image stored locally'))
 return {'enrolled':True,'message':'Face reference enrolled. This matches future scans to this selfie; it does not establish government ID or bank KYC identity.'}
@app.delete('/biometric/enrollment')
def delete_biometric_enrollment(u=Depends(current_user)):
 with db() as c:
  c.execute('DELETE FROM biometric_profiles WHERE customer_id=?',(u['customer_id'],))
  c.execute('UPDATE biometric_sessions SET status="CANCELLED" WHERE customer_id=? AND status="CREATED"',(u['customer_id'],))
  c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],u['bank_id'],'FACE_REFERENCE_DELETED','User removed the enrolled face reference'))
 return {'enrolled':False,'message':'Enrolled face reference deleted.'}
@app.post('/biometric/session')
def bio_session(b:BiometricSession,u=Depends(current_user)):
 if not aws_configured():raise HTTPException(503,'AWS face liveness is not configured. No transfer was made.')
 risk=assess(u['bank_id'],b.amount)
 if risk['blocked']:raise HTTPException(422,'Transfer exceeds this bank’s synthetic limit')
 if not risk['required']:raise HTTPException(400,'This transfer does not require biometric step-up')
 with db() as c:
  profile=c.execute('SELECT 1 FROM biometric_profiles WHERE customer_id=?',(u['customer_id'],)).fetchone()
  failures=c.execute("SELECT COUNT(*) n FROM security_events WHERE customer_id=? AND event='BIOMETRIC_FAILED' AND created_at >= datetime('now','-3 minutes')",(u['customer_id'],)).fetchone()['n']
 if not profile:raise HTTPException(409,'Enroll a face reference in Security Center before step-up verification')
 if failures>=5:raise HTTPException(429,'Too many failed face checks. Try again after 3 minutes.')
 session_id=create_liveness_session()
 with db() as c:c.execute('INSERT INTO biometric_sessions(session_id,customer_id,bank_id,recipient,amount) VALUES(?,?,?,?,?)',(session_id,u['customer_id'],u['bank_id'],b.recipient.strip(),b.amount))
 return {'session_id':session_id,'region':settings.aws_region,'expires_in':settings.biometric_session_max_age_seconds}
@app.post('/biometric/session/{session_id}/complete')
def complete_biometric_transfer(session_id:str,u=Depends(current_user)):
 with db() as c:
  row=c.execute("SELECT * FROM biometric_sessions WHERE session_id=? AND customer_id=? AND status='CREATED' AND created_at >= datetime('now',?)",(session_id,u['customer_id'],f"-{settings.biometric_session_max_age_seconds} seconds")).fetchone()
  profile=c.execute('SELECT encrypted_reference FROM biometric_profiles WHERE customer_id=?',(u['customer_id'],)).fetchone()
  if not row or not profile:raise HTTPException(409,'Verification expired, already used, or not owned by this account. Start a new check.')
  claimed=c.execute("UPDATE biometric_sessions SET status='PROCESSING' WHERE session_id=? AND customer_id=? AND status='CREATED'",(session_id,u['customer_id'])).rowcount
  if not claimed:raise HTTPException(409,'Verification session already used. Start a new check.')
  details=dict(row);encrypted=profile['encrypted_reference']
 try:live,matched=evaluate_liveness_and_match(session_id,encrypted)
 except HTTPException:
  with db() as c:
   c.execute("UPDATE biometric_sessions SET status='FAILED' WHERE session_id=?",(session_id,))
   c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],details['bank_id'],'AWS_BIOMETRIC_FAILED','AWS liveness or face-match check could not complete'))
  raise
 if not live or not matched:
  with db() as c:
   c.execute("UPDATE biometric_sessions SET status='FAILED' WHERE session_id=?",(session_id,))
   c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],details['bank_id'],'AWS_BIOMETRIC_FAILED','Liveness or enrolled-face comparison did not pass'))
  raise HTTPException(403,'Face verification did not pass. No transfer was made; you may start a new check.')
 risk=assess(details['bank_id'],details['amount'])
 if risk['blocked']:
  with db() as c:c.execute("UPDATE biometric_sessions SET status='FAILED' WHERE session_id=?",(session_id,))
  raise HTTPException(422,'Transfer exceeds this bank’s synthetic limit')
 result={}
 with db() as c:
  account=c.execute('SELECT balance FROM customers WHERE customer_id=?',(u['customer_id'],)).fetchone()
  if not account or details['amount']>account['balance']:
   c.execute("UPDATE biometric_sessions SET status='FAILED' WHERE session_id=?",(session_id,))
   c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],details['bank_id'],'TRANSFER_REJECTED','Insufficient demo balance after biometric verification'))
   result={'insufficient_balance':True}
  else:
   c.execute('INSERT INTO transactions(customer_id,bank_id,recipient,amount,risk,auth_method,status) VALUES(?,?,?,?,?,?,?)',(u['customer_id'],details['bank_id'],details['recipient'],details['amount'],risk['risk'],'AWS_LIVENESS_FACE_MATCH','APPROVED_SIMULATED'))
   c.execute('UPDATE customers SET balance=balance-? WHERE customer_id=?',(details['amount'],u['customer_id']))
   c.execute("UPDATE biometric_sessions SET status='COMPLETED' WHERE session_id=?",(session_id,))
   c.execute('INSERT INTO security_events(customer_id,bank_id,event,detail) VALUES(?,?,?,?)',(u['customer_id'],details['bank_id'],'AWS_BIOMETRIC_PASSED','AWS liveness passed and enrolled face matched; simulated transfer approved'))
 if result.get('insufficient_balance'):raise HTTPException(422,'Insufficient demo balance; no transfer was made')
 return {'status':'approved','label':'SIMULATED TRANSACTION — NO REAL MONEY IS TRANSFERRED','auth_method':'AWS_LIVENESS_FACE_MATCH','checks':{'liveness':'passed','enrolled_face_match':'passed'}}
