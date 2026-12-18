# FactoryMind AI — Hybrid RAG Pipeline

## Architecture Diagram

```mermaid
flowchart TB
    Upload["Manual / SOP Upload (PDF, DOCX, TXT, MD)"] --> Extract["Text & Page Extraction"]
    Extract --> Chunk["Recursive Chunking (700 chars, 120 overlap) + Metadata"]
    Chunk --> Embed["SentenceTransformer Embeddings (all-MiniLM-L6-v2)"]
    Embed --> Qdrant[("Qdrant Vector DB (Cosine + Payload Filters)")]
    Chunk --> BM25[("BM25Okapi Sparse Index")]

    Query["User / Agent Technical Query"] --> QVec["Query Embedding"]
    QVec --> Dense["Qdrant Dense Search (factory_id & machine_type filters)"]
    Query --> Sparse["BM25 Lexical Search (factory_id & machine_type filters)"]
    Dense & Sparse --> RRF["Reciprocal Rank Fusion (k=60)"]
    RRF --> Rerank["Multi-Signal Reranker (Semantic + Lexical + RRF)"]
    Rerank --> Check{"Evidence Sufficient?"}
    Check -->|No| Insufficient["Explicit Insufficient Evidence Response"]
    Check -->|Yes| Groq["Groq Llama Grounded Synthesis + Page/Chunk Citations"]
```

## Key Safeguards
- **Factory-Level Filtering**: Users only retrieve documents belonging to factories they own/share or global documents.
- **Document Deletion & Re-Indexing**: Deleting a document removes its vectors from Qdrant, its chunks from the BM25 index, and its metadata row from PostgreSQL.
- **No Unsupported Claims**: When retrieved scores fall below threshold, the service explicitly states evidence is insufficient.
