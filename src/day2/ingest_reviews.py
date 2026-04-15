"""
Day 2 — RAG Ingestion Pipeline
Reads reviews JSON files -> FastEmbed embeddings -> Qdrant (local)
"""

import json
import os
from pathlib import Path

import qdrant_client
from llama_index.core import Settings, StorageContext, VectorStoreIndex
from llama_index.core.schema import Document
from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore

REVIEWS_DIR = Path(__file__).parent.parent.parent / "gen" / "data" / "reviews"
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "shopagent_reviews")


def load_reviews(reviews_dir: Path) -> list[Document]:
    documents = []
    files = sorted(reviews_dir.glob("reviews*.json"))
    print(f"Encontrados {len(files)} arquivos de reviews em {reviews_dir}")

    for file in files:
        try:
            with open(file) as f:
                data = json.load(f)

            # Each file may be a single object or a list
            records = data if isinstance(data, list) else [data]

            for record in records:
                text = record.get("comment", "")
                if not text:
                    continue

                doc = Document(
                    text=text,
                    metadata={
                        "review_id": record.get("review_id", ""),
                        "order_id": record.get("order_id", ""),
                        "rating": record.get("rating", 0),
                        "sentiment": record.get("sentiment", ""),
                    },
                )
                documents.append(doc)
        except Exception as e:
            print(f"  Erro ao ler {file.name}: {e}")

    return documents


def main():
    print("=== ShopAgent — Ingestão de Reviews no Qdrant ===\n")

    # 1. Embeddings model (local, no API key needed)
    print("1. Carregando modelo de embeddings (FastEmbed — local)...")
    Settings.embed_model = FastEmbedEmbedding(model_name="BAAI/bge-base-en-v1.5")
    Settings.llm = None  # No LLM needed for ingestion

    # 2. Load reviews from JSON files
    print("2. Lendo reviews...")
    documents = load_reviews(REVIEWS_DIR)
    print(f"   {len(documents)} reviews carregadas\n")

    if not documents:
        print("Nenhuma review encontrada. Verifique gen/data/reviews/")
        return

    # 3. Connect to Qdrant
    print(f"3. Conectando ao Qdrant em {QDRANT_URL}...")
    client = qdrant_client.QdrantClient(url=QDRANT_URL)

    # Drop collection if exists to allow re-runs
    if client.collection_exists(COLLECTION_NAME):
        print(f"   Collection '{COLLECTION_NAME}' já existe — recriando...")
        client.delete_collection(COLLECTION_NAME)

    # 4. Build index and ingest
    print(f"4. Gerando embeddings e indexando na collection '{COLLECTION_NAME}'...")
    vector_store = QdrantVectorStore(client=client, collection_name=COLLECTION_NAME)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    VectorStoreIndex.from_documents(documents, storage_context=storage_context, show_progress=True)

    # 5. Verify
    info = client.get_collection(COLLECTION_NAME)
    print(f"\n5. Verificacao:")
    print(f"   Collection: {COLLECTION_NAME}")
    count = client.count(COLLECTION_NAME).count
    print(f"   Vetores indexados: {count}")
    print("\nIngestao concluida com sucesso!")


if __name__ == "__main__":
    main()
