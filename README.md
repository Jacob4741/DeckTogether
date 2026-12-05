# DeckTogether

**Good games. Better teammates.** A Python-first hackathon starter for playing traditional card games and reflecting on decisions through Principle Based Management (PBM)-inspired coaching. No affiliation with or endorsement by Koch or the PBM Institute is implied.

## Run locally on Windows (Anaconda Prompt)

1. Unzip the project, then open Anaconda Prompt and `cd` into the extracted `DeckTogether` folder (the folder containing `requirements.txt`).
2. Run the following:

```bash
conda create -n decktogether python=3.12 -y
conda activate decktogether
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

3. Open http://127.0.0.1:8000. Select a game and choose **Play with bots**. No external API keys are needed to play or get a basic post-round report.
4. To test multiplayer, create a private room in one browser tab and join the code in another tab. Click **Start / fill empty seats with AI** in the host tab. Each tab has its own session token. For different laptops on a trusted local network, run with `--host 0.0.0.0`, open the host's LAN IP on the other devices, and add that exact `http://IP:8000` to `FRONTEND_ORIGINS` in `.env`. Windows Firewall may need to allow the port on a private network. Campus Wi-Fi may isolate devices; use a deployed backend if so.

On macOS/Linux, use `cp .env.example .env` instead of `copy`. Windows users can also run `start.bat` from an activated environment. Do not open `index.html` directly as a file; it needs the server.

## Features included

- Four playable four-seat game variants, shared deck and rule validation.
- Private room codes, public matchmaking by game and difficulty, human/AI mixed tables, text chat, reconnection with a browser session token, host start controls.
- Easy, medium, and hard heuristic bots, including teammates. Difficulty is a simple heuristic and not guaranteed to be monotonically stronger in every game.
- Server-authoritative actions and per-seat hand views; no secret hands sent to opposing clients.
- Post-round, game-event-based reflection; optional Gemini generation; learning journal saved locally in the browser.
- Optional ElevenLabs narration for public game events and personal coaching reports, with device speech fallback. Auto narration is opt-in for selected major events. A per-player/per-room 25-request limit protects demo credits; cached events are reused. Voice requests may overlap and the most recent audio is not guaranteed under network delays.
- SQLite event log by default; optional PostgreSQL/Tiger Data connection via `DATABASE_URL`. Completed game events are written with actual event timestamps. This is basic event persistence, not yet a full Tiger Data real-time dashboard or hypertable implementation.

## Game variants and what to expand

All games are **single-round four-player demo variants**, not full tournament implementations. Each has rules visible in the browser.

| Game | Implemented | Next improvements |
|---|---|---|
| Spades | 13 tricks, opposite partners, bidding 1–13, follow suit, trump/broken spades, basic team scoring | Nil bids, bags, multi-hand match, rotating dealer |
| Hearts | 13 tricks, 2 of clubs start, penalty cards, shooting the moon | Passing cards and multi-hand scoring |
| Euchre | 24 cards from a standard deck, 5 tricks, direct trump choice by seat 1, left/right bowers, team scoring | Standard bidding with turned-up card, dealer rotation, loners, match to 10 |
| BS (Cheat) | Single face-down card claims, ranks 2 through A, next-player-only challenges, final claim check | Multi-card claims, challenge windows for all players |

## Sponsor setup

Copy `.env.example` to `.env` in the repository root. Secrets belong **only** in the backend environment. Never put them in `frontend/config.js` or commit them to GitHub.

- Gemini: get an API key from Google AI Studio and choose an available model ID; set `GEMINI_API_KEY` and `GEMINI_MODEL`. The coach sends game events and metrics, not player names or chat messages. If Gemini fails, the rule-based report still works. See https://ai.google.dev/gemini-api/docs
- ElevenLabs: set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID`. Use an authorized voice from your account. Click the game-log Listen button or Listen to feedback to test; enable automatic narration if desired. See https://elevenlabs.io/docs
- Tiger Data: set `DATABASE_URL` to the PostgreSQL connection string from your account. The server creates a `game_events` table at the end of the first completed game. For a stronger sponsor submission, create a hypertable using a proper time column and add a live event ingestion/analytics pipeline. See https://docs.tigerdata.com/
- Mastra: not integrated in this starter. Build a separate TypeScript service with an authenticated endpoint for the coaching workflow; expose a game-history lookup tool, evidence extraction, PBM reflection and feedback generation. Then have `backend/main.py` call it from `/api/report` rather than calling Gemini directly. See https://mastra.ai/docs
- DigitalOcean, Vercel, and GoDaddy: deployment or domain setup is not performed. Use the instructions below.
- Solana: not implemented; optional stretch only if it serves a meaningful use case.
- Koch: provisional PBM-inspired reflection based on observed gameplay. Check the actual challenge prompt and official definitions before submitting. No claim is made that card game results measure personality or actual workplace performance.

## Deploy: DigitalOcean first, Vercel second (optional)

### Simplest live demonstration

Deploy the entire repository to a single DigitalOcean service using the provided `Dockerfile`. It serves both the Python API and static website. The service should listen on port 8000, and must support persistent WebSocket connections. Set `FRONTEND_ORIGINS` to the exact public HTTPS origin of the service, plus any other allowed origins, and set sponsor secrets in the hosting dashboard. Use a single instance/worker because live room state is held in memory. Confirm the `/api/health` response and play a complete game from two different devices.

### Separate Vercel frontend

1. Deploy the backend first and confirm its public HTTPS URL and WebSocket support.
2. Edit `frontend/config.js` to set `window.DECK_API = "https://YOUR-BACKEND-HOST";` (no trailing slash). This is a public base URL, not a secret.
3. Import your GitHub repository into Vercel, set Root Directory to `frontend`, choose Other/no framework, no build command, and use `.` as the output directory if needed.
4. Add the actual Vercel site origin to the backend's `FRONTEND_ORIGINS` setting, e.g. `https://your-site.vercel.app`. Restart/redeploy backend.
5. Test room creation, joining, and playing over HTTPS/WSS. A public website does not require a public GitHub repository. A Vercel subdomain is not a purchased domain; a GoDaddy domain is separate.

The starter does not provision accounts, DNS, billing, or external services. See https://docs.digitalocean.com/products/app-platform/ and https://vercel.com/docs for provider-specific deployment details.

## Four-person ownership

| Person | Files / ownership | First deliverable |
|---|---|---|
| 1 | `backend/games.py`, `tests/test_games.py` | Full Spades rules, bot strategy and tests |
| 2 | `frontend/index.html`, `frontend/style.css`, `frontend/app.js` | Visual polish, card interactions, accessible instructions and game result UI |
| 3 | `backend/main.py` room/WS and persistence sections, deployment | Public backend, two-device game, Tiger Data event analytics |
| 4 | `backend/main.py` coaching/voice sections, new Mastra service | Gemini + ElevenLabs working with real credentials; PBM mapping and Mastra workflow |

Split `main.py` into modules as soon as people 3 and 4 need to edit concurrently. Agree on API contracts first; use feature branches and pull requests rather than all editing main. Freeze game rules and deployment early enough to rehearse the live demo.

## Tests

```bash
python -m pytest -q
```

The engine tests simulate 240 games (20 seeds × 4 games × 3 difficulties), check scoring/trump behavior and hidden information, plus FastAPI tests for two authenticated WebSocket clients, illegal moves, chat and public matchmaking. They do not replace real browser/device testing or live sponsor API testing.

## API overview

- `POST /api/create`, `/api/join`, `/api/match`: returns `{code, token, seat}`.
- `WS /ws/{code}`: first send `{ "token": "..." }`; subsequent messages are `start`, `move` (with action object from `game.actions`), `chat` (with text), or `leave`. Server sends per-player `state` messages or `error` messages. `game.actions` is the only legal action list.
- `POST /api/report`: body `{code, token}` after round completion.
- `POST /api/voice`: body `{code, token, event}` for a public event sequence; omit event for the generated report.
- `GET /api/health`: configuration flags, not live API connectivity checks.

## Demo limitations / launch safety

This is a hackathon prototype. Rooms are in-memory and are lost on restart; there is no multi-instance synchronization, no account system, no room expiry/cleanup, no general abuse or rate-limit system, and no chat moderation. Disconnected players can reconnect, but a disconnected human can stall a game until they reconnect; intentional leave replaces them with a bot. A completed game needs a new room to replay. Chat is not persisted and should only be used with trusted participants. Avoid publicly advertising the demo or using it with children until moderation, privacy, rate limits, authentication, and security review are added. Browser learning history is not synced across devices. External sponsor services, cloud deployment and visual browser behavior were not tested with live credentials. The frontend is plain JavaScript, not React. No sponsorship qualification or prize is guaranteed.
