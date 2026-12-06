# gallery-index-rag

![gallery-index-rag · Build an index. Ask the collection.](docs/assets/gallery-index-rag-banner.svg)

gallery-index-rag is an AdventureWave Labs demo that turns part of the Art Institute of Chicago’s public catalogue into a searchable vector database. It imports museum records, embeds them locally, opens a persistent Qdrant index, and shows the records retrieved for each question. OpenRouter can use those records to generate a cited answer.

Explore the [project landing page](https://adventurewave-labs.github.io/gallery-index-rag/) or the [architecture diagram](docs/assets/gallery-index-rag-infographic.png). The landing page sends free-form queries to a read-only index of the museum export and displays the returned catalogue records.

The public search container builds its catalogue on first start. Send traffic after `GET /api/health` reports the indexed record count. The public service needs no OpenRouter key.

## How a question becomes an answer

![Animated diagram. Import museum records, embed the text into Qdrant, then retrieve the evidence behind an OpenRouter answer.](docs/assets/gallery-index-rag-infographic.svg)

## Release downloads

- [Source archive](https://github.com/adventurewave-labs/gallery-index-rag/releases/download/v0.1.0/gallery-index-rag-v0.1.0-source.tar.gz)
- [Standalone landing page](https://github.com/adventurewave-labs/gallery-index-rag/releases/download/v0.1.0/gallery-index-rag-v0.1.0-landing.zip)
- [SHA-256 checksums](https://github.com/adventurewave-labs/gallery-index-rag/releases/download/v0.1.0/SHA256SUMS)

## Open in GitHub Codespaces

[Create a gallery-index-rag Codespace](https://codespaces.new/adventurewave-labs/gallery-index-rag).

The dev container installs Python dependencies and runs the preview on port 8080. Open **gallery-index-rag** in the Ports panel if a tab does not open automatically. Keep the port private.

1. Select **Build index**. The app downloads the official museum export (about 125 MiB at the time of testing) and shows how many records it checks and embeds. The first build also downloads the embedding model.
2. Try **Monet’s water**, **Hokusai’s wave**, or **Rainy Paris**. Open a result to see the museum’s description, cosine similarity and original object page.
3. To enable generated answers, create a Codespaces secret named **OPENROUTER_API_KEY** for this repository, then stop and restart the Codespace. The optional **OPENROUTER_MODEL** environment variable defaults to **openai/gpt-4.1-mini**. Use a model that supports OpenRouter’s structured output. Search works without the key.
4. Use **Rebuild index** to replay the import. The existing snapshot stays searchable during the rebuild, and reopening the Codespace reuses the most recent completed index.

The 31-second walkthrough condenses a fresh Codespace boot and a 129-second index build.

![Codespace boot, museum catalogue import, embedding progress for 107 artworks, and a Great Wave search in Qdrant.](docs/assets/gallery-rag-codespace-demo.gif)

## Run on the Mac

Use Python 3.12. Run **make setup** followed by **make run**, then open **http://127.0.0.1:8080**. For generated answers, provide **OPENROUTER_API_KEY** through the process environment using your secret manager.

The server listens on loopback for local use. **make run-codespace** listens on all container interfaces for the private Codespaces preview. The dev container runs it automatically. If the preview fails to start, inspect **.gallery/server.log**.

## Verify in Codespaces

Run **make browser-setup** followed by **make verify** in the Codespace terminal. The dev container includes Chromium’s Linux system dependencies.

The suite exercises the real public export, local ONNX embeddings, Qdrant ranking, restart persistence and Chromium. Browser screenshots and logs go in **qa-output/**. An OpenRouter fixture exercises the answer, citation and unsafe-markup paths. If an OpenRouter key is present, the smoke test also requires a real provider answer.

## What is indexed

The sample includes public-domain paintings and prints by Katsushika Hokusai, Utagawa Hiroshige, Claude Monet, Camille Pissarro, Gustave Caillebotte, Vincent van Gogh, Mary Cassatt and Edgar Degas. The importer chooses up to 32 eligible works per artist by lowest museum object ID, plus three required records. The index contains text vectors rather than image embeddings. Rank scores are cosine similarities.

The compressed [Art Institute of Chicago public API export](https://github.com/art-institute-of-chicago/api-data) supplies the catalogue. Artwork descriptions are attributed to the Art Institute of Chicago and abridged under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The remaining collection metadata and displayed public-domain artwork images are provided under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The locally served opening image depicts the [1952.343 impression of *Under the Wave off Kanagawa*](https://www.artic.edu/artworks/77333) and was resized from the [museum image at Wikimedia Commons](https://commons.wikimedia.org/wiki/File:1952.343_-_Under_the_Wave_off_Kanagawa_%28Kanagawa_oki_nami.jpg).

The locally served [Water Lilies](https://commons.wikimedia.org/wiki/File:Claude_Monet_-_Water_Lilies_-_1933.1157_-_Art_Institute_of_Chicago.jpg) and [Paris Street; Rainy Day](https://commons.wikimedia.org/wiki/File:Gustave_Caillebotte_-_Paris_Street,_Rainy_Day_-_1964.336_-_Art_Institute_of_Chicago.jpg) thumbnails were resized from the corresponding Art Institute images at Wikimedia Commons.

The app sends only the current question and retrieved public museum evidence to OpenRouter when answer generation is enabled. The key stays in the server process. Qdrant runs in a single-process embedded mode, with the model cache and versioned snapshots under **.gallery/**. The [product requirements](specs/gallery-index-rag.md) record the three PRD rounds.

The project’s software is available under the [MIT license](LICENSE). The museum assets and bundled fonts retain their respective licenses.
