from pydantic_settings import BaseSettings,SettingsConfigDict
class Settings(BaseSettings):
 jwt_secret:str="local-demo-secret-change-me";database_path:str="./privagentai.db";ollama_url:str="http://localhost:11434";chat_model:str="llama3.2:3b";embed_model:str="embeddinggemma";chroma_path:str="./chroma_db"
 aws_region:str="";biometric_encryption_key:str="";liveness_confidence_threshold:int=90;face_similarity_threshold:int=95;biometric_session_max_age_seconds:int=180
 model_config=SettingsConfigDict(env_file=".env",extra="ignore")
settings=Settings()
