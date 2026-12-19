# Changelog

## 4.0.3

### Fixed

- `chat.completions.create` now streams from the first request. The Codex backend rejects non-streaming requests with HTTP 400 ("Stream must be set to true"), so every call used to send one wasted request before retrying as a stream. Results are assembled from the stream exactly as the retry did, so callers get the same completion from one request instead of two
- `AsyncClient.chat.completions.create` (and `aparse`, `arun_tools`) failed with that 400 on every call, since the async path had no streaming retry. It now streams too

### Known

- `responses.create` without `stream=True` still sends a non-streaming request, which the Codex backend rejects. Use `responses.stream` or the chat completions surface

## 4.0.2

### Fixed

- OAuth login now always prints the authorization URL alongside the "Opening browser" message, so the link is available to copy on Linux/macOS when the browser does not open automatically

## 4.0.1

### Changed

- Renamed PyPI distribution from `oauth-codex` to `flowalto-oauth`
- Python import name (`oauth_codex`) is unchanged

## 4.0.0

### Breaking

- Removed the legacy generate-first surface: `generate`, `agenerate`, `stream`, `astream`
- Removed `authenticate_on_init`
- Removed internal legacy modules and compatibility storage implementation from the package
- Removed module-level proxy usage such as `oauth_codex.responses.create(...)`

### Added

- Added `Client.authenticate()` and `AsyncClient.authenticate()` as the supported public OAuth entrypoints
- Exposed `client.vector_stores.file_batches`
- Standardized the package around the resource-style `Client` / `AsyncClient` surface

### Changed

- Updated README, docs, examples, and migration guides to match the 4.0 API
- Version metadata is now single-sourced from `src/oauth_codex/_version.py`
- Added CI for test, build, and wheel smoke validation on push and pull request
- Hardened tag-driven PyPI publish validation with changelog, version, test, build, and wheel smoke gates

## 3.2.3

### Fixed

- Updated `client.beta.chat.completions.run_tools`/`arun_tools` to follow modern Responses API tool loop semantics
- Tool execution rounds now submit `function_call_output` items with `call_id` and carry `previous_response_id` across rounds
