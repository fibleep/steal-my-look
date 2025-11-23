import os

# Fix OpenMP duplicate library issue on macOS (PyTorch + FAISS conflict)
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Gemini
    gemini_api_key: str

    # Stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    mock_spt_server_url: str = "http://localhost:8001"

    # Database
    database_url: str = "sqlite:///./data/steal_my_look.db"
    faiss_index_path: str = "./data/faiss_index.bin"

    # DINOv2
    dino_model_name: str = "facebook/dinov2-base"
    embedding_dim: int = 768

    # App
    app_name: str = "Steal My Look"
    debug: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
