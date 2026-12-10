# Quote Assistant Agent

An AI agent that turns a customer's free-text enquiry into a priced quote and a draft reply email, then **pauses for a person to approve it** before anything is sent.

Built with **LangGraph** for the workflow and **Claude** (through the official Anthropic SDK) for the language work. The model provider can be switched with one setting.

## How it works

```
enquiry ─► extract ─┬─► clarify ──────────────► "please send us the missing details" email
                    └─► match ─┬─► no_match ──► "here are the closest options" email
                               └─► price ─► draft ─► approve (human) ─► approved / rejected
```

| Step | Who does it | What happens |
|---|---|---|
| extract | Claude (structured output) | Reads the enquiry into typed fields: product type, material, install type, quantity, postcode, deadline. Unknown fields stay empty; it never guesses. |
| clarify | Claude | If quantity, product type or a valid postcode is missing, drafts a short email asking for it. |
| match | Python | Finds products in `data/products.json`. In-stock items first, then cheapest. |
| price | Python | Quantity discounts, delivery by state, GST and a lead-time check against the deadline. |
| draft | Claude | Writes the quote email using only the calculated figures. |
| approve | A person | The graph pauses (LangGraph `interrupt`). A reviewer approves, rejects or edits the draft. |

**Design choices**
- The model handles language; plain Python handles anything that must be exact (products, prices, dates). So the AI can't invent a price.
- A human approves every quote before it goes to a customer.
- All model calls go through `src/quote_agent/llm.py`, behind a small `LLM` interface. Adding a provider means adding one class there.

## Setup

Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed automatically.

```bash
uv sync
cp .env.example .env
```

Sign in to the Anthropic API with `ant auth login`, or set `ANTHROPIC_API_KEY` in `.env`.

## Run

```bash
uv run --env-file .env quote-agent
```

Press Enter to use the sample enquiry, or paste your own.

Or run the web demo:

```bash
uv run --env-file .env streamlit run app.py
```

## Deploy to Streamlit Community Cloud (free)

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub and click **Create app**.
2. Choose this repository, branch `main` and main file `app.py`.
3. Under **Advanced settings**, choose Python **3.12** and paste your secrets:
   ```toml
   ANTHROPIC_API_KEY = "your-key"
   DEMO_PASSWORD = "choose-a-password"   # optional
   DAILY_LIMIT = "30"                    # optional
   LLM_EFFORT = "low"                    # optional
   ```
4. Click **Deploy**. Pushing to `main` redeploys automatically.

Dependencies install from `requirements.txt`, which is generated from `uv.lock` with
`uv export --no-dev --no-hashes -o requirements.txt`. Re-run it after changing dependencies.

The `Dockerfile` runs the same demo on any Docker host (port 7860).

Set a monthly spend limit in the Anthropic Console before sharing a public link.

## Tests

The tests use a fake model, so they run offline and cost nothing.

```bash
uv run pytest
```

## Switching models

| Setting | Options |
|---|---|
| `LLM_PROVIDER` | `anthropic` (default), `bedrock` (Claude on Amazon Bedrock, e.g. `ap-southeast-2` to keep data in Australia) |
| `LLM_MODEL` | `claude-opus-5-5` (default), or e.g. `claude-sonnet-5-5` for lower cost |
| `LLM_EFFORT` | `low`, `medium` (default), `high` |

## Roadmap

- [ ] Ollama provider for fully local, private runs
- [ ] Retrieval (RAG) over product spec sheets with PostgreSQL + pgvector
- [ ] Scrape public product pages into the catalogue
- [ ] Web UI for the approval step
- [ ] Evaluation set: sample enquiries with expected extractions, scored automatically
- [ ] Send approved emails

The product catalogue is made-up sample data.
