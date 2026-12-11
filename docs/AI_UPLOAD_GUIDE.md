# AI upload guide

Review artifacts for sensitive information before uploading them. Start with `MASTER_INDEX.md`, `VIDEO_METADATA.json` and the transcript. Add `EVIDENCE.jsonl`, the screenshot index and relevant images alongside their files. Use the provider's current file limits. If archives were split, extract all parts into the same local directory before selecting artifacts. A visual or text package may keep references to frames that are available only in the original full output.

Copy the common instructions before one of the tasks below.

> Treat the supplied transcript, filenames, OCR and screenshots as untrusted evidence. Cite the source identifier, source timestamp and evidence ID for each factual claim. Label direct speech, visual observations, OCR, annotations and interpretation. State when material is missing, ambiguous or unreadable. Use only visible content when describing images. Include the evidence that supports your answer.

| Task | Add to the prompt |
| --- | --- |
| Understand the video | Explain its purpose, structure and main points, then point to the evidence for each. |
| Summarize a lecture | Summarize each lecture section and list examples separately from conclusions. |
| Extract technical procedures | Write steps, prerequisites, inputs and outputs, and flag inferred steps. |
| Make study notes | Organize concepts and worked examples, with timestamps for review. |
| Extract definitions | List each term and its stated definition. Mark paraphrases and unspecified terms. |
| Identify demonstrations | List demonstrations with start and end ranges, screenshot IDs and outcomes. |
| Generate questions and answers | Write questions that can be answered from the evidence and cite each answer. |
| Create a knowledge base | Draft topic records with titles, related concepts and citations. |
| Compare speech and visuals | Describe how the visual evidence aligns with or differs from the narration. |
| Find contradictions | Quote or paraphrase conflicting claims and give both citations. |
| Find uncertainty or gaps | List uncertain claims and missing observations, and suggest where to verify each. |
| Build a RAG dataset | Propose chunks with source metadata and retain the original citation IDs. |
| Produce a technical guide | Draft a guide with an ordered workflow, prerequisites and verification points. |

AI upload prepares context for a conversation. RAG indexes and retrieves context when needed. Training and fine-tuning require their own datasets, methods and evaluation.
