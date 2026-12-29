# Vector Retrieval & Resource Embeddings (Phase 4)

## Overview
Phase 4 introduces vector-based semantic retrieval to PathForge AI. It is responsible solely for retrieving candidates—*not* for final recommendations. The system uses the local `BAAI/bge-small-en-v1.5` model to map learning resources into a 384-dimensional space and queries `pgvector` natively within PostgreSQL to find candidates matching the learner's highest-priority skill gaps.

## Boundary: Retrieval vs Recommendation
- **Phase 4 (Retrieval)** asks: *"Which resources are semantically relevant candidates for this learner's highest-priority skill gap?"*
- **Phase 5 (Recommendation)** will ask: *"Which of those candidates is the BEST recommendation based on quality, difficulty, time constraints, etc.?"*

Phase 4 does **not** combine similarity scores with gaps or priority heuristics. It returns exactly what was requested via vector matching.

## Architecture & Tooling

### 1. `pgvector`
Using `pgvector` natively in Supabase PostgreSQL prevents us from maintaining a secondary vector database (like Pinecone or ChromaDB). 
- Vectors are stored on `resources.embedding` (`VECTOR(384)`).
- We utilize an **HNSW** index (Hierarchical Navigable Small World) to enable extremely fast approximate nearest neighbor (ANN) lookups.
- Similarity is calculated as `1.0 - cosine_distance` (PostgreSQL `<=>` operator).

### 2. `BAAI/bge-small-en-v1.5`
The local embedding pipeline uses `BAAI/bge-small-en-v1.5` with `sentence-transformers`.
- The model outputs 384-dimensional embeddings.
- It operates strictly server-side using PyTorch (CPU inference by default to minimize dependency footprint).
- **Deployment Consideration**: The production server requires Python 3.11+, and must have network access during the first start-up to download and cache the ~133MB model weights from HuggingFace. Cold start times will be slightly elevated during the initial load of `SentenceTransformer`.

## Resource Embedding Generation

### Deterministic Text Generation
To ensure stable and high-quality embeddings, we don't just dump JSON into the embedding API. Instead, we use a deterministic formatter that strings together the Title, Type, Provider, Description, and Sorted Skills.
*Example Text:*
```
Title: Machine Learning Specialization
Type: course
Provider: Coursera
Description: Andrew Ng style ML course covering supervised, unsupervised...
Skills: Deep Learning, Machine Learning, Python
```

### Embedding Metadata & Versioning
To prevent redundant local computation, embeddings are tagged with metadata upon generation:
```json
{
  "embedding_model": "BAAI/bge-small-en-v1.5",
  "embedding_dimensions": 384,
  "embedding_version": "v2",
  "embedding_source_version": "resource-text-v1"
}
```
The CLI orchestrator (`app.embed_resources`) will skip a resource if it already possesses this exact metadata, unless forced with `--force`.

## Query Construction

For BGE models, short queries retrieving long passages are more effective when instructed. When `BGE_QUERY_INSTRUCTION_ENABLED=true` (default), the query embeddings are automatically prefixed:
`"Represent this sentence for searching relevant passages: {query_text}"`

This is applied **only** to the query, never to the resources being embedded.

## Retrieval Flow

1. **Learner Request**: User triggers `GET /api/v1/learners/{learner_id}/resource-candidates`.
2. **Prioritization**: We retrieve the Top N skill gaps from the Phase 3 Priority V2 engine.
3. **Query Embeddings**: The system builds the query strings and passes them to the local `SentenceTransformer` to generate 384-dimensional query vectors.
4. **Vector Search**: The vectors are passed to PostgreSQL (`pgvector`), matching against the `resources` table.
5. **Relevance Filter**: The SQL join requires that candidate resources are actually mapped to the target skill via `resource_skills`. This eliminates resources that *sound* similar but don't actually cover the exact skill required.
6. **NULL Exclusion**: Any resources where `embedding IS NULL` are safely excluded from the search natively by SQL.

## API Endpoints

### `GET /api/v1/resources/search`
Raw skill search endpoint.
- Query: `skill_id`, `top_k`

### `GET /api/v1/learners/{learner_id}/resource-candidates`
Full flow endpoint executing Priority V2 retrieval.
- Query: `top_k`, `top_skills`

## Testing & Quality Assurance
- **Unit Tests (`test_embeddings.py`)**: The `SentenceTransformer` instance is mocked to test strict 384 dimension validation, failure propagation, and deterministic string generation.
- **Integration Tests (`test_resource_retrieval.py`)**: `pgvector` execution tests are safely skipped when `DATABASE_URL` is unavailable (e.g. local environment missing Supabase credentials).

## Limitations
- We are exclusively using semantic similarity and strict `resource_skills` mapping. 
- The search does not currently filter for the user's difficulty level or time constraints. That logic is deferred to Phase 5.
