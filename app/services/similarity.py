import os
import numpy as np
import faiss

from app.config import get_settings
from app.models import Product, ProductMatch


class SimilaritySearchService:
    def __init__(self):
        settings = get_settings()
        self.embedding_dim = settings.embedding_dim
        self.index_path = settings.faiss_index_path
        self.index: faiss.IndexFlatIP | None = None
        self.product_ids: list[str] = []


        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)

    def _create_index(self) -> faiss.IndexFlatIP:
        return faiss.IndexFlatIP(self.embedding_dim)

    def build_index(self, products: list[Product], embeddings: np.ndarray):
        if len(products) == 0:
            self.index = self._create_index()
            self.product_ids = []
            return


        faiss.normalize_L2(embeddings)

        self.index = self._create_index()
        self.index.add(embeddings.astype(np.float32))
        self.product_ids = [p.id for p in products]

    def add_product(self, product_id: str, embedding: np.ndarray):
        if self.index is None:
            self.index = self._create_index()


        embedding = embedding.reshape(1, -1).astype(np.float32)
        faiss.normalize_L2(embedding)

        self.index.add(embedding)
        self.product_ids.append(product_id)

    def search(
        self,
        query_embedding: np.ndarray,
        k: int = 5,
        category_filter: str | None = None,
        products_db: dict[str, Product] | None = None,
    ) -> list[tuple[str, float]]:
        if self.index is None or self.index.ntotal == 0:
            return []


        query = query_embedding.reshape(1, -1).astype(np.float32)
        faiss.normalize_L2(query)


        search_k = min(k * 5, self.index.ntotal)

        distances, indices = self.index.search(query, search_k)

        filtered_results = []
        all_results = []

        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(self.product_ids):
                continue

            product_id = self.product_ids[idx]
            result = (product_id, float(dist))
            all_results.append(result)


            if category_filter and products_db:
                product = products_db.get(product_id)
                if product and product.category == category_filter:
                    filtered_results.append(result)


        if category_filter and len(filtered_results) >= k:
            return filtered_results[:k]
        elif category_filter and len(filtered_results) > 0:

            return filtered_results
        else:

            return all_results[:k]

    def save_index(self):
        if self.index is not None:
            faiss.write_index(self.index, self.index_path)


            ids_path = self.index_path + ".ids"
            with open(ids_path, "w") as f:
                f.write("\n".join(self.product_ids))

    def load_index(self) -> bool:
        if not os.path.exists(self.index_path):
            return False

        try:
            self.index = faiss.read_index(self.index_path)

            ids_path = self.index_path + ".ids"
            if os.path.exists(ids_path):
                with open(ids_path, "r") as f:
                    self.product_ids = f.read().strip().split("\n")
            return True
        except Exception:
            return False



_service: SimilaritySearchService | None = None


def get_similarity_service() -> SimilaritySearchService:
    global _service
    if _service is None:
        _service = SimilaritySearchService()
    return _service
