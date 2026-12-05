# Gallery Index PRD

## Round 1 · Product and source

Gallery Index is an AdventureWave Labs demo that turns a public museum catalogue into a searchable vector database. A presenter starts with an empty index, watches the import, asks a question and opens the museum records used as evidence. The opening panel features Hokusai’s *Under the Wave off Kanagawa*. The working view pairs the question and answer with ranked artwork cards and the ingestion timeline.

The first round established Art Institute of Chicago provenance, local embeddings and persistence, server-side OpenRouter, keyless search, and one privately forwarded Codespaces preview. The independent review asked for a defined sample, explicit image and description rights, secret containment, and tests for treating imported text as untrusted.

## Round 2 · Import and retrieval contract

- Fetch the museum’s [official compressed API export](https://github.com/art-institute-of-chicago/api-data) directly from its published S3 URL. Stream artwork JSON entries without extracting files. Bound the compressed response to 220 MiB, decompression to 8 GiB, individual artwork JSON to 256 KiB, catalogue scan to 450,000 entries, and the import to 180 seconds with a 15-second socket timeout. The compressed export keeps startup independent of per-record API challenges and rate limits.
- Sample paintings and prints with descriptions and public-domain images from Hokusai, Hiroshige, Monet, Pissarro, Caillebotte, Van Gogh, Cassatt and Degas. Keep at most 32 works per artist in ascending order by museum object ID plus required museum IDs 24645, 16568, and 20684. Fail the candidate build if a required record fails the same rights or evidence rules. Report the actual date, count and source. The museum’s live export can change.
- Store object ID, title, artist, date, medium, place, plain-text museum description and image identifier. Index one bounded descriptive passage per artwork using FastEmbed BGE Small with 384 dimensions and cosine search. Use persistent Qdrant local mode. Credits link to original museum objects, CC0 image terms and CC BY 4.0 description terms.
- On cold start, expose Fetch, Vectorize and Open as actual stages. Build in an unpublished directory, then promote the completed index atomically. Restart reopens the last successful index. An explicit rebuild preserves the last successful version on failure. Only one rebuild may run at a time. Keep the old Qdrant client available while the candidate is built and swap the client under the same lock used for queries.
- Query embeds the question and obtains ranked artwork evidence from Qdrant. The UI exposes the evidence and cosine scores. OpenRouter receives a bounded question and retrieved excerpts as untrusted data. Use structured output with citation IDs, validate at the server and render all content as text. Keep the secret in the server environment, outside client assets, logs and serialized responses.
- The browser uses the same origin. Run one server process per index, keep the Codespaces port private, and expose a keyless retrieval mode. A provider error leaves the retrieved evidence visible with a clear status.

## Round 3 · Presenter flow and release evidence

1. Open the private preview and build the index. Show transferred bytes, selected records and generated vectors as the measurements become available.
2. Ask the suggested Monet, Hokusai or Caillebotte questions. Inspect an evidence card to see the museum text, collection metadata, source URL and cosine similarity. Use the selected source numbers beside an answer to jump to the evidence.
3. Keep the question and evidence visible during provider errors. Label retrieval-only mode when the environment has no OpenRouter key and provide setup instructions in the repository. In keyless mode, describe a below-threshold result as no strong match. In generation mode, let the model abstain when the passages do not answer the question.
4. Keep the CC0 opening artwork local for predictable rendering. Credit the Chicago impression with accession 1952.343, museum object 77333. The wave retrieval check uses a separate Chicago impression, object 24645. When a separate result thumbnail is unavailable, keep its text and object link available.

### Acceptance

1. Cold start fetches the public export, builds a nonempty persistent index and shows the measured phase transitions.
2. Restart recovers the same snapshot and a failed rebuild leaves it queryable. A concurrent rebuild returns a conflict.
3. Queries about Monet’s water lilies, Hokusai’s wave and Caillebotte’s rainy Paris return their museum records in the top five. A question unrelated to art exercises the evidence and answer-abstention behavior.
4. Model output with invalid IDs or unusable structure never renders as a cited answer. Generation tests exercise the actual request and response contract through a fixture, and a live OpenRouter run requires an authorized key. Verify that instruction-like museum text remains inside the untrusted evidence payload, that markup never becomes active browser content, and that a fixture key is absent from rendered responses and application logs.
5. The browser works on desktop and narrow mobile. Keyboard navigation reaches the composer, source detail and pipeline controls. The setup runs in GitHub Codespaces using the checked-in dev container.
6. The working view uses paper white, mineral blue, deep ink and ochre, with a source-led gallery layout. On mobile, the composer precedes the main artwork image and the index trace follows the answer.

### Primary sources

- [Art Institute API, IIIF and licensing](https://api.artic.edu/docs/)
- [Art Institute public API data export](https://github.com/art-institute-of-chicago/api-data)
- [Qdrant semantic search with FastEmbed](https://qdrant.tech/documentation/fastembed/fastembed-semantic-search/)
- [OpenRouter structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)
- [GitHub’s Python Codespaces guide](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/adding-a-dev-container-configuration/setting-up-your-python-project-for-codespaces)
