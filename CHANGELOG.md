# Changelog

## Unreleased

### Breaking

- The import name is now `flowalto_oauth`, matching the package name. `oauth_codex` still works as an alias for the package and its `auth`, `core_types`, `errors`, `registry`, `store` and `types` modules. Stored logins, the keyring entry and the `CODEX_OAUTH_*` variables are unchanged
- Removed `client.files`, `client.vector_stores`, `client.responses.input_tokens` and `client.models.retrieve`. The Codex backend has none of these endpoints, so every call failed with a 404. To send a file, put it in the message as an `input_file` part
- Removed `with_raw_response` and `with_streaming_response`, and the `Response` and `ResponseStreamEvent` fields that only repeated or never held backend data. Everything the backend sends is in `raw_response` and `raw`
- Removed exception classes the package does not raise
- A response that fails or ends early raises `APIError` instead of `RuntimeError` or `ValueError`

### Added

- `chat.completions` accepts message objects taken from an earlier completion
- `client.chat.completions` has `run_tools` too; `client.beta.chat` is now the same object as `client.chat`

### Fixed

- `responses.stream` yields events as they arrive. It used to wait for the whole response first
- `models.list` works, sync and async
- Tool functions can take Pydantic models. Schemas come from the type annotations, and arguments are converted to them before the call
- API errors show the backend's reason, such as "Unsupported parameter: temperature", and fill `code`, `param` and `type` when the backend sends them
- `parallel_tool_calls=False`, `strict` on a function tool and `detail` on an image are sent instead of being dropped

- `responses.create` and `responses.parse` work without `stream=True`, sync and async. They stream internally and return the assembled `Response`, which now also fills `output_text` and `raw_response`
- Structured output works: `response_format` is sent as `text.format`, the form the Codex backend accepts, in `chat.completions.create`, `chat.completions.parse` and `responses.parse`
- `run_tools` and `arun_tools` resend the whole conversation each round. The backend rejects `previous_response_id`, so any call that used a tool failed on its second round
- `max_tokens` and `max_completion_tokens` are sent as `max_output_tokens`, `reasoning_effort` as `reasoning.effort`, and a Chat Completions style `tool_choice` in the Responses form. Passing two spellings of the same setting raises `ValueError`
- `responses.create` accepts `messages` and a plain string `input`
- Output cut off by the token limit is returned with `finish_reason="length"` instead of raising "No response.completed event found", and a failed response raises with the backend's message
- Documentation and examples use a model the backend currently serves, the stream event names it actually sends and the right install command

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
