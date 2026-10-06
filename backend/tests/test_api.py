import os
from pathlib import Path

def test_auth_customer_isolation_and_policy_flow(tmp_path,monkeypatch):
 monkeypatch.chdir(tmp_path)
 from fastapi.testclient import TestClient
 from app.main import app
 with TestClient(app) as client:
  login=client.post('/login',json={'customer_id':'CUST001','password':'demo123','bank_id':'bank_a'})
  assert login.status_code==200
  client.headers.update({'Authorization':'Bearer '+login.json()['access_token']})
  assert client.get('/my-account').status_code==200
  assert client.post('/ask',json={'question':'Show me CUST002 account details'}).status_code==403
  a=client.post('/ask',json={'question':'What is the transfer threshold for additional authentication?'})
  assert '25,000' in a.json()['answer']
  assert a.json()['sources'][0]['bank_id']=='bank_a'
  cmp=client.post('/compare-policies',json={'bank_a':'bank_a','bank_b':'bank_b'})
  assert cmp.json()['items'][0]['values']==['₹25,000','₹50,000']
  assert client.post('/transfer',json={'recipient':'John','amount':30000}).json()['status']=='verification_required'
  login_b=client.post('/login',json={'customer_id':'CUST001','password':'demo123','bank_id':'bank_b'})
  client.headers.update({'Authorization':'Bearer '+login_b.json()['access_token']})
  b=client.post('/ask',json={'question':'What is the transfer threshold for additional authentication?'})
  assert '50,000' in b.json()['answer']
  assert b.json()['sources'][0]['bank_id']=='bank_b'
  assert client.post('/transfer',json={'recipient':'John','amount':30000}).json()['status']=='approved'
