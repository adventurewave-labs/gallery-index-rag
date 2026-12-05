# Gallery Index PRD

## Round 1 · Product and source

Gallery Index is an AdventureWave Labs demo that answers questions about paintings and prints held by the Art Institute of Chicago. A presenter can start with an empty index, watch the application fetch records and build embeddings, then ask a question and inspect what went into the answer.

A first-time visitor should be able to distinguish the source catalogue, the vector index, the retrieved evidence and the generated answer. The primary demo starts with “How did artists depict water in Japanese prints and French paintings?” Follow with a narrower question about Hokusai or Monet. A deliberately unrelated question tests whether the system stays within the collection.

### Data and runtime

- Fetch a bounded set of public-domain artworks from the Art Institute of Chicago REST API. Keep museum object IDs, links, rights status, images, descriptive text and enough structured fields for the source cards. Attribute Art Institute descriptions under CC BY 4.0.
- Encode the museum records locally with FastEmbed BGE Small, then store the dense vectors and accompanying object data in persistent Qdrant local mode. Expose collection size, index readiness and cosine similarity.
- Call OpenRouter from the Python server using a server-side key. Search remains usable in the absence of a key. Use a browser app served by the same origin.
- Provide a Python dev container, one privately forwarded preview port, one-command startup and clear tests. Author on the Mac and verify in GitHub Codespaces.

### Presentation

The opening view pairs a full artwork panel with a quiet exhibit title and question composer. The working view shows a readable answer, museum source cards and an index panel showing the actual import phases. Use mineral blues, soft white and a restrained ochre highlight, with type that echoes a museum catalogue. Use the museum’s open artwork imagery and credit the opening image.

### Release criteria

1. Empty runtime fetches and indexes records from the public museum API, then returns ranked source records from Qdrant.
2. Cold start and restart are demonstrable in a Codespace. Browser tests cover setup, retrieval, citations, error states and mobile layout.
3. A configured OpenRouter key enables source-cited answers. The runtime indicates when it can only retrieve sources.
4. Museum links open the corresponding object records. The demo explains the scope of its sample and displays provenance.
5. The index panel derives all operational values from the application. No precomputed result is shown as a live query.

### Primary sources

- [Art Institute API, IIIF and licensing](https://api.artic.edu/docs/)
- [Qdrant semantic search with FastEmbed](https://qdrant.tech/documentation/fastembed/fastembed-semantic-search/)
- [OpenRouter API reference](https://openrouter.ai/docs/api/reference/overview)
- [GitHub’s Python Codespaces guide](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/adding-a-dev-container-configuration/setting-up-your-python-project-for-codespaces)
