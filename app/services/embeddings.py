import base64
from io import BytesIO
import torch
import numpy as np
from PIL import Image
from transformers import AutoImageProcessor, AutoModel

from app.config import get_settings


class DINOv2EmbeddingService:
    def __init__(self):
        settings = get_settings()
        self.model_name = settings.dino_model_name
        self.embedding_dim = settings.embedding_dim
        self.device = "cuda" if torch.cuda.is_available() else "cpu"


        self.processor = AutoImageProcessor.from_pretrained(self.model_name)
        self.model = AutoModel.from_pretrained(self.model_name).to(self.device)
        self.model.eval()

    def _preprocess_image(self, image: Image.Image) -> torch.Tensor:

        if image.mode != "RGB":
            image = image.convert("RGB")

        inputs = self.processor(images=image, return_tensors="pt")
        return inputs["pixel_values"].to(self.device)

    def get_embedding(self, image: Image.Image) -> np.ndarray:
        with torch.no_grad():
            pixel_values = self._preprocess_image(image)
            outputs = self.model(pixel_values)

            embedding = outputs.last_hidden_state[:, 0, :].cpu().numpy()
        return embedding.flatten()

    def get_embedding_from_base64(self, image_base64: str) -> np.ndarray:
        image_data = base64.b64decode(image_base64)
        image = Image.open(BytesIO(image_data))
        return self.get_embedding(image)

    def get_embedding_from_path(self, image_path: str) -> np.ndarray:
        image = Image.open(image_path)
        return self.get_embedding(image)

    def get_embeddings_batch(self, images: list[Image.Image]) -> np.ndarray:
        if not images:
            return np.array([])


        images = [img.convert("RGB") if img.mode != "RGB" else img for img in images]

        with torch.no_grad():
            inputs = self.processor(images=images, return_tensors="pt", padding=True)
            pixel_values = inputs["pixel_values"].to(self.device)
            outputs = self.model(pixel_values)
            embeddings = outputs.last_hidden_state[:, 0, :].cpu().numpy()
        return embeddings



_service: DINOv2EmbeddingService | None = None


def get_embedding_service() -> DINOv2EmbeddingService:
    global _service
    if _service is None:
        _service = DINOv2EmbeddingService()
    return _service
