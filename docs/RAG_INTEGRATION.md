# RAG integration

```sh
v2k export output/lesson --format rag --chunk-size 1200 --overlap 200
```

Read `RAG_DOCUMENTS.jsonl` one line at a time. Each record includes `id`, `source_id`, `source_sha256`, `text`, `start`, `end`, `chapter`, `screenshots` and `evidence_ids`. Chunk sizes and overlap count characters. The exporter retains complete earlier pieces for overlap when they fit. Large individual cues may be split with the same evidence citation on each piece.

Embed only the text with a model of your choice and retain metadata in a separate mapping or payload. For example, after computing `vectors` in the same order as `rows`:

| Target | Integration pattern |
| --- | --- |
| Chroma | Add IDs, embeddings and documents to a collection. Encode list-valued metadata as JSON strings or keep a sidecar by ID. |
| FAISS | Add a float32 matrix with `index.add(vectors)`. Save an ordered mapping from vector positions to the original records. |
| Qdrant | Upsert points with UUIDs derived from record IDs, vectors and the original metadata as payload. |
| LlamaIndex | Create `Document(text=row["text"], id_=row["id"], metadata=metadata)` and index the documents. |
| LangChain | Create `Document(page_content=row["text"], metadata=metadata)` and send the records to a local vector-store adapter. |
| Local custom index | Store records in SQLite and match vector hits to records by ID. |

`metadata` in these examples is a dictionary of the remaining record fields. These are integration patterns. The repository does not install or run the listed clients. Preserve source, time range and evidence IDs in retrieved results so readers can verify the supporting material. This format is designed for retrieval.
