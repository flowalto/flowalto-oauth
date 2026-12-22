# Stream Events

`client.responses.stream(...)` and `await client.responses.stream(...)` yield `ResponseStreamEvent` objects as the backend sends them.

## Fields

- `type: str` - the backend's own Responses API event name, unchanged
- `delta: str | None` - the new text or tool-call arguments, on `*.delta` events
- `error: str | None` - the failure message, on `error` and `response.failed`
- `raw: dict` - the complete event

## Common event types

- `response.created`, `response.in_progress`
- `response.output_item.added`, `response.output_item.done`
- `response.output_text.delta`, `response.output_text.done`
- `response.function_call_arguments.delta`, `response.function_call_arguments.done`
- `response.completed`, `response.incomplete`, `response.failed`
- `error`

A stream ends with `response.completed`, or with `response.incomplete` when the output was cut short, for example by `max_output_tokens`. The full response, including token usage, is in `raw["response"]` on that event.

If the connection drops mid-stream, iteration raises `APIConnectionError`. Events already received cannot be taken back, so the request is retried only when it fails before the first event.
