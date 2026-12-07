# The local model architecture: containers, model seats and how every model call is made

## In plain words

IA Next Local is a research and writing assistant that runs only on this one computer. It never sends a question to a paid AI service on the internet, and the code blocks any attempt to do so. The "brains" are open-weight models, which are AI model files anyone may download and run. A program called Ollama, running on the computer itself, loads those files onto the graphics card and answers questions. The app lives in a small sealed box called a Docker container and talks to Ollama, to a picture engine called ComfyUI, and to a few helper boxes. Because one graphics card can only hold one large model at a time, the app keeps a queue so that only one model call or one picture uses the card at any moment.

## Where this lives

| File | What it does |
|---|---|
| `ia-next-local.compose.yml` | Defines the four containers, three networks, one data volume, the mounts and the environment variables. |
| `Dockerfile` | Builds the app image: Python 3.11, the `ia_next` and `web` folders, a non-root user, uvicorn on port 9460. |
| `ia_next/config.py` | Every setting: model ids, the `SEATS` table, context floors, the list of paid hosts that must never be called. |
| `ia_next/providers.py` | Every language-model call. Holds the guard, `chat()`, seat resolution, context sizing, streaming, the `Ledger`, the speed watch, JSON repair. |
| `ia_next/lanes.py` | Three queues ("lanes"): studio, card and network. Decides who may use the graphics card now. |
| `ia_next/modelserver.py` | Checks that a new Ollama version still behaves the way the app needs. |
| `ia_next/health.py` | Checks each service the app depends on and says what is down and what that disables. |
| `ia_next/localhic.py` | Answers, on this machine, the HiC routes that would use a paid model inside HiC: source guides (`_guide`, `_library_text`), uploads (`_parse_upload`, `read_office`), themes, speech, documents. Refuses the rest. |
| `ia_next/hic.py` | Keeps HiC's route names as the call surface. Sends each request to the render container, `localpacks.intercept` or `localhic.intercept`; `_forward` refuses anything else, so nothing reaches HiC. |
| `ia_next/localmedia.py` | Pictures and video through ComfyUI. |
| `ia_next/localspeech.py` | Spoken audio (Kokoro or Piper) and speech-to-text (faster-whisper). |
| `ia_next/prompts.py` | One fixed prompt order so the model server can reuse its cached reading of a prompt. |
| `ia_next/chunking.py` | Cuts text into passages sized for the embedding model. |
| `scripts/start_all.ps1` | Starts Ollama, the picture engine and the containers, in that order. |
| `scripts/pull_models.ps1` | Downloads the language models into Ollama's store. |
| `scripts/start_image_engine.ps1` | Starts ComfyUI on port 8189 and restarts it when it sits idle holding graphics memory. |
| `scripts/calibrate_tokens.py` | Measures characters per token for each model. |

## The containers: what runs where

The compose file `ia-next-local.compose.yml` defines a compose project named `ia-next-local` with four containers. Ollama and ComfyUI are not containers. They run on the Windows host, and the app reaches them through `host.docker.internal`.

| Container | Image | Job | Published port | Networks |
|---|---|---|---|---|
| `ia-next-local` | `ia-next-local:0.1` (built from `Dockerfile`) | The FastAPI app and the page | `127.0.0.1:9460` only | `ia-next-local-net`, `ia-next-local-render`, `ia-next-local-reader` |
| `ia-next-local-render` | `ia-next-local-render:0.1` (built from `./render`) | Runs model-written pages in Chromium for screenshots and exports | none | `ia-next-local-render` |
| `ia-next-local-reader` | `ia-next-local-reader:0.1` (built from `./reader`) | A browser that opens public pages a plain fetch cannot read | none | `ia-next-local-reader` |
| `ia-next-local-search` | `searxng/searxng:latest` | SearXNG, a self-hosted search engine front end | none | `ia-next-local-net` |

### The three networks

The compose file defines three Docker networks. `ia-next-local-net` joins the app and the search container. `ia-next-local-render` is marked `internal: true`, so the render container has no route to the internet. `ia-next-local-reader` is not internal, because the reader must reach public web pages. The render and reader containers are both `read_only: true` with `tmpfs` for `/tmp` and their home folder, hold no keys and mount no volume. The render container has `shm_size: "512m"` and the reader `shm_size: "1g"`.

### The data volume and the read-only mounts

The app container has one writable volume, `ia-next-local-data`, mounted at `/data`. The SQLite database (`/data/ia_next.sqlite3`), engagements (`/data/engagements`), memory (`/data/memory`), spoken audio (`/data/speech`), the token calibration file and the Ollama contract file all live there. Every other mount is read-only:

| Host path | Container path | Why |
|---|---|---|
| `D:/nxt-ai-capabilities/local/models/piper` | `/models/speech/piper` | Piper voices. |
| `D:/ia-next-local-models/piper` | `/models/speech/piper-extra` | More Piper voices. |
| `D:/ia-next-local-models/kokoro` | `/models/speech/kokoro` | Kokoro speech model files. |
| `${IA_NEXT_HF_CACHE}` or the user's `.cache/huggingface` | `/models/hf` | The Hugging Face cache (faster-whisper weights). |
| `D:/ia-next-local-models/whisper` | `/models/whisper` | Whisper large-v3 weights for video transcription. |
| `D:/ia-next-local-models/host-probe` | `/host-probe` | The host GPU probe's reading, used by scheduled work. |

### Environment variables: no provider key reaches the container

The compose file has no `env_file` line. It passes a fixed list of variables by name. None of them is a model provider key.

| Variable | Value | Meaning |
|---|---|---|
| `IA_NEXT_PORT` | `9460` | The app's port. |
| `IA_NEXT_DATA` | `/data` | Where data is stored. |
| `IA_NEXT_HOST_DIR` | the worktree path on the host | Shown in the Scheduled work panel. |
| `IA_NEXT_OLLAMA_URL` | `http://host.docker.internal:11434` | Ollama on the host. |
| `IA_NEXT_SEARCH_URL` | `http://ia-next-local-search:8080` | SearXNG. |
| `IA_NEXT_RENDER_URL` | `http://ia-next-local-render:9500` | The page renderer. |
| `IA_NEXT_READER_URL` | `http://ia-next-local-reader:9510` | The deep reader's browser. |
| `IA_NEXT_COMFY_URL` | `http://host.docker.internal:8189` | The picture and video engine. |
| `IA_NEXT_SPEECH_DIR` | `/models/speech` | Speech voices. |
| `IA_NEXT_WHISPER_DIR`, `IA_NEXT_WHISPER_MODEL` | `/models/whisper`, `large-v3` | Video transcription weights. |
| `HF_HOME`, `HF_HUB_OFFLINE` | `/models/hf`, `1` | The Hugging Face library reads its cache and never downloads. |
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | from this checkout's own `.env`, empty by default | Free Reddit application credentials. |
| `MARGINALIA_API_KEY`, `BRAVE_API_KEY` | empty by default | Optional search key slots. Off while empty. |

Compose fills the Reddit and search names above from the `.env` beside the compose file, IA Next Local's own (git ignores it; since 5 Dec 2026 it holds only those four keys, copied once from the suite's file). Nothing else from it reaches a container. Run natively, `scripts/start_native.ps1` reads the same file into the app's environment and sets the native addresses: Ollama 11434, search 8891, renderer 9501, reader 9511 and the picture engine 8189, all on 127.0.0.1.

### The Dockerfile

The `Dockerfile` starts from `python:3.11-slim`, installs `requirements.txt`, copies `ia_next` and `web` into `/app`, creates the user `ianext` with uid 10001, gives that user `/data`, and starts `uvicorn ia_next.app:app --host 0.0.0.0 --port 9460`. The code is baked into the image, so a code change needs a rebuild. The container's health check opens `http://127.0.0.1:9460/health` every 30 seconds. `extra_hosts` maps `host.docker.internal` to `host-gateway` so the app can reach the host.

## The models and the seats: which model does which job

A "seat" is a named job slot, such as `analysis` or `artifact`. `config.SEATS` maps each seat to a `primary` model, a `secondary` model and a `chain`. The chain is the order of models tried when the wanted one is not installed. Code asks for `config.SEATS["analysis"]["primary"]` and never hard-codes a model id.

### The model ids

| Constant in `config.py` | Ollama model id | Publisher (`config.vendor_of`) |
|---|---|---|
| `QWEN` | `qwen3.8:27b-q4_K_M` | alibaba |
| `QWEN_SMALL` | `qwen3.8:27b-ud-iq4_xs` (the same model in a smaller file, about 14 GB) | alibaba |
| `NEMOTRON` | `hf.co/ggml-org/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-GGUF:Q4_0` | nvidia |
| `ORNITH` | `hf.co/ornith-ai/Ornith-1.5-35B-A3B-GGUF:Q4_K_M` | ornith |
| `MINICPM` | `hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M` | openbmb |
| `QWEN_9B` | `qwen3.5:9b` | alibaba |
| `QWEN_4B` | `qwen3:4b` | alibaba |
| (in `localrank.MODEL`) | `qwen3-embedding:0.6b` | embedding model, not a seat |

### The seat table

| Seat | Primary | Secondary | Chain (tried in order) |
|---|---|---|---|
| `orchestration` | Qwen | Nemotron | Qwen, Qwen small, Nemotron, Qwen 9B |
| `search` | Qwen | Qwen small | Qwen, Qwen small, Qwen 9B |
| `artifact` | Qwen | Qwen small | Qwen, Qwen small, Qwen 9B |
| `analysis` | Qwen | Nemotron | Qwen, Qwen small, Qwen 9B |
| `vision` | Qwen | Qwen 9B | Qwen, Qwen small, Qwen 9B |
| `fast` | MiniCPM | MiniCPM | MiniCPM, Qwen 4B, Qwen 9B |
| `prototype` | Ornith | Qwen | Ornith, Qwen, Qwen small |
| `verifier` | Nemotron | Qwen | Nemotron, Qwen, Qwen small, Qwen 9B |
| `image` | `comfyui:moss-image-sft` | `comfyui:sd3.5-large` | (no chain: ComfyUI, not Ollama) |
| `video` | `comfyui:kandinsky-6.0-lite-distill` | none | (no chain) |
| `deep_reasoning` | Qwen | Nemotron | Qwen, Qwen small. Dormant. |
| `research` | Qwen | Nemotron | Qwen, Qwen small. Dormant. |

`config.DORMANT_SEATS = ("deep_reasoning", "research")` names the two seats no code reads. Nothing loads them and the deep health check does not wait on them.

Qwen fills the conversation seat and the writing seats on purpose. A comment in `config.py` records the owner's decision of 23 November: with one resident model, chat and the studio share the same loaded file, so no time is lost swapping two 18 GB models on one card.

### Table: job, seat, model, fallback

This table lists which seat and model each job uses, taken from the `config.SEATS[...]` references in the code. "Fallback" is the next installed model in the seat's chain. Any job on Qwen also has the slow-card fallback to Qwen small described later.

| Job | Module | Seat | Model | Fallback |
|---|---|---|---|---|
| Conversation turns, tool calls, conversation compaction | `agent.py` | `orchestration` | Qwen | Qwen small, Nemotron, Qwen 9B |
| Answering a question about held evidence | `answers.py` | `orchestration` | Qwen | same chain; runs on the processor when the model is not loaded and the studio is busy |
| Greetings and small talk | `smalltalk.py` | `orchestration`, or `fast` on the processor when the studio is busy | Qwen or MiniCPM | chain of the seat used |
| Web answers | `webanswer.py` | `orchestration`, or `fast` on the processor | Qwen or MiniCPM | chain of the seat used |
| Memory review and merging ("dreaming") | `dreaming.py` | `orchestration` | Qwen | orchestration chain |
| Voice rules and voice rewrites | `voice.py` | `orchestration`; a rewrite uses `fast` when the studio is busy | Qwen or MiniCPM | chain of the seat used |
| Research Lead: search planning, grounded search | `studio.py`, `localsearch.grounded` | `search` | Qwen | Qwen small, Qwen 9B |
| Analyst: findings from sources | `studio.py` | `analysis` | Qwen | Qwen small, Qwen 9B |
| Relevance judge | `relevance.py` | `analysis` | Qwen | Qwen small, Qwen 9B |
| Theme naming and grouping | `themes.py` | `analysis` | Qwen | Qwen small, Qwen 9B |
| Transcript Analyst, Table Analyst, Social Analyst, Journey Cartographer, Information Designer (diagrams) | `transcripts.py`, `datatable.py`, `social.py`, `journey.py`, `diagram.py` | `analysis` | Qwen | Qwen small, Qwen 9B |
| Writer: reports and documents | `studio.py`, `localwriter.py`, `localartifact.py` | `artifact` | Qwen | Qwen small, Qwen 9B |
| Deck Composer and deck studio | `deck.py`, `deckstudio.py` | `artifact` | Qwen | Qwen small, Qwen 9B |
| Journey map, study aids, career documents, audio scripts | `journeymap.py`, `localstudy.py`, `career.py`, `audio.py` | `artifact` | Qwen | Qwen small, Qwen 9B |
| Drafting new specialist instructions | `improve.py`, `skills.py` | `artifact` | Qwen | Qwen small, Qwen 9B |
| Prototyper: writes the prototype code | `prototype.py` | `prototype` | Ornith | Qwen, Qwen small |
| Creative Director: the prototype's design brief | `prototype.py` | `artifact` | Qwen | Qwen small, Qwen 9B |
| Verifier: independent review of a draft | `verify.judge_model_for` | `verifier` | Nemotron when the author is not an nvidia model, else the seat's secondary (Qwen) | Qwen, Qwen small, Qwen 9B |
| Source guides (HiC route answered locally) | `localhic._guide` | `fast` | MiniCPM | Qwen 4B, Qwen 9B |
| Data pack choice, Library summaries, the small reviewer | `hic.py`, `library.py`, `reviewer.py` | `fast` (secondary) | MiniCPM | Qwen 4B, Qwen 9B |
| Query rephrasing and passage scoring for the second brain | `secondbrain.py` | `fast` | MiniCPM | Qwen 4B, Qwen 9B |
| Sub-agents | `subagent.py` | `fast` by default | MiniCPM | Qwen 4B, Qwen 9B |
| Reading pictures and scanned PDF pages | `localhic._read_image` | `vision` | Qwen | Qwen small, Qwen 9B (must report the `vision` capability) |
| Still pictures | `localmedia.image` | `image` | MOSS-Image-SFT in ComfyUI | Stable Diffusion 3.5 Large in ComfyUI |
| Five-second video clips with sound | `localmedia.video` | `video` | Kandinsky 6.0 Lite Distill in ComfyUI | none: the request fails with a plain message |
| Embeddings for relevance, themes, the Library | `localrank.embed`, `localhic._embed` | none | `qwen3-embedding:0.6b` | none |
| Spoken audio | `localspeech.dialogue` | none | Kokoro on the processor | Piper voices |
| Speech to text | `localspeech.transcribe`, `videotranscript.py` | none | faster-whisper on the processor (large-v3 for video) | published captions, for video |

### Verifier independence is by publisher

`config.vendor_of(model)` returns the publisher of a model's weights from its name: "nemotron" gives `nvidia`, "qwen" gives `alibaba`, "ornith" gives `ornith`, "minicpm" gives `openbmb`. `verify.judge_model_for(author_model)` returns the verifier seat's primary (Nemotron) when its publisher differs from the author's, and the secondary otherwise. For a prototype, two models are involved (Qwen writes the design brief and Ornith builds), so `prototype.py` picks the first model in the verifier chain whose publisher is neither. Screenshots go only to an installed vision model that is independent in the same way. When there is none, the pixel review is recorded as pending.

## The guard: how the build refuses every paid model host

The guard is the code in `providers.py` that stops any request to a paid model API. It works in three layers.

1. No key exists. `config.py` sets `ANTHROPIC_API_KEY = GEMINI_API_KEY = OPENAI_API_KEY = ""` and reads none from the environment. The compose file passes none. `GET /health` reports `provider_keys_present` as all false.
2. `providers._install_guard()` runs when `providers` is imported. It replaces `httpx.Client.send` and `httpx.AsyncClient.send` with wrapped versions. Every request made through `httpx`, from any module in the process, first goes through `providers._refuse(url)`.
3. `_refuse` reads the host name of the URL. If it equals, or is a subdomain of, any entry in `config.METERED_HOSTS`, it raises `ProviderError` with the text "IA Next Local refused a request to <host>: this build makes no call to a paid model API". The request never leaves the process.

`config.METERED_HOSTS` holds eight hosts: `api.anthropic.com`, `api.openai.com`, `generativelanguage.googleapis.com`, `api.elevenlabs.io`, `api.replicate.com`, `api.deepseek.com`, `openai.azure.com`, `aiplatform.googleapis.com`.

The guard is installed once. A flag on the class, `httpx.Client._ia_local_guard`, stops a second install.

## How one model call is made: providers.chat step by step

`providers.chat(model, system, messages, ledger, max_tokens, tools, json_schema, effort, images, need)` is the single function that sends a language-model call to Ollama's `/api/chat`. It returns `(text, usage, Response)`. The functions `claude`, `openai_text` and `gemini_generate` keep the names and return shapes of the paid build's functions so every specialist calls them unchanged. All three end in `chat`. `gemini_generate(search=True)` goes to `localsearch.grounded`, which asks the model for search queries and runs them through SearXNG.

The steps, in order:

1. **Yield check.** If a `YIELD_IF` callable is set and returns true, `chat` raises `Yielded` before it asks for the card.
2. **Message conversion.** `_to_ollama` turns the Messages-shaped input (content blocks of type `text`, `image`, `tool_use`, `tool_result`) into Ollama's chat messages. Thinking blocks from earlier turns are not replayed. `_tools` turns tool definitions into Ollama function definitions.
3. **Capabilities needed.** Tools add the need `"tools"`. Any image adds the need `"vision"`.
4. **Seat resolution.** `resolve(model, need)` picks the installed model that will answer (see the next section). Unless the call runs on the processor, `_fast_enough` may swap a slow model for its smaller file.
5. **Size estimate.** The prompt's characters are counted. JSON text (tools and tool calls) is counted separately. Each image adds 3,000 characters to the count.
6. **Thinking.** `think` is true only when the model reports the `thinking` capability and `effort` is `high`, `xhigh` or `max`. When it is true, `THINK_ALLOWANCE = 4000` tokens are added to the reply allowance.
7. **Context window.** `fit_resident` chooses `num_ctx` and `num_predict` (see the context section).
8. **Request body.** The body carries `stream: False`, `keep_alive`, `truncate: False`, and options `num_ctx`, `num_predict`, `temperature: 0.2` and `seed`. `think` is sent only to models with the thinking capability. `format` carries the JSON schema when one is given. A call on the processor adds `num_gpu: 0`.
9. **The card lane.** `_post` takes `lanes.card(...)` unless the call runs on the processor. The kind is `"writer"` when the answering model is the artifact seat's primary and `"other_model"` otherwise. The holder is the ledger's task id. The call's clock starts after the card is free.
10. **Room on the card.** `_room()` asks the picture engine to release graphics memory. If the model is not loaded, `make_room_for` releases idle models first and `_note_load_wait` starts a 90-second watch.
11. **The HTTP call.** The call streams when a progress callback, a text-stream callback or a yield callable is set. Otherwise it is one POST with a one-hour read timeout and a 15-second connect timeout.
12. **Retries for size.** A too-long prompt, a reply cut short, cut JSON and a cut tool call each get one more try with more room (see below).
13. **Reply conversion.** `strip_thinking` removes reasoning text. Tool calls become `tool_use` blocks with ids of the form `toolu_local_<ms>_<i>`. `stop_reason` is `tool_use`, `max_tokens` or `end_turn`.
14. **Metering.** A `Usage` record is filled from Ollama's counts and added to the ledger.

### Seat resolution: which installed model answers

Seat resolution is how a wanted model id becomes the model that really answers. `providers.installed()` reads `/api/tags` from Ollama and caches the names for 60 seconds. `providers.capabilities(model)` reads `/api/show` and caches the model's capability set (such as `vision`, `tools`, `thinking`).

`providers.resolve(model, need)` builds an order: the wanted model first if it is installed, then the rest of its chain. `_chain_for(model)` finds the chain of the first seat whose primary is that model, else the first seat whose chain contains it, else the artifact chain. The first model in the order that is installed and has every needed capability answers. If none qualifies, `resolve` raises `ProviderError` with "no installed local model can answer for <model>; run scripts/pull_models.ps1".

A substitution is never silent. The first time a pair (wanted, answered) occurs, `resolve` writes the event `local_model_substituted` with the reason "not installed" or "lacks <capability>". The set `_TOLD` keeps it to once per pair per process. `store.note_model(used)` updates the running step's card so it names the model that is answering.

### Context window sizing and growth

The context window (`num_ctx`) is how many tokens the model can hold at once: the prompt plus the reply. Ollama reloads a model whenever a request asks for a different `num_ctx`, and a reload drops the model's prompt cache. So the code keeps each model at one fixed window whenever it can.

- `config.CTX_FLOOR` gives each model its resident window: 32,768 for Qwen, Qwen small, Nemotron and Ornith; 16,384 for Qwen 9B, Qwen 4B and MiniCPM.
- `providers.prompt_tokens(chars, model, json_chars)` estimates tokens. Plain text is counted at the model's measured characters per token (`config.CHARS_PER_TOKEN`: 4.09 for Qwen, 4.10 for Nemotron, 4.25 for MiniCPM) with a tenth spare. JSON is counted at `CHARS_PER_TOKEN_JSON = 2.9`, also with a tenth spare. A model with no measurement is counted at three characters per token.
- `providers.context_for(chars, max_tokens, model, json_chars)` computes the need as prompt tokens, plus the reply allowance capped at 12,000, plus a margin of 512, and never less than the model's floor. It returns the first step in `_CTX_STEPS = (16384, 32768, 65536, 131072)` that holds the need and is no larger than `config.MAX_CTX` (65,536 by default). If no step fits, it raises `ProviderError` telling the person to use fewer or shorter sources or raise `IA_NEXT_MAX_CTX`.
- `providers.fit_resident(chars, predict, model, json_chars)` keeps the resident window when it can. If the prompt plus at least `RESIDENT_MIN_REPLY = 4000` tokens of reply fit in the floor, the call stays at the floor and the reply limit is cut to the room left. Otherwise the call gets the larger window from `context_for`.

Three things can grow the window after the first try:

1. **The server says the prompt is too long.** The body carries `truncate: False`, so Ollama answers HTTP 400 "request (N tokens) exceeds the available context size" and never cuts the prompt. `chat` reads N with the pattern `_TOO_LONG`, raises `_TooLong`, and sends the call once more at the first step that holds N plus the reply room. A second refusal raises `ProviderError`.
2. **The reply ran out of room in the resident window.** If the call kept the resident window, the reply ended with `done_reason: "length"` and there were no tool calls, the call is sent once more at the window `context_for` gives, with the full reply allowance. The event `model_window_grown` records the old and new sizes.
3. **A cut structured reply or tool call.** See the next section.

`LAST_CTX` remembers the window the conversation model's last call on the card used, so a background reload brings it back at the same size.

### JSON schema replies and their repair

A JSON schema reply is a reply that must match a given JSON shape. `chat` sends the schema to Ollama in the `format` field, and Ollama constrains the output to it.

If a schema reply ends with `done_reason: "length"`, it is not valid JSON. `chat` doubles `num_predict` (up to `MAX_PREDICT = 32000`), grows `num_ctx` if needed, and asks once more. It never returns a truncated reply as if it were whole.

A tool call that ends with `done_reason: "length"` may parse while incomplete. `chat` asks once more with twice the room. If the second reply is also cut, the tool calls are removed, the text "(The reply was cut off before its tool call was complete, so the call was not made.)" is added, and the event `tool_call_truncated` is written.

Callers parse replies with `providers.parse_json(text)`. It tolerates a fenced code block, takes the text from the first `{` to the last `}`, and calls `json.loads`. If that fails, `providers.repair_json` walks the text character by character, tracks open brackets and strings, and closes the object at the last complete value. A key with no value yet, and a dangling comma or colon, are dropped. Work that was fully written is kept. If nothing complete remains, it raises `ValueError`.

### Streaming, live progress and live text

Streaming is when the reply arrives piece by piece. `chat` streams (`_post_streaming`) when any of three context variables is set:

| Context variable | Set by | Effect |
|---|---|---|
| `providers.PROGRESS` | `store.stage` and step nodes in `store.py` | Every `PROGRESS_EVERY = 3.0` seconds the callback hears how many pieces have been written, so a long write shows progress on its card. |
| `providers.STREAM_TEXT` | `agent.py` (`live_writer`) | Every `STREAM_TEXT_EVERY = 0.5` seconds the callback hears the reply's text so far, with thinking stripped. The chat shows the answer while it is written. |
| `providers.YIELD_IF` | `skills.py` during a held-out test of new instructions | The stream can be stopped mid-reply (next section). |

The streamed pieces are joined into the same reply shape a non-streamed call returns. The final line from Ollama carries the token counts.

### YIELD_IF and Yielded: background work gives the card back

`YIELD_IF` is a context variable holding a callable that answers "does the person need the model now?". Background work sets it. `skills.py` sets it for every model call in a held-out test of new specialist instructions.

A call made under `YIELD_IF` checks three times: at the start of `chat`, again after it gets the card, and about once a second while streaming (`YIELD_CHECK_SECONDS = 1.0`). When the callable returns true, the code raises `providers.Yielded`. Leaving the streaming block closes the connection, and Ollama stops generating when its client goes. The caller catches `Yielded` and starts the work again later. A comment records the reason: a deck plan replay once held the card for over ten minutes while a chat question waited behind it.

### Seeds: why runs repeat

Every call samples with `temperature: 0.2` and a fixed seed. `providers.SEED` is a context variable with default 7, so the same prompt gives the same reply on a repeat run. `providers.seed_as(n)` changes the seed for the length of a `with` block. `skills.py` uses seed 8 for a repeat run when it measures run-to-run variation, because two runs with one seed are identical by construction and the variation would read as zero.

### Thinking handling

Thinking is a model's private reasoning before its answer. The request sends `think: true` only when the model has the `thinking` capability and effort is `high`, `xhigh` or `max`. Otherwise it sends `think: false` to such models.

`providers.strip_thinking(text)` cleans the reply. It removes any complete `<think>...</think>` block. If a stray `</think>` remains (the model's template opened the tag and the server could not split it out), only the text after the last `</think>` is kept. This fixed a case where a greeting was shown twice with a literal `</think>` between the copies.

### keep_alive: how long a model stays in memory

`providers.keep_alive(model)` returns `-1` for the orchestration seat's primary (Qwen), which tells Ollama to keep it loaded with no time limit. Every other model gets `config.KEEP_ALIVE`, `"2h"` by default. The embedding model uses its own `localrank.EMBED_KEEP = "10m"`.

Because the picture engine and other large models can push Qwen off the card, three mechanisms bring it back:

- `providers.ready_soon(reason, delay)` starts a background thread. It waits (up to five minutes, checking every 5 seconds) until `lanes.snapshot()` shows nothing making and no card call running or waiting. If the model is not loaded, it asks the picture engine to release memory, takes the card lane as holder `"ready"`, and sends an empty prompt to `/api/generate` at the window in `LAST_CTX` or the floor. It writes the event `model_ready` or `model_ready_failed`.
- `app._startup` calls `ready_soon("the app started", delay=8.0)`. `lanes.studio` calls it when the studio goes quiet.
- `providers.keep_ready_watch()` checks every 600 seconds and calls `ready_soon` when the conversation model is not in memory.

Setting `IA_NEXT_KEEP_READY=0` turns all three off.

### make_room_for: releasing idle models before a load

`providers.make_room_for(model)` runs before a call to a model that is not loaded. It reads `/api/ps` from Ollama. It releases every loaded model except the wanted one and the pinned conversation model. The embedding model is released first, after waiting up to 30 seconds for any embedding batch in flight (`lanes.embeds_running()`). A release is a request with `keep_alive: 0`. The function writes the event `models_released_for_load` and a line on the step's card: "making room on the graphics card for <model>: released <names>".

The comment above it records the cause: on 26 November a call to MiniCPM waited 23 minutes with no error because Ollama judged that it would not fit beside the pinned Qwen and the busy embedding model, and neither was ever released.

`_note_load_wait(model, done)` starts a watcher thread. If the load is still waiting after `LOAD_WAIT_NOTE = 90` seconds, it files a papercut and writes the event `model_load_waiting` listing each resident model and its size in GB.

`_room()` handles the other tenant of the card. It calls `localmedia.make_room()`, which asks ComfyUI to free its memory and waits up to 75 seconds. If the engine still holds memory, the event `gpu_shared` records how many GB.

### The speed watch: a slow card moves work to the smaller file

The speed watch detects when another program holds graphics memory. Ollama reports a model as fully on the card even when the driver has spilled part of it into slower shared memory, so the only honest signal is the generation rate.

`providers._note_speed(model, tokens, seconds, on_processor)` records tokens per second for every call on the card. A reply of fewer than `config.SLOW_MIN_TOKENS = 60` tokens is recorded and not judged. A rate below `config.SLOW_TOKENS_PER_SECOND = 10` marks the model slow for `config.SLOW_HOLD_SECONDS = 900` seconds. If `config.SMALLER` names a smaller file for the model (`QWEN` maps to `QWEN_SMALL`) and it is installed, that becomes the fallback and the larger file is unloaded so the two never sit on the card together. The event `model_slow` is written once per slow period.

`providers._fast_enough(model)` returns the fallback while the hold lasts. When the hold ends, it unloads the fallback and the larger file is tried again.

`providers.slow_factor()` tells the planner how much longer work will take: 1.0 on a healthy card, otherwise `NORMAL_TPS / measured rate`, capped at 4. `NORMAL_TPS` is 28 by default and the rate must be newer than `RATE_FRESH_SECONDS = 900`. `plan.py` multiplies its time estimates by this.

### Running on the processor

`providers.ON_PROCESSOR` is a context variable. When it is true, the call sends `num_gpu: 0`, takes no card lane, skips the slow-model swap and is not counted by the speed watch. `smalltalk.py`, `webanswer.py` and `blindpairs.py` set it and use the `fast` seat's small model when the studio is busy, so a short reply does not wait behind a long write. `answers.py` sets it when the studio is busy and the conversation model is not loaded.

### The Ledger: every call is metered at zero cost

A `providers.Usage` record holds the answering model, input and output tokens, seconds, `sent_tokens`, `tokens_per_second`, `load_seconds`, `prompt_seconds` and `num_ctx`. Its `usd` property always returns 0.0.

A `providers.Ledger` collects the calls of one task. `Ledger.add(u)` appends the record, calls `record_spend`, checks the budget, and calls `store.check_stop(task_id)`, which raises `TaskStopped` if the person pressed Stop. So Stop takes effect after the call in flight. The budget (`config.TASK_SPEND_APPROVAL_USD`, 3.00) can never trip, because every call costs 0.00.

`record_spend` writes one row to the SQLite table `spend` with columns `ts`, `model`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `usd`, `seconds`, `cache_write_tokens`, `label`, `sent_tokens`, `load_seconds`, `prompt_seconds`, `num_ctx` and `trace`. The label is the task id or the purpose. It also appends the model to the `ANSWERED` list of the running step, so a step's card names the model that really wrote it.

`providers.cache_report(label)` summarises one task: calls, model loads (a call with `load_seconds` above one second), prompt tokens sent, prompt tokens evaluated afresh, the share reused from the prompt cache, the context sizes used and totals by model. Ollama reports the whole prompt as `prompt_eval_count` even when part came from its cache, so reuse is inferred from time: a call's `prompt_seconds` against the model's full evaluation rate, which is the median rate of calls that had just loaded the model.

`providers.openai_image` meters a picture the same way, with the engine name as the model, and holds `lanes.card("image")` while the picture is made.

## The three lanes: how work shares one graphics card

`lanes.py` defines three queues so that work does not collide on the card.

### The studio lane

The studio lane limits how many pieces of making work (a report, a deck, a prototype) run at once. `lanes.STUDIO_SLOTS` is 1 by default. A comment records the measurement: with two slots, a deck and a journey map made side by side took 17.2 and 14.0 minutes, against 9.2 and 5.3 one after the other, because the model server keeps one prompt cache.

`plan.py` enters `lanes.studio(family, on_wait, seconds)` for each making step. `lanes.family_of(tool)` returns `"prototype"` for prototype work and `"writer"` for everything else. Work of a different family waits for the studio to empty. Among waiting work, the shortest goes first: `lanes.typical(tool)` reads `TYPICAL_SECONDS` (audio 90, themes 120, report 130, prototype 300, journey 320, artifact 400, deck 560, default 300). Each piece also sleeps at the door for `min(8, seconds / 70)` seconds so shorter work that arrives a moment later still goes first. While a step waits, its plan card says "Waiting for the studio: other work is using this machine's graphics card."

### The card lane

The card lane allows one generating call or one picture at a time. `lanes.card(kind, holder)` is the context manager every model call, picture and embedding batch enters.

- `CARD_GB` is 24. `COST_GB` gives what each kind holds: writer 18.5, other_model 19.5, small 3.0, image 12.0, embed 1.5.
- `_fits(kind)` allows only one non-embedding call at a time. An embedding batch may run beside a call when the total stays within `CARD_GB`.
- The card stays with the piece of work that is writing. After a call ends, its holder has `HOLD_SECONDS = 2.0` to ask again before anyone else is let in. This keeps a stepped writer's shared prompt opening in the model server's cache.
- `lanes.URGENT` is a context variable. A call made with it set goes to the front of the line. `answers.py` sets it for a reader's question about a source while research runs.
- `lanes.model_call_active()` is true while a language-model call holds or waits for the card. Background embedding pauses for it.

### The network lane

The network lane, `lanes.network()`, is a semaphore with `NETWORK_SLOTS = 12`. Page reads in `studio.py` take it. They run side by side and never wait for the card.

`lanes.snapshot()` reports who holds each lane and how long work has waited. `GET /api/lanes` returns it.

## The prompt order that lets the model server reuse its work

`prompts.py` fixes one prompt order for every stepped writer, because Ollama reuses its cached reading of a prompt up to the first byte that differs. `prompts.material_block(corpus)` wraps the evidence in `<material>` tags. `prompts.head(corpus, **fields)` puts the material first, then the task's fixed fields sorted by name, with empty ones left out. `prompts.step(head_text, instruction)` appends the step's own instruction last. Nothing that changes between steps, and nothing time-dependent, may come before the step instruction. The module's comment gives the measurement: a 1,819-token prompt sent again was evaluated in 0.005 seconds instead of 0.306.

## How text is cut into passages: chunking.py

`chunking.chunk(text)` cuts a document into passages for retrieval and returns a list of `{"text", "section"}` in document order. A passage is built from whole paragraphs up to `TARGET = 1400` characters, which is about 350 tokens and fits inside the embedding model's window of 2,048 tokens (`localrank.EMBED_OPTIONS`). A heading starts a new passage and stays with the text under it. A paragraph longer than `MAX_CHARS = 1800` is split at sentence ends only, and each piece after the first repeats the last sentence of the piece before it. A sentence longer than `MAX_CHARS` is split at the last space, never inside a word. A tail shorter than `MIN_CHARS = 250` joins the passage before it when both are in the same section.

## The model server check: modelserver.py

`modelserver.py` checks that Ollama still keeps two behaviours the app depends on, each time Ollama's version changes. The trigger was 26 November: Ollama updated itself to 0.40.18, and the new version silently cut any prompt longer than the window (3,011 tokens became 514) unless the request said `truncate: false`.

`modelserver.check(force, idle)` reads `/api/version`. If the version equals the one saved in `/data/ollama_contract.json` and `force` is false, or the machine is busy, it does nothing. Otherwise it creates a visible task of kind `model_check` and runs `probe()`:

- `refuses_long`: the probe picks a chat model that is already loaded, at its own window, and sends a prompt of about 2,000 tokens more than the window with `truncate: false` and `num_predict: 1`. An HTTP 200 means the prompt was cut, which is a failure. Any other status means it was refused, which is the wanted behaviour.
- `keeps_window`: after the probe, `/api/ps` must show the model at the same `context_length`.

The probe never loads or reloads a model. If no chat model is loaded, the check is skipped. The result is saved with `ok`, the version and the previous version. Events `ollama_version_changed` and `ollama_contract_checked` are written. A broken behaviour files a papercut. `modelserver.health_note()` feeds the result to the health check. The scheduler (`schedule.py`) runs the check as background work when nothing in the foreground is busy.

## The deep health check: health.py

`health.deep(force)` checks each service the app depends on and returns `{ok, checked_at, services, down}`. Each service row has `name`, `ok`, `detail` and `disables`, in plain words. The result is cached for `CACHE_SECONDS = 20`. Each HTTP check has a 4-second timeout. A check that throws is reported as failed, never raised.

| Check name | What it tests | What an outage disables |
|---|---|---|
| `models` | Ollama answers `/api/tags`; the primary of every seat that is not dormant and not a ComfyUI seat is installed; the saved Ollama contract is not broken | Every written artifact and the chat |
| `pictures` | ComfyUI answers `/system_stats` | Persona and journey photographs, deck pictures, infographic illustrations |
| `renderer` | The render container answers `/health` | PDF, PowerPoint and picture downloads; prototype screenshots |
| `search` | SearXNG answers `/healthz` or `/` | Web research, the gap analysis's web step |
| `embedder` | Ollama lists the Library's embedding model (`librarysearch.EMBED_MODEL`) | Meaning search in the Library; new passages wait for a vector and are found by words meanwhile |
| `transcription` | Whisper large-v3 weights are present | Video and long-recording transcription |
| `speed` | No model is marked slow by the speed watch | The speed of every report, deck and document |

The embedder check reports "N passages in the Library, M waiting for a vector". Its result holds for 300 seconds when it passes and 60 seconds when it fails.

## How HiC's route names are answered here: localhic.py

HiC is the larger research system on the same machine. Its proxy has routes that cost nothing (source collectors, the wiki, the diagram renderer, the PowerPoint exporters) and routes that call paid models. Until 3 Dec 2026 IA Next Local used the free routes and answered or refused the paid ones. On 3 Dec the owner asked "Why do we have to be coupled to HiC's containers?", and the free routes moved here too: data packs to `localpacks`, the renderer and exporters to the render container, the second brain to the Library. IA Next Local now never calls HiC.

Every call still goes through `hic._call(method, path, timeout, **kw)` with HiC's route names. A render route goes to the render container. Otherwise the request is offered to `localpacks.intercept`, then to `localhic.intercept(method, path, kw, forward)`. If `intercept` returns a value, that value is the answer. If it raises `localhic.Refused`, `hic._call` raises `HicUnavailable` with the reason. If nothing answers, `hic._forward` raises `HicUnavailable("IA Next Local does not call HiC, and nothing here answers <method> <path>")`.

`localhic.PAID_PREFIXES` lists the paths that can reach a paid model inside HiC: `/api/sources/guide`, `/api/parse-upload`, `/api/topic-model/`, `/api/tts/`, `/api/jobs`, `/api/artifact/`, `/api/journey-map/`, `/api/ai/anthropic`, `/api/ai/gemini`, `/api/ai/openai`, `/api/ai/image`, `/api/ai/illustration`, `/api/transcribe`.

| HiC route | What HiC would use | What answers here |
|---|---|---|
| `POST /api/sources/guide` | Gemini | `_guide`: takes the source's text from the request, or reads the page from the Library (`_library_text`: a `lib/` pointer, or an old wiki path through `library_meta.wiki_path`), then the `fast` seat writes a summary, key topics and three questions with a JSON schema. A source under 200 characters gets an error instead. |
| `POST /api/parse-upload` | Gemini vision for pictures and scanned PDFs | `_parse_upload`: a picture is read by the `vision` seat. A PDF's text layer is read with PyMuPDF. A scanned PDF (under 40 characters of text) is rendered page by page at 130 dpi and read by the vision seat, up to 20 pages. Word, PowerPoint and Excel files are read by `read_office` (python-docx with tables, python-pptx with tables and notes, openpyxl up to 5,000 rows); JSON and XML are decoded. An older `.doc`, `.ppt` or `.xls` gets "this older Office format is not read here; save it as .docx, .pptx or .xlsx and add it again". |
| `POST /api/topic-model/analyze` | Claude and Gemini for labels | `_topics_start`: clustering on this machine. Embeddings from `qwen3-embedding:0.6b`, UMAP with seed 42, then HDBSCAN (`topics`) or two rounds of k-means (`topics_two_level`, when `levels` is 2 or more). Term weights from TF-IDF. Runs as a local job. |
| `GET /api/topic-model/status/<id>` | (job status) | `_job` reads the local job. |
| `POST /api/tts/dialogue` | ElevenLabs or OpenAI speech | `localspeech.dialogue`. |
| `POST /api/jobs` with `op` = `/api/artifact/generate` | Claude or Gemini | `_artifact_start`: `localartifact.generate` writes the document with the local author. Any other `op` is refused. |
| `GET /api/jobs/local_<id>` | (job status) | `_job` reads the local job. |
| `GET /api/telemetry/events` for a run id starting `ia-next-` | (cost rows) | One row: cost 0.0, model "local". |
| Any other path under `PAID_PREFIXES` | a paid model | Refused: "IA Next Local refused HiC route <path>: it can call a paid model". |

Local jobs are kept in memory in `localhic._JOBS`, run on a daemon thread, and are dropped after six hours. If the app restarts, a job id is no longer known and its status says "this local job is not known (the service restarted); start it again".

## Pictures and video: localmedia.py

Pictures and video come from a dedicated ComfyUI on the host at port 8189. ComfyUI is a program that runs image and video models from a fixed graph of steps. A request sets only the prompt and the size. The graph is fixed in code.

### Still pictures

`localmedia.image(prompt, size, negative)` returns PNG bytes and the engine name.

1. `available(wait=90)` waits up to `ENGINE_WAIT = 90` seconds for the engine, because its start script may be restarting it. If it does not answer, a `ProviderError` says pictures are not set up and that nothing was sent to a paid image service.
2. The size is scaled so the longer side is at most 1,344 pixels and both sides are multiples of 16.
3. `moss_ready()` checks, at most every ten minutes, that the engine lists the three MOSS-Image files: `moss_image_sft_bf16.safetensors`, `qwen3.5_9b_w4a8_gptq.safetensors` and `flux2-vae_small.safetensors`. Setting `IA_NEXT_IMAGE_MODEL` to `sd35` turns MOSS off.
4. With MOSS ready, `_moss_graph` runs: `MOSS_STEPS = 14` sampler steps, CFG 2.5, sampler `er_sde`, seed 7. The engine name is `comfyui:moss-image-sft`.
5. If MOSS fails or is not ready, `_graph` runs Stable Diffusion 3.5 Large (`sd3.5_large_fp8_scaled.safetensors`, 28 steps, CFG 4.5, sampler `dpmpp_2m`, seed 7). A failure of MOSS writes the event `local_model_substituted`.

`_run` first calls `_free_language_models()`, which unloads Ollama's models, largest first, until the picture's 12 GB fits in the 24 GB budget. It then queues the graph at `/prompt`, polls `/history/<id>` every 3 seconds for up to 15 minutes, fetches the saved file from `/view`, and asks the engine to free its memory at `/free`.

### Video

`localmedia.video(video_caption, audio_caption, seed)` makes one clip with Kandinsky 6.0 Lite Distill: 5 seconds, 864 by 480, 121 frames at 24 frames a second, with sound, 10 sampler steps, CFG 1.0. It waits up to 40 minutes. `inspect_video` decodes the file with PyAV before it is returned. A clip with no audio stream, a sound peak under 0.003, or a length more than 0.25 seconds off 5 seconds is refused with a `ProviderError`.

## Voices and transcription: localspeech.py

`localspeech.dialogue(turns, slug)` makes spoken audio on the processor inside the app container. If the Kokoro files (`kokoro-v1.0.onnx` and `voices-v1.0.bin`) are in `/models/speech/kokoro`, Kokoro speaks, and speakers are given the voices `af_heart`, `am_michael`, `af_bella` and `am_fenrir` in turn. Otherwise Piper speaks, preferring the voices `en_US-lessac-medium` and `en_US-ryan-medium`. Each turn is followed by a pause of 0.2 seconds for a short line (under 60 characters) and 0.38 seconds otherwise. The audio is encoded to MP3 at 96 kbit/s with `lameenc` and saved under `/data/speech/<slug>.mp3`. The reply carries `url: "local:<path>"`, the voices used, `provider` ("kokoro (local)" or "piper (local)") and `cost_usd: 0.0`. If no voice is installed, a `ProviderError` says so.

`localspeech.transcribe(path, size="small")` turns speech into timed text with faster-whisper on the processor (`device="cpu"`, `compute_type="int8"`). Video transcription in `videotranscript.py` uses the Whisper large-v3 weights mounted at `/models/whisper`.

## The start scripts

### scripts/start_all.ps1

`start_all.ps1` starts everything in order and is safe to run again. Each part is started only when it is not already answering.

1. Ollama: if `http://127.0.0.1:11434/api/tags` does not answer, it starts `ollama app.exe` and waits up to 60 seconds. After a reboot, Ollama does not start by itself.
2. The picture and video engine: if `http://127.0.0.1:8189/system_stats` does not answer, it starts `start_image_engine.ps1` in its own minimized window and waits up to 120 seconds.
3. The app: natively by default (`start_native.ps1`, which also keeps the WSL distribution running for the renderer, reader and search); with `-Docker`, `docker compose -f ia-next-local.compose.yml up -d`. Then it waits up to 90 seconds for `http://127.0.0.1:9460/health`.

It then prints which of three things are up: Ollama, ComfyUI and IA Next Local. HiC is not checked: nothing here needs it.

### scripts/pull_models.ps1

`pull_models.ps1` runs `ollama pull` for six models: Nemotron, Qwen, Qwen small, Ornith, MiniCPM and `qwen3-embedding:0.6b`. It warns when `OLLAMA_MODELS` is not set, because Ollama would then store models under the user profile. It does not pull `qwen3.5:9b` or `qwen3:4b`, which appear only as later entries in the chains.

### scripts/start_image_engine.ps1

`start_image_engine.ps1` runs the ComfyUI portable build in `D:\IA-Next-Runtimes\ComfyUI_windows_portable` with `--listen 127.0.0.1 --port 8189 --disable-all-custom-nodes --whitelist-custom-nodes kandinsky6 --disable-api-nodes --disable-auto-launch`. So the engine is loopback only, loads one extension (the Kandinsky 6 nodes) and loads no paid API nodes.

The script is also a watchdog. Every 5 seconds it reads the engine's held graphics memory and its queue. When the engine has nothing queued and still holds more than 2 GB for 20 seconds, the script kills and restarts it. The reason given in the script: after a video the engine kept about 18 GB and did not give it back when asked.

### scripts/calibrate_tokens.py

`calibrate_tokens.py` measures characters per token, because Ollama has no tokenizer endpoint. It runs inside the app container. For Qwen, Nemotron and MiniCPM it sends three kinds of real text (source prose from engagements, a builder's JSON schema, quoted markdown) with a one-token reply, reads `prompt_eval_count`, and subtracts the count for an empty message. It writes `/data/token_calibration.json` and prints a table. The figures in `config.CHARS_PER_TOKEN` came from this script.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `LOCAL` | `True` | `config.py` | Marks this build as the local one. |
| `PORT` | 9460 (`IA_NEXT_PORT`) | `config.py` | The app's port. |
| `DATA_DIR` | `/data` (`IA_NEXT_DATA`) | `config.py` | Root of all stored data. |
| `OLLAMA_URL` | `http://host.docker.internal:11434` | `config.py` | The model server. |
| `COMFY_URL` | `http://host.docker.internal:8189` | `config.py` | The picture and video engine. |
| `SEARCH_URL` | `http://ia-next-local-search:8080` | `config.py` | SearXNG. |
| `MAX_CTX` | 65,536 (`IA_NEXT_MAX_CTX`) | `config.py` | Largest context a call may ask for. |
| `KEEP_ALIVE` | `2h` (`IA_NEXT_KEEP_ALIVE`) | `config.py` | How long a model other than the conversation model stays loaded. |
| `CTX_FLOOR` | 32,768 or 16,384 by model | `config.py` | Each model's resident context window. |
| `CHARS_PER_TOKEN` | 4.09, 4.10, 4.25 | `config.py` | Token estimate for plain text. |
| `CHARS_PER_TOKEN_JSON` | 2.9 | `config.py` | Token estimate for JSON text. |
| `SLOW_TOKENS_PER_SECOND` | 10 (`IA_NEXT_SLOW_TPS`) | `config.py` | Below this rate a model is marked slow. |
| `SLOW_MIN_TOKENS` | 60 | `config.py` | Shortest reply whose rate is judged. |
| `SLOW_HOLD_SECONDS` | 900 | `config.py` | How long work stays on the smaller file. |
| `SMALLER` | `{QWEN: QWEN_SMALL}` | `config.py` | The smaller file for a slow model. |
| `DORMANT_SEATS` | `deep_reasoning`, `research` | `config.py` | Seats no code reads. |
| `METERED_HOSTS` | eight hosts | `config.py` | Hosts the guard refuses. |
| `TASK_SPEND_APPROVAL_USD` | 3.00 | `config.py` | Ledger limit. Never reached at 0.00 a call. |
| `SESSION_SPEND_LIMIT_USD` | 15.00 | `config.py` | Session limit. Never reached. |
| `DEFAULT_DEPTH` | `fast` (`IA_NEXT_DEPTH`) | `config.py` | Whether the second-publisher reviewer runs by default. |
| `DECK_STEPS`, `REPORT_STEPS`, `DOC_STEPS` | on | `config.py` | Whether decks, reports and documents are written in steps. |
| `_CTX_STEPS` | 16384, 32768, 65536, 131072 | `providers.py` | Allowed context sizes. |
| `RESIDENT_MIN_REPLY` | 4,000 | `providers.py` | Reply room needed to stay at the resident window. |
| `THINK_ALLOWANCE` | 4,000 | `providers.py` | Extra reply tokens when a model thinks. |
| `MAX_PREDICT` | 32,000 | `providers.py` | Largest reply allowance after doubling. |
| `SEED` | 7 | `providers.py` | Sampling seed of every call. |
| `PROGRESS_EVERY` | 3.0 s | `providers.py` | Progress callback interval. |
| `STREAM_TEXT_EVERY` | 0.5 s | `providers.py` | Live text callback interval. |
| `YIELD_CHECK_SECONDS` | 1.0 s | `providers.py` | How often a background stream asks whether to stop. |
| `NORMAL_TPS` | 28 (`IA_NEXT_NORMAL_TPS`) | `providers.py` | The writer's normal rate, for time estimates. |
| `LOAD_WAIT_NOTE` | 90 s | `providers.py` | When a waiting load is reported. |
| `EMBED_MODELS` | `qwen3-embedding:0.6b` | `providers.py` | Released first when room is needed. |
| `IA_NEXT_KEEP_READY` | `1` | environment | `0` turns off background reloading of the conversation model. |
| `STUDIO_SLOTS` | 1 (`IA_NEXT_STUDIO_SLOTS`) | `lanes.py` | Pieces of making work at once. |
| `NETWORK_SLOTS` | 12 (`IA_NEXT_NETWORK_SLOTS`) | `lanes.py` | Page reads at once. |
| `CARD_GB` | 24 (`IA_NEXT_CARD_GB`) | `lanes.py` | The card's memory budget. |
| `COST_GB` | writer 18.5, other_model 19.5, small 3.0, image 12.0, embed 1.5 | `lanes.py` | What each kind of work holds. |
| `HOLD_SECONDS` | 2.0 (`IA_NEXT_CARD_HOLD_SECONDS`) | `lanes.py` | How long the card stays with the last caller. |
| `CACHE_SECONDS` | 20 | `health.py` | How long a deep health result is reused. |
| `EMBEDDER_OK_SECONDS`, `EMBEDDER_DOWN_SECONDS` | 300, 60 | `health.py` | How long the embedder check holds. |
| `CONTRACT_FILE` | `/data/ollama_contract.json` | `modelserver.py` | The saved Ollama check. |
| `MOSS_STEPS` | 14 (`IA_NEXT_MOSS_STEPS`) | `localmedia.py` | Sampler steps for a picture. |
| `ROOM_GB` | 2.0 | `localmedia.py` | The engine is "holding memory" above this. |
| `ENGINE_WAIT` | 90 s | `localmedia.py` | Wait for a restarting engine. |
| `VIDEO_SECONDS`, `VIDEO_FPS`, `VIDEO_FRAMES`, `VIDEO_SIZE` | 5, 24, 121, 864x480 | `localmedia.py` | The shape of a clip. |
| `TARGET`, `MAX_CHARS`, `MIN_CHARS` | 1400, 1800, 250 | `chunking.py` | Passage sizes in characters. |
| `SOURCE_PULL` | 0.7 | `localhic.py` | How much of a source's own centre is removed before theme clustering. |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Says the service is healthy, its version and port, that no provider key is present, and the model server's URL. No model is called. |
| GET | `/health/deep` | Runs `health.deep`. `?force=1` skips the 20-second cache. |
| GET | `/api/lanes` | Returns `lanes.snapshot()`: studio, card and network lanes and wait totals. |
| GET | `/api/seats` | Returns `config.SEATS` and the task spend approval figure. |
| GET | `/api/busy` | Lists everything a restart would end: tasks, plans, approved media, reviews, instruction tests. A rebuild waits until this is empty. |
| GET | `/api/spend` | Calls and cost by day and by model from the `spend` table. Cost is always 0, because `providers.Usage.usd` returns 0.0 for every call. The reply still carries a `note` field that says "models without a published price are metered at a conservative placeholder". That text is kept from IA Next and does not describe this build. |
| GET | `/api/tasks/{tid}/telemetry` | Returns `providers.cache_report(tid)` for one task. |
| GET | `/api/model-server` | Ollama's version and the saved contract. |
| POST | `/api/model-server/check` | Runs `modelserver.check(force=True)`. Answers 409 while foreground work is running. |

## Known limits and failure handling

- **Ollama is not running.** `providers.installed()` raises `ProviderError`: "the local model server (Ollama) is not answering; start Ollama on this machine". After a reboot, Ollama must be started by hand or with `start_all.ps1`.
- **A model is not installed.** The next model in the seat's chain answers and the event `local_model_substituted` is written once. If nothing in the chain is installed, the call fails and points to `scripts/pull_models.ps1`.
- **The prompt is larger than the limit.** A call that needs more than `MAX_CTX` (65,536 tokens) is refused with a message to use fewer or shorter sources. The 131,072 step is reachable only if `IA_NEXT_MAX_CTX` is raised. Past what fits in 24 GB, Ollama places layers in system memory, which is slower.
- **A step takes over an hour.** The read timeout is 3,600 seconds. The error says another program is probably holding graphics memory.
- **Another program holds graphics memory.** The speed watch moves Qwen's work to the smaller file for 15 minutes. The health bar says so. If the smaller file is not installed, the work stays slow and the health check tells the person to close graphics-heavy programs.
- **One card, one call.** Only one generating call or picture runs at a time. A second piece of work waits in the card lane or the studio lane.
- **The small model counts as a large one in the card lane.** `chat` labels a call `"writer"` or `"other_model"`. It never uses the `"small"` kind in `COST_GB`, so a MiniCPM call on the card is budgeted at 19.5 GB and runs alone.
- **The picture engine is down.** `localmedia.image` raises a plain `ProviderError`. Work that wanted a picture goes on without it. Nothing falls back to a paid service.
- **Video has no fallback.** Without the Kandinsky nodes or weights, `localmedia.video` fails with a plain message.
- **HiC is down or not installed.** Nothing changes. Data packs, the second brain, diagrams and PowerPoint export run in IA Next Local's own containers. A route nothing here answers raises `HicUnavailable` from `hic._forward`.
- **Local HiC jobs do not survive a restart.** `localhic._JOBS` is in memory.
- **A scanned PDF is read up to 20 pages.** Later pages are noted as not read.
- **Voices of different sample rates.** In `localspeech.dialogue`, a turn whose voice has a different sample rate from the first is skipped.
- **The guard covers `httpx` only.** `_install_guard` wraps `httpx.Client.send` and `httpx.AsyncClient.send`. The absence of any provider key is the second layer of protection.
- **A rebuild ends work in flight.** The code is baked into the image. Check `GET /api/busy` before rebuilding.

## Questions this chapter answers

**Can IA Next Local spend money on a paid AI service?**
No. No provider key is read or passed to the container, and `providers._install_guard` refuses any `httpx` request to a host in `config.METERED_HOSTS`.

**Which model answers my chat messages?**
The `orchestration` seat's primary, `qwen3.8:27b-q4_K_M`. It is pinned in memory with `keep_alive` of -1.

**Which model writes reports and decks?**
The `artifact` seat's primary, the same Qwen model. Its fallbacks are the smaller Qwen file and then `qwen3.5:9b`.

**Which model builds prototypes?**
Ornith (`hf.co/ornith-ai/Ornith-1.5-35B-A3B-GGUF:Q4_K_M`), the `prototype` seat. Qwen writes the design brief and is the fallback builder.

**Which model checks a draft?**
The `verifier` seat. `verify.judge_model_for` picks Nemotron when the author's publisher is not nvidia, so the checker and the author come from different publishers.

**What is a seat?**
A named job slot in `config.SEATS`, with a primary model, a secondary and a chain of fallbacks. Code asks for a seat, never a model id.

**What happens when a model is not installed?**
`providers.resolve` uses the next installed model in the seat's chain and writes a `local_model_substituted` event once.

**Why does the app keep each model at one context size?**
Ollama reloads a model and drops its prompt cache whenever `num_ctx` changes. `config.CTX_FLOOR` and `providers.fit_resident` keep each model at its resident window unless a call cannot fit.

**What happens when a prompt is too long for the window?**
The request carries `truncate: False`, so Ollama refuses with a 400. `chat` reads the real token count and sends the call once more at the next larger step, up to `MAX_CTX`.

**What happens when a JSON reply is cut off?**
`chat` asks once more with twice the reply room. Callers also use `providers.parse_json`, which calls `repair_json` to close the object at its last complete value.

**Why do two runs of the same prompt give the same reply?**
Every call uses temperature 0.2 and seed 7 (`providers.SEED`). `providers.seed_as` changes the seed only when variation is being measured.

**Why did my work wait for the graphics card?**
`lanes.card` lets one generating call or picture run at a time, and `lanes.studio` lets one piece of making work run at a time (`STUDIO_SLOTS = 1`).

**What does "making room on the graphics card" mean on a step's card?**
`providers.make_room_for` released idle models, the embedding model first, so the wanted model could load. The pinned conversation model is kept.

**Why did the app switch to a smaller model file?**
A call ran below 10 tokens a second, which means another program is holding graphics memory. `_note_speed` moves Qwen's work to `qwen3.8:27b-ud-iq4_xs` for 900 seconds.

**How does background work get out of my way?**
Background calls run under `providers.YIELD_IF`. When the person needs the model, the call raises `Yielded`, closes its stream, and the work starts again later.

**Does IA Next Local still use HiC?**
No. Since 3 Dec 2026 `hic._call` answers every route on this machine (render container, `localpacks`, `localhic`) and `hic._forward` refuses the rest. The pack registry and the diagram renderer were copied once and are IA Next Local's own since 5 Dec 2026 (the copy scripts are deleted), and HiC's wiki pages were copied into the Library on 26 Nov and finished on 5 Dec. Both run modes (native, the main one, and Docker) start with no HiC address at all.

**Which engine makes pictures and video?**
ComfyUI on port 8189. Pictures use MOSS-Image-SFT with Stable Diffusion 3.5 Large as the fallback. Video uses Kandinsky 6.0 Lite Distill.

**Which engine speaks and which one listens?**
Kokoro speaks when its files are installed, otherwise Piper. faster-whisper transcribes on the processor.

**How do I see what is down?**
`GET /health/deep` lists eight checks with what each outage disables. The page reads the same route in `refreshHealth` (`web/app.js`), when it loads and every 60 seconds. The health bar (`#healthBar`) stays hidden while every check passes. When a check fails, the bar shows one row per failed check with its `detail` and "Affects: <what it disables>", plus a "Harness report" link to `/api/harness`. Checks that pass are not listed.

**What happens when Ollama updates itself?**
`modelserver.check` sees the new version, probes that long prompts are still refused and that the model keeps its window, and saves the result to `/data/ollama_contract.json`. A broken behaviour shows on the health bar and files a papercut.

**How do I start everything after a reboot?**
Run `scripts/start_all.ps1`. It starts Ollama, the picture engine and the containers, and reports what answers.

**Where is every model call recorded?**
In the `spend` table of `/data/ia_next.sqlite3`, with model, tokens, seconds, load time, context size and a cost of 0.

**Is it safe to rebuild the container at any time?**
No. A rebuild ends work in flight. `GET /api/busy` must show nothing running first.
