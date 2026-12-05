# Gallery Index PRD

## Round 1 · Product and source

Gallery Index is an AdventureWave Labs demo that turns a public museum catalogue into a searchable vector database. A presenter starts with an empty index, watches the import, asks a question and opens the museum records used as evidence. The opening panel features Hokusai’s *Under the Wave off Kanagawa*. The working view pairs the question and answer with ranked artwork cards and the ingestion timeline.

The first round established Art Institute of Chicago provenance, local embeddings and persistence, server-side OpenRouter, keyless search, and one privately forwarded Codespaces preview. The independent review asked for a defined sample, explicit image and description rights, secret containment, and tests for treating imported text as untrusted.

## Round 2 · Import and retrieval contract

- Fetch the museum’s [official compressed API export](https://github.com/art-institute-of-chicago/api-data) directly from its published S3 URL. Stream artwork JSON entries without extracting files. Bound response bytes, entry bytes, scanned entries and request duration. The compressed export keeps startup independent of per-record API challenges and rate limits.
- Sample paintings and prints with descriptions and public-domain images from Hokusai, Hiroshige, Monet, Pissarro, Caillebotte, Van Gogh, Cassatt and Degas. Keep at most 32 works per artist plus explicit museum IDs 24645, 16568, and 20684 when those records meet the same rights rules. Report the actual date, count and source. The museum’s live export can change.
- Store object ID, title, artist, date, medium, place, plain-text museum description and image identifier. Index one bounded descriptive passage per artwork using FastEmbed BGE Small with 384 dimensions and cosine search. Use persistent Qdrant local mode. Credits link to original museum objects, CC0 image terms and CC BY 4.0 description terms.
- On cold start, expose Fetch, Vectorize and Open as actual stages. Build in an unpublished directory, then promote the completed index atomically. Restart reopens the last successful index. An explicit rebuild preserves the last successful version on failure. Only one rebuild may run at a time.
- Query embeds the question and obtains ranked artwork evidence from Qdrant. The UI exposes the evidence and cosine scores. OpenRouter receives a bounded question and retrieved excerpts as untrusted data. Use structured output with citation IDs, validate at the server and render all content as text. Keep the secret in the server environment, outside client assets, logs and serialized responses.
- The browser uses the same origin. Run one server process per index, keep the Codespaces port private, and expose a keyless retrieval mode. A provider error leaves the retrieved evidence visible with a clear status.

### Acceptance

1. Cold start fetches the public export, builds a nonempty persistent index and shows the measured phase transitions.
2. Restart recovers the same snapshot and a failed rebuild leaves it queryable.
3. Queries about Monet’s water lilies, Hokusai’s wave and Caillebotte’s rainy Paris return their museum records in the top five. A question unrelated to art exercises the evidence and answer-abstention behavior.
4. Model output with invalid IDs or unusable structure never renders as a cited answer. Generation tests exercise the actual request and response contract through a fixture, and a live OpenRouter run requires an authorized key.
5. The browser works on desktop and narrow mobile. Keyboard navigation reaches the composer, source detail and pipeline controls. The setup runs in GitHub Codespaces using the checked-in dev container.
6. The working view uses paper white, mineral blue, deep ink and ochre, with a source-led gallery layout. On mobile, the composer precedes the main artwork image and the index trace follows the answer.

### Primary sources

- [Art Institute API, IIIF and licensing](https://api.artic.edu/docs/)
- [Art Institute public API data export](https://github.com/art-institute-of-chicago/api-data)
- [Qdrant semantic search with FastEmbed](https://qdrant.tech/documentation/fastembed/fastembed-semantic-search/)
- [OpenRouter structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)
- [GitHub’s Python Codespaces guide](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/adding-a-dev-container-configuration/setting-up-your-python-project-for-codespaces)
