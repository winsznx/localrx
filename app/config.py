from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Actian VectorAI DB (gRPC)
    vectorai_host: str = "localhost"
    vectorai_port: int = 50051

    # Collection names
    vectorai_collection_drugs: str = "drugs"
    vectorai_collection_guidelines: str = "guidelines"
    vectorai_collection_conditions: str = "conditions"
    vectorai_collection_interactions: str = "interactions"

    # Embedding model
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # FastAPI
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
