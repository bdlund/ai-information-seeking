# AI and Information Seeking

Static site (GitHub Pages) with an automatically updated reading list from OpenAlex.

## Setup
1. Create a public repository named `ai-information-seeking` under the bdlund account.
2. Upload everything in this folder (including the hidden `.github` folder) to the `main` branch.
3. Settings > Secrets and variables > Actions > New repository secret: name `OPENALEX_API_KEY`, value = your (newly generated) OpenAlex key. Never put the key in a file.
4. Settings > Actions > General > Workflow permissions: choose "Read and write permissions".
5. Settings > Pages: Source "Deploy from a branch", branch `main`, folder `/ (root)`.
6. Actions tab > "Weekly update" > Run workflow. Check the log for "Seeds resolved: 9" and "FOUNDATION CHECK FAILED" lines.

## Tuning (edit `config.json`)
- `exclude_dois`: hide an off-topic item. `pin_dois`: force an item to the top.
- `activity_terms`, `tech_terms`, `exclude_title_regex`: change the search.
- `data/insights.json`: add reviewed synthesis text per cluster id (e.g. {"trust": "..."}).
