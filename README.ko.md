[English](README.md) | [한국어](README.ko.md)

# flowalto-oauth

Codex 백엔드를 위한 OAuth PKCE 기반 Python SDK입니다.

## 핵심 특징

- `Client`, `AsyncClient` 기반 리소스형 SDK
- OAuth PKCE 전용 인증과 자동 토큰 갱신
- `chat.completions.create(...)` 및 `responses.create(...)`
- `beta.chat.completions.run_tools(...)`를 통한 callable tool loop 지원

## 설치

```bash
pip install flowalto-oauth
```

Python 3.11 이상이 필요합니다. 이전 import 이름인 `oauth_codex`도 별칭으로 계속 사용할 수 있습니다.

## 빠른 시작

### 동기 클라이언트

```python
from flowalto_oauth import Client

client = Client()
client.authenticate()

completion = client.chat.completions.create(
    model="gpt-6.3-astra",
    messages=[{"role": "user", "content": "flowalto-oauth 안녕"}],
)
print(completion.choices[0].message.content)
```

### 비동기 클라이언트

```python
import asyncio

from flowalto_oauth import AsyncClient


async def main():
    client = AsyncClient()
    await client.authenticate()

    completion = await client.chat.completions.create(
        model="gpt-6.3-astra",
        messages=[{"role": "user", "content": "비동기 호출"}],
    )
    print(completion.choices[0].message.content)


asyncio.run(main())
```

## 인증

이 SDK는 API 키를 지원하지 않고 OAuth PKCE만 사용합니다.

최초 인증 시 SDK가 브라우저에서 로그인 페이지를 열고, 열리지 않을 때를 위해 URL도 출력한 뒤, 브라우저가 `localhost`로 돌아올 때까지 기다립니다. 이후에는 저장된 토큰을 자동으로 재사용하고 만료 시 자동으로 갱신합니다.

```python
client = Client()
client.authenticate()
```

## 주요 API

### Chat Completions

```python
response = client.chat.completions.create(
    model="gpt-6.3-astra",
    messages=[{"role": "user", "content": "정렬 함수를 작성해줘"}],
)
print(response.choices[0].message.content)
```

### Responses 리소스

```python
response = client.responses.create(
    model="gpt-6.3-astra",
    input=[{"role": "user", "content": "다음 코드를 분석해줘"}],
)
print(response.output_text)
```

### 스트리밍

```python
for event in client.responses.stream(
    model="gpt-6.3-astra",
    input=[{"role": "user", "content": "세 단어로 인사해줘"}],
):
    if event.type == "response.output_text.delta" and event.delta:
        print(event.delta, end="", flush=True)
```

### 구조화 출력

```python
from pydantic import BaseModel


class Summary(BaseModel):
    title: str
    score: int


response = client.responses.parse(
    model="gpt-6.3-astra",
    input=[{"role": "user", "content": "title과 score를 가진 JSON을 반환해줘"}],
    response_format=Summary,
)
print(response.parsed)
```

### Tool Loop

```python
def add(a: int, b: int) -> int:
    return a + b


completion = client.beta.chat.completions.run_tools(
    model="gpt-6.3-astra",
    messages=[{"role": "user", "content": "2 + 3은 얼마야?"}],
    tools=[add],
)
print(completion.choices[0].message.content)
```

### 모델과 파라미터

Codex 백엔드는 ChatGPT 계정에서 사용할 수 있는 모델만 제공하며, OpenAI API의 모델 목록과 다릅니다. 목록은 `client.models.list()`로 확인할 수 있습니다. 제공되지 않는 모델을 요청하면 모델 이름이 포함된 400 오류가 발생합니다.

지원하는 파라미터도 OpenAI API보다 적습니다. 다음 Chat Completions 표기는 자동으로 변환됩니다.

| 전달하는 값 | 실제 전송 |
|---|---|
| `response_format` | `text.format` |
| `max_tokens`, `max_completion_tokens` | `max_output_tokens` |
| `reasoning_effort` | `reasoning.effort` |

`temperature`, `top_p`, `stop`, `previous_response_id`처럼 백엔드가 지원하지 않는 파라미터는 조용히 제거되지 않고, 파라미터 이름이 포함된 `BadRequestError`가 발생합니다. 토큰 한도로 출력이 잘리면 `finish_reason`은 `"length"`입니다.

## 제공 네임스페이스

- `client.chat.completions`
- `client.responses`
- `client.models`
- `client.beta.chat.completions` (`client.chat.completions`와 같은 객체)

`AsyncClient`도 같은 네임스페이스를 비동기 방식으로 제공합니다. `parse`와 `run_tools`의 이름은 각각 `aparse`와 `arun_tools`입니다.

## 4.0에서 제거된 표면

- `authenticate_on_init`
- `generate`, `agenerate`, `stream`, `astream`
- 레거시 `OAuthCodexClient`, `AsyncOAuthCodexClient`
- `oauth_codex.responses.create(...)` 같은 모듈 레벨 프록시 호출

## 문서

- 영문 문서: [`docs/en/index.md`](docs/en/index.md)
- 한국어 문서: [`docs/ko/index.md`](docs/ko/index.md)

## 개발

```bash
pip install -e .[dev]
python -m build
```

## 변경 이력

[CHANGELOG.md](CHANGELOG.md)
