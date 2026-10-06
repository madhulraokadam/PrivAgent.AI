from app.rag import retrieve
def answer(bank,q,u):
 low=q.lower()
 if 'balance' in low:return f"Your available demo balance is ₹{u['balance']:,.2f}.",[]
 if 'account number' in low:return 'Your account ends in '+u['account_number'][-4:]+'.',[]
 context,sources=retrieve(bank,q)
 try:
  from langchain_ollama import ChatOllama
  from app.config import settings
  out=ChatOllama(model=settings.chat_model,base_url=settings.ollama_url,temperature=0).invoke('Answer only from context; if absent say not found.\n'+context+'\nQUESTION:'+q)
  return out.content,sources
 except Exception:
  if any(x in low for x in ('threshold','transfer limit','authentication','biometric','daily limit','beneficiar')):return context+' (Deterministic policy answer; LLM unavailable.)',sources
  return 'I could not find this information in the available policy documents for the selected bank. Local LLM unavailable.',[]

# LangGraph workflow is used when its optional runtime is installed; the same routing logic has a dependency-free fallback.
def run_workflow(bank,q,u):
 try:
  from typing import TypedDict
  from langgraph.graph import StateGraph,END
  class State(TypedDict):
   bank:str; question:str; user:dict; lane:str; result:str; sources:list
  def router(s):
   ql=s['question'].lower()
   lane='account' if any(x in ql for x in ('balance','my account','account number')) else ('security' if any(x in ql for x in ('biometric','risk','verification')) else 'policy')
   return {'lane':lane}
  def account(s):
   if 'balance' in s['question'].lower(): out=f"Your available demo balance is ₹{s['user']['balance']:,.2f}."
   else: out='Your account ends in '+s['user']['account_number'][-4:]+'.'
   return {'result':out,'sources':[]}
  def policy_node(s):
   context,src=retrieve(s['bank'],s['question'])
   return {'result':context,'sources':src}
  def security_node(s):
   context,src=retrieve(s['bank'],s['question'])
   return {'result':context,'sources':src}
  g=StateGraph(State);g.add_node('router',router);g.add_node('account',account);g.add_node('policy',policy_node);g.add_node('security',security_node);g.set_entry_point('router')
  g.add_conditional_edges('router',lambda s:s['lane'],{'account':'account','policy':'policy','security':'security'})
  for name in ('account','policy','security'):g.add_edge(name,END)
  result=g.compile().invoke({'bank':bank,'question':q,'user':u})
  if result['lane'] in ('policy','security'):
   try:
    from langchain_ollama import ChatOllama
    from app.config import settings
    generated=ChatOllama(model=settings.chat_model,base_url=settings.ollama_url,temperature=0).invoke('Use only this bank-filtered policy context; if the answer is absent, say so.\nCONTEXT:'+result['result']+'\nQUESTION:'+q).content
    result['result']=generated
   except Exception:pass
  return result['result'],result['sources']
 except ImportError:
  return answer(bank,q,u)
