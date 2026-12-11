<!--
  README.md — the tutorial. Read it top to bottom the first time.
  It takes you from "code on my laptop" to "a container deployed automatically by CI/CD".
-->

# Chatbot Model Deployment — a beginner's tutorial

A small chatbot (React page + Flask API + LangChain + a local LLM) that you can run
with one command, and then deploy **automatically** every time you `git push`.

The bot knows the dashboard warning messages of the **MG ZS** car (from
`backend/knowledge/mg_zs_warnings.md`). Ask it *"My car says Low Oil Pressure, what
do I do?"* and it looks up the right note before answering. That is
**RAG** (Retrieval-Augmented Generation): **retrieve** relevant text, then let the
model **generate** an answer from it.

> ⚠️ This is a **local learning demo**. It deliberately has no login, no HTTPS,
> no rate limiting and no secret management. Don't put it on the internet.

---

## 1. What you'll learn

The journey every deployed model takes:

```
your code  →  a Docker image  →  a registry (ghcr.io)  →  a running container
```

- **Code**: Python (Flask + LangChain) and JavaScript (React).
- **Image**: a sealed box with the code *and* everything it needs (Python, packages,
  the built website). It runs the same everywhere.
- **Registry**: an online shelf for images. We use GitHub Container Registry (GHCR).
- **Container**: a running copy of an image.
- **CI/CD**: robots (GitHub Actions) that test, build, push and deploy for you on each push.

---

## 2. Architecture

How a chat message travels:

```mermaid
flowchart LR
    B[Browser<br/>React page] -- "GET /" --> F
    B -- "POST /api/chat<br/>message + history" --> F
    subgraph app container
      F[Flask + gunicorn<br/>serves React build<br/>and /api/*] --> L[LangChain<br/>retrieve notes → topic check → answer]
    end
    L -- HTTP :11434 --> O[(Ollama container<br/>llama3.2:3b)]
```

How a `git push` becomes a running container:

```mermaid
flowchart LR
    P[git push to main] --> T[Job 1: test<br/>pytest + npm build<br/>GitHub cloud]
    T --> BP[Job 2: build-and-push<br/>docker build<br/>GitHub cloud]
    BP --> R[(ghcr.io<br/>image :latest + :sha)]
    R --> D[Job 3: deploy<br/>self-hosted runner<br/>ON YOUR MACHINE]
    D --> C[docker compose up -d<br/>+ health check]
```

### What each file does

| File | Role |
|---|---|
| `backend/config.py` | Reads settings from environment variables |
| `backend/chatbot.py` | Picks the LLM, retrieves notes, checks the topic, answers |
| `backend/app.py` | Flask routes `/api/health`, `/api/chat`, and serves the React build |
| `backend/knowledge/*.md` | The documents the bot retrieves from |
| `backend/tests/test_app.py` | Tests using a fake LLM (no network) |
| `frontend/src/App.jsx` | The chat screen |
| `Dockerfile` | Builds one image with the API and the website |
| `docker-compose.yml` | Starts Ollama, downloads the model, starts the app |
| `.github/workflows/ci-cd.yml` | The CI/CD pipeline |

> **Why does the browser send the whole history every time?** So the server
> remembers nothing between requests (it's *stateless*). No database is needed,
> any worker can answer any request, and restarting the container loses nothing.

### Staying on topic (the two guards)

The bot only answers questions about the MG ZS warning messages in its notes.
Everything else ("Tell me a joke", "How much is a new airbag?") gets a fixed reply:
*"Sorry, I can only answer questions about MG ZS dashboard warning messages..."*.
Two checks in `chatbot.py` (`ask()`) make sure of that:

1. **Guard 1: no matching notes means no answer.** If no note shares a word with the
   question, the bot refuses at once, without calling the model. This check
   is certain, instant and free.
2. **Guard 2: a yes/no topic check.** Words can match by accident ("Write a poem
   about brake pads" matches the *Brake Fault* note). So, before answering, the model gets
   one small job: *"Is this a question about one of these warnings? Answer yes or
   no."* It sees the list of warning names plus a few examples (*few-shot prompting*).
   Only a "yes" moves on to the real answer.

Why a separate yes/no step instead of one prompt saying "refuse off-topic questions"?
Small models are bad at judging the topic *while* answering. In testing,
`llama3.2:1b` wrote a poem about brake pads but refused a real ABS question.
A single, narrow yes/no question is much easier for them. `llama3.2:3b` got
20 out of 20 test questions right, which is why it's the default. Guard 2 is still
an AI judgement and can occasionally be wrong. Production systems add more layers
(dedicated classifier models, evaluation sets, human review).

---

## 3. Prerequisites

- **Docker** (Docker Desktop on Mac/Windows, Docker Engine + Compose plugin on Linux).
  Check: `docker compose version`.
- **Git** and a **GitHub account**.
- Only for dev mode (section 5): **Node 20+** and **Python 3.12**.
- About **4 GB** of free disk (Ollama image + the 2 GB model) and 8 GB of RAM.

---

## 4. Run it locally (no CI/CD yet)

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

What happens, in order:

1. Docker builds the app image from the `Dockerfile` (a few minutes the first time).
2. The `ollama` container starts.
3. `ollama-pull` downloads `llama3.2:3b` (~2 GB, once; it's kept in a volume), then exits.
4. The `app` container starts.

Open **http://localhost:5000** and say hello. The footer shows which model is answering.

> **On a Mac?** macOS *AirPlay Receiver* usually uses port 5000 already, so the app
> fails to start or you see an empty "Access denied" page. Either turn AirPlay
> Receiver off (System Settings → General → AirDrop & Handoff), or set
> `APP_PORT=5050` in `.env` and open http://localhost:5050 instead. The CI/CD deploy
> always uses port 5000, so on the runner machine turning AirPlay off is the way.

Stop everything with `Ctrl+C`, or `docker compose down` if you started it with `-d`
(`make up` / `make down` do the same).

---

## 5. Dev mode (edit code, see changes instantly)

In dev mode Ollama still runs in Docker, but Flask and React run directly on your
laptop with live reload:

```bash
make install
```

```bash
make dev
```

Now open **http://localhost:5173** (the Vite dev server, not 5000).

**The Vite proxy, explained.** The page lives on port 5173, but Flask is on port
5000. In `frontend/vite.config.js` we tell Vite: *"any request starting with `/api`,
forward it to `http://localhost:5000`"*. So `App.jsx` always calls `/api/chat`, and
it works in dev (through the proxy) and in production (same server) without change.

Without `make`, the same thing by hand, in two terminals:

```bash
cd backend && OLLAMA_BASE_URL=http://localhost:11434 .venv/bin/flask --app app run --debug --port 5000
```

```bash
cd frontend && npm run dev
```

Run the tests any time with `make test`.

---

## 6. Set up the self-hosted runner on your own machine

**Why a runner on your own machine?** GitHub's cloud machines can build the image,
but they can't reach your laptop to start containers on it. A *self-hosted runner*
is a small program that runs on your machine, asks GitHub "any work for me?", and
runs the `deploy` job **locally**. So: **GitHub builds the image, your machine pulls
and runs it.** Nothing needs to connect *into* your machine.

1. Create a new GitHub repository called `chatbot-deploy-demo` and push this project:

   ```bash
   git init && git add . && git commit -m "First commit"
   ```

   ```bash
   git branch -M main && git remote add origin https://github.com/<you>/chatbot-deploy-demo.git
   ```

   Don't push yet: register the runner first, so the first pipeline can deploy.

2. On GitHub: **your repo → Settings → Actions → Runners → New self-hosted runner**.
   Pick your OS (macOS / Linux / Windows) and architecture. GitHub shows commands
   with the current version and a one-time token. They look like this (Linux x64):

   ```bash
   mkdir actions-runner && cd actions-runner
   curl -o actions-runner.tar.gz -L https://github.com/actions/runner/releases/download/v<VERSION>/actions-runner-linux-x64-<VERSION>.tar.gz
   tar xzf actions-runner.tar.gz
   ./config.sh --url https://github.com/<you>/chatbot-deploy-demo --token <TOKEN-FROM-THE-PAGE>
   ```

   Press Enter to accept the defaults (the runner gets the label `self-hosted`, which
   our workflow asks for). **Copy the commands from GitHub's page**, not from here:
   the version and token are specific to you.

3. **Linux only**: let the runner's user use Docker without `sudo`:

   ```bash
   sudo usermod -aG docker $USER
   ```

   Then log out and back in (or run `newgrp docker`) so the change applies.
   On Mac/Windows, Docker Desktop doesn't need this; just make sure it's running.

4. Start the runner and leave this terminal open:

   ```bash
   ./run.sh
   ```

   It should print `Listening for Jobs`, and the runner shows as **Idle** in
   Settings → Actions → Runners. (To start it automatically at boot:
   `sudo ./svc.sh install && sudo ./svc.sh start`.)

5. Now push:

   ```bash
   git push -u origin main
   ```

   Watch the **Actions** tab. After ~5 minutes all three jobs are green, and
   http://localhost:5000 runs the image built by GitHub.

> Tip: if you already ran `docker compose up` locally, the deploy simply replaces
> that `app` container: `docker-compose.yml` gives both the same project name.

---

## 7. Making the GHCR image pullable

The pipeline logs in to ghcr.io with the built-in `GITHUB_TOKEN`, so **the deploy
job works even if the image is private**. You only need this section to pull the
image **by hand** (e.g. `docker compose pull` in your own terminal). Pick one:

- **Make the package public**: GitHub → your profile → **Packages** →
  `chatbot-deploy-demo` → **Package settings** → **Change visibility** → Public.
- **Or log in once** on your machine with a Personal Access Token that has the
  `read:packages` scope:

  ```bash
  docker login ghcr.io -u <your-github-username>
  ```

  (Paste the token when asked for the password.)

To run the CI-built image by hand, put your lowercase username in `.env`
(`GHCR_OWNER=<you>`), then run `docker compose pull app && docker compose up -d --no-build`.

---

## 8. Trigger a deployment

Let's prove the whole pipeline works by changing the bot's personality.

1. In `backend/chatbot.py`, change the first line of `SYSTEM_PROMPT`, e.g.:

   ```python
   "You are a friendly pirate assistant who explains things simply. Always talk like a pirate.\n"
   ```

2. Commit and push:

   ```bash
   git commit -am "Make the bot a pirate" && git push
   ```

3. Open the **Actions** tab and watch `test` → `build-and-push` → `deploy`.
4. When `deploy` is green, refresh http://localhost:5000 and say hello. Arrr. 🏴‍☠️
5. Check which image is running: `docker compose ps` shows the tag = your commit's short SHA.

**Rolling back** is just running an older tag:
`IMAGE_TAG=<old-sha> docker compose up -d --no-build`.

---

## 9. Switching models

**Another Ollama model**: pick one at https://ollama.com/library, then in `.env`:

```
MODEL_NAME=llama3.2:3b
```

and run `docker compose up -d`. The `ollama-pull` job downloads it first.
Bigger models answer better but more slowly, especially on a CPU.

**OpenAI**: in `.env`:

```
LLM_PROVIDER=openai
MODEL_NAME=gpt-4o-mini
OPENAI_API_KEY=sk-...
```

then `docker compose up -d`. The footer now says `openai / gpt-4o-mini`. Same code,
same image: only the environment changed. That is the point of `config.py`.

> The deploy job on the runner does not read your `.env` (GitHub wipes untracked
> files on each checkout), so CI deploys always use the defaults in
> `docker-compose.yml`. Change the defaults there if you want CI to deploy another model.

**Add your own knowledge**: drop any `.md` file with `## Heading` sections into
`backend/knowledge/` and push. The bot can retrieve from it after the next deploy.

---

## 10. How this maps to real-world deployment

The shape is the same in a company: **test → build an image → push to a registry →
something pulls and runs it.** What changes is mostly *where* and *how safely*: a
managed registry (AWS ECR, Google Artifact Registry, Azure ACR) instead of ghcr.io;
Kubernetes or a managed container service instead of `docker compose` on one
machine; deploys to staging before production, with rollbacks; secrets stored in a
secrets manager instead of a `.env` file; authentication, HTTPS, rate limiting and
input checks in front of the API; GPUs or a hosted model API for speed; a real
vector database with embeddings instead of word matching for RAG; and monitoring
and logging. None of that is implemented here, on purpose.

---

## 11. Troubleshooting

**"The model could not answer: model 'llama3.2:3b' not found"**
The model isn't downloaded yet (or the download failed). Check with
`docker compose logs ollama-pull`, then retry:

```bash
docker compose run --rm ollama-pull
```

**Port 5000 is already in use**
On macOS, *AirPlay Receiver* uses port 5000: turn it off in System Settings →
General → AirDrop & Handoff. Otherwise find the culprit with `lsof -i :5000`.
Or set `APP_PORT=5050` in `.env`, run `docker compose up -d`, and open
http://localhost:5050. (The CI deploy doesn't read `.env` and its smoke test checks
port 5000, so for CI deploys free port 5000 or change both in the workflow.)

**The deploy job is stuck on "Waiting for a runner to pick up this job"**
Your runner is offline. Go to the `actions-runner` folder and run `./run.sh`, and
check it's **Idle** under Settings → Actions → Runners. Is Docker running on that machine?

**`permission denied while trying to connect to the Docker daemon socket`** (Linux)
The runner's user isn't in the `docker` group. See step 6.3 and restart the runner.

**Answers are very slow, or the page shows an error after a long wait**
Ollama on a CPU is slow, especially the first answer (it loads the model into
memory). Give Docker Desktop more CPUs/RAM (Settings →
Resources), or switch to `MODEL_NAME=llama3.2:1b` (faster, but its topic check is unreliable: see "Staying on topic"). Gunicorn waits up to 180 s per answer.

**The page says "React build not found"**
You opened http://localhost:5000 in dev mode. In dev mode, use http://localhost:5173.

**See what's going on**
`docker compose ps` (what's running), `make logs` (app logs),
`docker compose logs ollama` (model server logs).
