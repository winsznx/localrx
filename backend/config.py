from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    vectorai_host: str = "localhost"
    vectorai_port: int = 8080
    vectorai_collection_conditions: str = "conditions"
    vectorai_collection_drugs: str = "drugs"

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
