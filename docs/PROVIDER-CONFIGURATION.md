# Provider Configuration Guide

## Built-in providers

SIFO ships adapters for Ollama, LiteLLM, OpenAI, Anthropic, Gemini, Groq, DeepSeek, OpenRouter, Mistral and Together. Cloud credentials are read from the server-side `.env`; do not put API keys in browser JavaScript or commit them.

| Provider | Environment variable |
|---|---|
| OpenAI | `OPENAI_API_KEY` |
| Anthropic | `ANTHROPIC_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| Groq | `GROQ_API_KEY` |
| DeepSeek | `DEEPSEEK_API_KEY` |
| OpenRouter | `OPENROUTER_API_KEY` |
| Mistral | `MISTRAL_API_KEY` |
| Together | `TOGETHER_API_KEY` |
| LiteLLM | `LITELLM_API_KEY`, `LITELLM_URL` |

Model discovery queries provider model-list endpoints where supported: OpenAI-compatible `GET /models`, Anthropic `GET /v1/models`, and Gemini `GET /v1beta/models`. If listing is disabled or unavailable, SIFO uses its bundled catalog as a fallback. Ollama models are discovered from its local tags endpoint. A model appearing in a catalog does not guarantee support for every optional feature (such as tool calling, vision, or audio); compatibility depends on the model and provider API. Provider/model selection is global to the SIFO installation, not per user. When Vulkan enforcement is enabled by the installer, both direct local Ollama and the bundled local LiteLLM aliases are checked against the actual Ollama model's VRAM residency; remote Custom AI providers are not misreported as local GPU inference.

## One custom OpenAI-compatible endpoint

An administrator can configure one custom endpoint in **Pengaturan → Hubungkan AI API lain**. Ollama and the existing local LiteLLM proxy remain in the main chat model selector; non-local providers are grouped under **Custom AI Model** in Settings.

1. Give the endpoint a display label.
2. Enter the API base URL, for example `https://gateway.example/v1`.
3. Enter the exact model ID expected by that server.
4. Enter the optional API key.
5. Save the endpoint, then use **Tes koneksi**. It appears in **Custom AI Model**; selecting it there switches the active provider. Saving the endpoint does not change the local Ollama/LiteLLM default.

The custom adapter calls `POST {base_url}/chat/completions` using the OpenAI Chat Completions request/response shape. It does not implement every vendor's native API. A provider that only offers a proprietary protocol must be connected through an OpenAI-compatible gateway or a dedicated adapter.

### URL rules

- Public endpoints must use HTTPS.
- HTTP is accepted only for localhost or private/loopback IP addresses.
- URL credentials, query strings, fragments, whitespace and invalid ports are rejected.
- Enter the base URL, not the full `/chat/completions` URL.

### Secret handling

- API keys are sent to the server only when an administrator saves the form.
- GET configuration responses expose only whether a key is present, never the key value.
- The server writes the key to `.env` using an atomic replacement and file permission `0600`.
- The key is not encrypted at rest. Protect the project directory and server backups.
- Leaving the key field empty preserves the existing key. This form does not currently provide a separate clear-key action.
- Do not paste keys into issues, screenshots, chat logs or Git commits.

### Connection test

The test sends one short prompt with an 8-token maximum and a 25-second request timeout. It verifies an HTTP success response and a non-empty `choices` array. It is a smoke test, not a load test and not a guarantee that every later request will succeed.

### Current limitations

- Only one custom endpoint can be saved at a time.
- No custom endpoint catalog, per-endpoint model discovery, edit/delete of multiple endpoints or custom-provider failover.
- The custom model ID is entered manually.
- Provider/model selection is global for all authenticated users.
- The connection test requires outbound network access for hosted providers.
