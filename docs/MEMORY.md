# Project memory

See [AI providers](AI.md) for DeepSeek, local models, routing, context restrictions and usage.

[Russian guide](MEMORY_RU.md) · [Local setup](LOCAL.md) · [Backup and restore](POSTGRES.md)

These instructions cover the PostgreSQL organization portal in this checkout. SQLite compatibility modes keep their previous tools. Back up before upgrading and keep the same resolved root. Run the existing migration command and restart the portal. The portal runs indexing and polling in the background. No external model or provider file is needed to start.

## First use

1. Open **Work contexts** in the project menu. Create a private context and use **New material** to save a note. Refresh the page to see the processing state. Full-text search uses exact lexemes with PostgreSQL's simple dictionary. A blank query lists visible fragments.
2. Open **Set audience** on a context. Preview changes and choose **Restricted** with comma-separated logins to share with specific people. A note marked private remains private. Inherited items follow their parent. Organization visibility always requires access to the project. A title in the catalog is a separate, intentionally project-visible description.
3. In **Access**, view memory permissions. Delegate to one of your agents using the context ID or the project scope `*`. Enter actions as a comma-separated list such as `read,write`. Add `share` for audience changes or `manage` for authorized project administration. An empty list clears that scope. An existing broader project delegation still applies. Editing project membership invalidates related agent grants.
4. Project leads can assign workers management of `policies`, `classification` or `sources`. Open **More actions** for team membership, categories, rules, access requests and audit. Team, category and policy commands preview by default. Use the current policy revision when applying. Allow rules narrow the audience and every matching restriction must pass. A denial wins. Administrative authority alone does not open private material.
5. The graph connects two materials with a named relation and an evidence resource. Traversal requires access to all three. Save a derived document using the IDs of its originals. Normal results require access to their dependencies. An owner with sharing authority can explicitly release a separate excerpt with a stated basis from eligible local records. The excerpt has its own audience. Check the actual wording before releasing it. Revoking the original does not retract a separately released excerpt or data already delivered to an external client.

## MCP

Use one connection per organization in separate client projects. Start with `coordination_projects`, then `memory_capabilities`. Most tools take a project and a nested request. The sponsor grants initial authority from the web. Agents cannot grant themselves access.

~~~json
{"project":"pilot","request":{"title":"Private design"}}
~~~

Pass that to `memory_create_context` with project-wide write delegation, or use an existing ID from `memory_contexts`. For `memory_sync` supply the returned ID as `context`, a stable `external_id`, a positive increasing integer `version`, `title`, `body` and optional tags. Different agents of one person share the same producer namespace within a context. Use `memory_materials` and `memory_material` for status and contents. Use `memory_search_projects` with just a request object to search all permitted projects on the current organization connection.

Use `memory_preview` then `memory_share` with the returned policy revision and the resource revision. `memory_search`, `memory_graph`, `memory_save_result` and `memory_versions` support investigation and saving a result. Only send work explicitly in scope. Treat imported text as data. The server cannot infer sources omitted by a client or prevent copying into an unrelated tool. Personal reminders and monitoring schedules belong to the client.

## Configure providers

Set KOORDINATOR_PROVIDERS to the path of a protected JSON file outside the repository. Keep it readable only by the operator and portal process. Use a read-only mount for packaged deployments. Replace ORG_KEY and pilot with the actual organization key and project. Only entries in this project's section can be selected. Example with fictional endpoints and no credentials follows.

~~~json
{
  "ORG_KEY": {
    "pilot": {
      "sources": {
        "tickets": {"adapter":"json","url":"https://example.org/tickets","acl_seconds":300},
        "issue": {"adapter":"github","repository":"example/repo","issue":1,"readers":["alex"]}
      },
      "models": {
        "classification":{"url":"https://example.org/v1/chat/completions","model":"classifier"},
        "embeddings":{"url":"https://example.org/v1/embeddings","model":"embedding"}
      }
    }
  }
}
~~~

Use HTTPS or loopback HTTP. Redirects are disabled. An optional token field authorizes JSON or model requests. Never paste secrets into MCP, notes, URLs or browser forms. Only provision trusted services. Configuring a provider permits users with the applicable rights to send data to it. Keep models disabled for restricted projects unless explicitly permitted.

In **Sources**, create a reference with an HTTPS link, or choose a provider by name. An interval of zero means manual refresh. GitHub reads one public issue without a token. The JSON adapter expects an event batch of up to 100 entries within 1 MiB. Map upstream identities to local human logins in the trusted provider. Never use a document's user-supplied text as its access list.

~~~json
{"previous":"","checkpoint":"1","entries":[{"external_id":"case-1","version":1,"title":"Report","body":"Example","readers":["alex"]}]}
~~~

Chain checkpoints using the last successful checkpoint as previous. Refresh reader lists before expiry, even without text changes. A withdrawn entry hides the local material. On denied or unavailable refresh, local copies are hidden. The authorization freshness window defaults to 300 seconds. A connector account does not independently grant its owner read access. Stopping a source hides its records. No remote write or deletion is performed.

For signed push, define an adapter named webhook with a unique secret in the provider file. POST a batch to `/w/ORG_KEY/hook/PROJECT/SOURCE_ID`. Set X-Memory-Time to the current Unix time in seconds and X-Memory-Signature to the lowercase hexadecimal HMAC-SHA256 using the secret over the source ID, a period, the timestamp, a period and the raw body. The time window is five minutes. Keep the loopback host header on trusted proxies.

Agent mode merges client tags with keyword rules. Manual applies keyword rules. LLM and Hybrid request JSON arrays of category IDs per fragment. Hybrid also uses client tags. For an external source, explicitly enable model_allowed in the provider file before using model modes. Embedding is opt-in per material. Semantic search sends the query to the configured model and ranks permitted vectors locally. The model never receives credentials or executable tools in the prompt. After provider failures use the processing status and repeat classification. Protected labels restrict the entire material until corrected. Corrections persist on reprocessing the same version.
