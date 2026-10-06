from app.policies import policy,BANKS,TEXT
from app.config import settings
def retrieve(bank,q):
 try:
  from langchain_chroma import Chroma
  from langchain_ollama import OllamaEmbeddings
  s=Chroma(persist_directory=settings.chroma_path,collection_name='privagentai',embedding_function=OllamaEmbeddings(model=settings.embed_model,base_url=settings.ollama_url))
  docs=s.similarity_search(q,k=3,filter={'bank_id':bank})
  if docs:return '\n'.join(d.page_content for d in docs),[{'bank_id':bank,'document':d.metadata.get('document_name','policy'),'policy_type':d.metadata.get('policy_type','general')} for d in docs]
 except Exception:pass
 p=policy(bank);return p['text'],[{'bank_id':bank,'document':p['document_name'],'policy_type':'transfer'}]
def ingest():
 from langchain_chroma import Chroma
 from langchain_core.documents import Document
 from langchain_ollama import OllamaEmbeddings
 docs=[Document(page_content=TEXT[k],metadata={'bank_id':k,'bank_name':v['bank_name'],'policy_type':'transfer','document_name':'transfer_policy.txt'}) for k,v in BANKS.items()]
 Chroma.from_documents(docs,OllamaEmbeddings(model=settings.embed_model,base_url=settings.ollama_url),persist_directory=settings.chroma_path,collection_name='privagentai')
