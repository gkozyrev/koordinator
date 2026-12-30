# AI providers

Koordinator can run without an external model. **Settings → AI providers** controls server-side model calls for the selected project. **Connect your AI** connects an individual MCP client and grants no model credentials.

## Add a provider

1. Open **AI providers → Set up DeepSeek or Ollama** as an organization administrator with write access to the project. The example uses your organization key and project slug.
2. On the server, merge the relevant profiles into the private JSON file referenced by `KOORDINATOR_PROVIDERS`. Keep that file outside the checkout, readable only by the operator and portal process. Mount it read-only for packaged installations. Keep credentials out of browser fields, terminal arguments, messages and logs.
3. Refresh the settings page. Select a model for each operation and save. Adding an `ai` profile alone makes no calls. Profiles cannot be shared across projects through the UI.
4. To verify a connection, use a nonsensitive sample and check **Usage this month**. A real request can incur charges. The settings page itself does not contact providers.

Example with placeholders. Keep only the profiles you need. Replace the sample rates with your contracted USD prices per million input and output tokens. Rates below are illustrative and are not a price quote.

```json
{
  "ORG_KEY": {
    "main": {
      "ai": {
        "flash": {
          "provider": "deepseek",
          "token": "REPLACE_IN_PRIVATE_FILE",
          "operations": ["files", "vision", "classification", "search"],
          "max_chars": 6000,
          "max_tokens": 500,
          "input_usd": "1.00",
          "output_usd": "2.00"
        },
        "local": {
          "provider": "ollama",
          "model": "YOUR_LOCAL_MODEL",
          "operations": ["classification", "files"],
          "input_usd": 0,
          "output_usd": 0
        },
        "vectors": {
          "provider": "compatible",
          "url": "https://provider.example/v1/embeddings",
          "model": "YOUR_EMBEDDING_MODEL",
          "token": "REPLACE_IN_PRIVATE_FILE",
          "operations": ["embeddings"]
        }
      }
    }
  }
}
```

For Compose, merge the following fields into the coordinator service, keeping existing settings and volumes. Ensure uid 1000 can read the file.

```yaml
services:
  coordinator:
    environment:
      KOORDINATOR_PROVIDERS: /run/secrets/providers.json
    volumes:
      - /srv/koordinator/providers.json:/run/secrets/providers.json:ro
```

DeepSeek uses [Chat Completions](https://api-docs.deepseek.com/) with `deepseek-flash`, [JSON output](https://api-docs.deepseek.com/guides/json_mode) and [thinking disabled](https://api-docs.deepseek.com/guides/thinking_mode). Check the [model and price table](https://api-docs.deepseek.com/quick_start/pricing) before configuring rates. Use a distinct embedding profile. Ollama defaults to the OpenAI-compatible API at 127.0.0.1:11434. In a container that address refers to the container itself. A compatible endpoint requires an exact URL and model, with an optional bearer token. Use HTTPS for remote calls. Redirects are disabled.

The existing `models` section remains supported. Its active profiles appear as `legacy-<operation>` and retain their previous default routing until the administrator saves explicit selections. Switching embedding profiles creates a separate vector space. Reprocess the relevant materials to populate the new space.

## Privacy and activation

- **Disabled** blocks server model calls. Local text extraction, keyword tags and ordinary search remain available.
- **Local only** accepts endpoints at localhost or 127.0.0.1. Verify independently that the local service does not forward data. An external selection fails closed. No fallback provider is used.
- **Approved providers** permits the selected project profiles. Owners can further restrict their own work contexts. The gateway checks upstream contexts of derived results and existing source restrictions. Administrators do not receive access to private contexts through these settings.
- Drive still requires enabled formats, AI permission for the format and the author's explicit request. See [Drive processing](STORAGE.md#project-indexing). The text limit applies to Drive text, not images or memory fragments. The vision route receives the whole image.
- Memory classification receives the fragments and categories for LLM and hybrid operations. Embedding receives opted-in material or the semantic query. Ranking runs locally on authorized vectors. Ordinary search does not call the embedding provider. See [work contexts](MEMORY.md).
- Changes govern subsequent requests, including jobs still waiting in the queue. They cannot recall sent data. Previously generated results retain their source access checks.

## Project search

**Search project** works locally without an AI profile. It ranks the original phrase above related phrases and searches active and archived tasks, questions, decisions, findings, document versions, indexed file versions and the latest accessible memory fragments. Russian and English word forms, titles, IDs and tags are searchable. Filter by source or page through 25 results at a time. Opening a Drive result selects the matching version and checks access again.

For optional AI expansion, add `search` to an existing chat profile's operations, then select that profile under **Settings → AI providers → Project query expansion**. The caller must select **Expand with AI** when searching. The selected model receives the query with instructions to suggest up to four synonyms, paraphrases or translations. The query itself may contain sensitive data. Results, file contents and project metadata stay on the server. No embedding model is needed for this operation. Existing memory vector search is separate.

The project model policy and budget apply. A failed request falls back to local search and displays a notice. Paging reuses the visible alternatives and checks current permissions again. No result cache is shared between users.

MCP tool `project_search` takes `project`, `query`, optional `source` (task, document, file, memory, question, decision or finding) and `offset`. Pass the returned `next` as the next offset. MCP runs locally, respects memory delegation and omits Drive for agent accounts.

Project migration 017 builds full-text indexes for existing documents, extracted file bodies and memory fragments. Allow time and disk space for index creation during upgrades. It does not retrieve original objects from storage or send material to a provider.

## Usage and optional budget

The portal aggregates requests by operation, profile and model for the UTC month. The ledger contains no file names, prompts, completions or keys. An administrator sees totals including activity on private materials. Tokens come from the provider's usage field. A missing count means unknown. A failed request records a transport or response failure. A successful response can still fail downstream content validation.

Leave the budget blank for no application spending limit. With a budget, every route needs rates and chat requests need an output limit. A missing price on earlier calls in the same month also prevents a reliable budget check. Zero rates are supported for self-hosted services. Concurrent requests reserve estimated cost in a serialized project transaction. The estimate uses request bytes plus framing and the maximum output length. Reported token counts replace that estimate when available. Failed, interrupted and unreported requests retain their estimate. Retries count separately.

The budget is an application estimate. Provider tokenization, image pricing, cached input, time-of-day rates and taxes may change the actual bill. Use provider-side spending controls for a billing guarantee.
