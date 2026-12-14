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

## Requesty AI Gateway (separate adapter)

Requesty is handled independently from OpenRouter, Gemini, and generic OpenAI-compatible endpoints. Its documented inference Base URL is `https://router.requesty.ai/v1`; SIFO reads its chat catalogue from `GET /v1/models`. Requesty's model response publishes `input_price`, `output_price`, optional threshold-based `pricing`, `context_window`, and capability metadata. SIFO classifies each Requesty model from those Requesty-specific price fields and the official [Requesty Free Models catalogue](https://docs.requesty.ai/features/free-models), rather than applying OpenRouter's `:free` suffix rules or another provider's pricing schema.

Requesty's documented Free Models page currently lists 13 zero-token-price models and applies organization-wide request limits (200/day for new organizations; 1,000/day for paying organizations). These limits are shared across the Free Models catalogue. SIFO refreshes the model list from the Requesty endpoint and keeps unknown-price models out of automatic Free/Paid selection.

A Requesty API key does not encode a distinct "free key" or "premium key" tier. The same gateway key can route to free and paid models, subject to model access, organization limits, and available billing. Auto mode therefore selects only models with verified zero pricing. Paid models require an explicit Paid selection; an unknown price is never silently treated as free.

Requesty and several unrelated services use keys beginning with `sk-`. SIFO does not guess Requesty from that prefix or from `/v1/models` alone, because Requesty's documented model-list endpoint can return public models when the request is unauthenticated. Select **Requesty** explicitly in the provider selector. During profile verification, SIFO performs one minimal completion against a zero-price Free model to confirm that the credential actually authenticates; a 401/403 is an authentication failure, while a 429 means the Free request quota prevented verification and is not misreported as a definitely invalid key.

## Groq API key detection and plan-safe model selection

Groq API keys use the gsk_ format shown in Groq's official security guidance. SIFO recognizes that prefix for automatic provider detection, then authenticates the exact key against Groq's documented GET https://api.groq.com/openai/v1/models endpoint using Authorization: Bearer. Chat requests use Groq's OpenAI-compatible base URL, https://api.groq.com/openai/v1, and the /chat/completions endpoint.

The authenticated Models API verifies that the key can access the current model catalogue; it does not expose the organization billing plan or per-model prices. SIFO filters inactive and non-chat model IDs (such as Whisper, Orpheus, transcription, embedding and prompt-guard models) out of the chat picker. Therefore Auto must not claim that the key itself is a Free or Paid key. Auto filters selectable models to SIFO's maintained allowlist of chat models listed in Groq's official Free Plan Limits. The profile reports the billing tier as unconfirmed and displays the limitation. Verify the actual organization plan in Groq Console before assuming usage is free. Selecting Free or Paid explicitly remains a user confirmation; Paid selection can incur token charges.

The catalogue refresh is read-only and does not send a billable test completion. An HTTP 401 means Groq rejected the key, 403 indicates access/permission restrictions, and 429 indicates a rate-limit condition rather than proof that the key is invalid. Groq's organization-level limits are visible in Console and can change independently of the key.

## Provider tier and model-price verification

OpenRouter uses the same API key for both free and paid models. SIFO classifies model variants from the live `GET /api/v1/models` catalogue: only model IDs ending in `:free` (and the `openrouter/free` router) are treated as guaranteed free variants. A model with zero prompt and completion token prices but without the `:free` suffix is shown separately because OpenRouter documents that such a model can still require a funded account. Auto-connect chooses a guaranteed-free variant and never silently defaults to a billable model. The model catalogue is refreshed from OpenRouter when requested; it is not inferred from the key prefix.

Gemini API keys are project credentials and do not encode whether the project is on the Free or Paid billing tier. The Gemini `models.list` response lists model IDs and supported generation methods, but does not return the project's billing tier or a per-model free-tier entitlement. Therefore SIFO cannot honestly identify a Gemini key as Free/Paid from its string or the model-list response alone. Auto-connect uses a model documented as available on the Free Tier (currently `gemini-3.8-flash` where listed) and refuses to guess a paid-only default. A profile verification reports the Gemini billing tier as unknown; check the project's tier and model access in Google AI Studio before deliberately selecting a paid-only model. Never interpret a successful `models.list` response as proof that every listed model is free or billable-free.

Provider tier information is not the same as API-key validity. A key may authenticate successfully while a selected model is unavailable to that project, restricted by quota, or billable. SIFO's connection check should report these states separately rather than relabeling the key itself as a "free key" or "premium key".

## Cloudflare Workers AI (User API Token / Account API Token)

Cloudflare credentials are not generic OpenAI API keys. SIFO supports scoped Cloudflare **User API Tokens** (`cfut_...`) and **Account API Tokens** (`cfat_...`) for Workers AI. Older, unprefixed 40-character alphanumeric API tokens are also accepted when **Cloudflare Workers AI** is selected manually. The Global API Key format (`cfk_...`) is not accepted in the token-only field because it requires the account email and the legacy `X-Auth-Key` header; create a scoped API token instead.

1. Prefer Cloudflare's **Workers AI API Token** template. For least privilege, the native inference endpoint accepts **Workers AI Read** or **Workers AI Write**. To read the model catalogue, use **Workers AI Metadata Read**, **Workers AI Read**, or **Workers AI Write**. A Metadata Read-only token can discover models but cannot run inference. Use only the permissions required by the operations you enable.
2. Copy the 32-character hexadecimal **Account ID** from the Cloudflare account Overview page.
3. In **Detektor AI Universal** or **Tambah AI dari API key**, paste the token and fill in the Cloudflare Account ID. Select **Cloudflare Workers AI** when using an older unprefixed token.
4. SIFO verifies token type using the correct read-only endpoint: `GET /user/tokens/verify` for a User API Token (`cfut_...`) and `GET /accounts/{account_id}/tokens/verify` for an Account API Token (`cfat_...`). Older unprefixed tokens are checked against both routes. It then reads the account model catalogue from `GET /accounts/{account_id}/ai/models/search?task=Text%20Generation`. Catalogue detection does not spend inference neurons.
5. Chat inference now uses Cloudflare's native **Run model** API, `POST https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_name}`, with the selected `@cf/...` model ID in the URL. SIFO sends the documented Messages payload (role/content history, optional tools and `max_tokens`) and reads the native `result.response` / `result.tool_calls` response. Cloudflare's native Messages API defaults to 256 output tokens; SIFO sets a 2,048-token chat budget so normal answers are not silently clipped at that default. The explicit access probe remains capped at 64 tokens. This keeps Cloudflare-specific protocol handling out of the other OpenAI-compatible providers.

The token string does not disclose the account's Workers plan or neuron balance. Auto therefore uses Cloudflare's published pricing rules: models documented as requiring a paid billing method are excluded, while other active Text Generation models are candidates for the shared Workers Free allocation. The default preference is `@cf/google/gemma-4-26b-a4b-it`, then `@cf/qwen/qwen3.8-27b`, then `@cf/zai-org/glm-4.7-flash`; if none appears in the live catalogue, SIFO selects the first active Free-eligible Text Generation model. Workers Free includes 10,000 Neurons per day across the account; it is not an unlimited per-model quota.

A 401 means the token was rejected, revoked, expired, or sent through the wrong token-verification route. A 403 on model search usually indicates a permission/scope or account-access issue. A 403 during inference may indicate a model that requires Workers Paid (Cloudflare error 5035), or insufficient Workers AI permissions. A 404 can indicate an incorrect Account ID, endpoint, or retired/unavailable Model ID. SIFO surfaces Cloudflare's `errors[]` code and message in these cases. Do not send a scoped Cloudflare token using `X-Auth-Key`; use `Authorization: Bearer <token>`.

Official references:
- [Cloudflare token formats and token verification](https://developers.cloudflare.com/fundamentals/api/get-started/token-formats/)
- [Workers AI model search and accepted token permissions](https://developers.cloudflare.com/api/ai/models/methods/list/)
- [Workers AI native Run model API and request schema](https://developers.cloudflare.com/api/ai/methods/run-model/)
- [Workers AI OpenAI-compatible Chat Completions](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/)

## Multiple custom OpenAI-compatible profiles

An administrator can save up to 100 named endpoint profiles in **Pengaturan → Custom AI Models / Hubungkan AI API lain**. Each profile stores its own Base URL, API key, model ID and optional discovered model list. One profile is active at a time. Ollama and the local LiteLLM proxy remain available independently.

1. Give the profile a display label.
2. Enter the API base URL, for example `https://gateway.example/v1`.
3. Enter the exact model ID expected by that server.
4. Enter the API key.
5. Save the profile, then activate it when ready. The manager can add, activate and delete profiles. Use the model-discovery action to populate models where the endpoint supports `GET /models`.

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

For most generic OpenAI-compatible profiles, the test sends one short prompt with an 8-token maximum and a 25-second request timeout and checks for a non-empty `choices` array. Cloudflare Workers AI is tested separately through its native Run model endpoint with the full SIFO tool schema and a 64-token output cap; it checks the native `result.response` / `result.tool_calls` result. Both are billable inference probes, not load tests or guarantees that every later request will succeed.

### Current limitations

- Up to 100 named profiles can be stored; only one Custom AI profile is active at a time.
- Profiles can be added, activated and deleted. In-place editing is not currently provided; add a replacement profile instead.
- Custom-provider failover across saved profiles is not implemented.
- The custom model ID is entered manually.
- Provider/model selection is global for all authenticated users.
- The connection test requires outbound network access for hosted providers.
