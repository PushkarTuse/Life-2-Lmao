# IDE Setup

Last updated: 2026-04-30
Purpose: set up Graphify, Obsidian Agent Client, and portable project context across Codex and Cursor

## Recommended principle

Use one shared project folder as the source of truth. Do not maintain separate copies for Obsidian, Codex, and Cursor if you can avoid it.

Best case:

- Obsidian vault lives in or above this repo
- Codex works directly in this repo
- Cursor opens the same repo path
- Graphify runs in the repo root or vault root

Symlinks are optional, not required.

## Step 1: Install Graphify

Preferred on Windows:

```powershell
pipx install graphifyy
graphify install
```

Alternative:

```powershell
python -m pip install --user graphifyy
graphify install
```

If `graphify` is not on PATH on Windows, use:

```powershell
python -m graphify --help
```

On this machine, Graphify was installed into:

- `C:\Users\Pushakar\AppData\Roaming\Python\Python314\Scripts\graphify.exe`

The user PATH was updated, so new terminals should pick up `graphify` automatically.

## Step 2: Install Graphify integrations

For Codex:

```powershell
graphify install --platform codex
graphify codex install
```

For Cursor:

```powershell
graphify cursor install
```

Notes:

- Codex integration writes `AGENTS.md` rules and installs Codex-specific graph reminders.
- Cursor integration writes `.cursor/rules/graphify.mdc`.

## Step 3: Build the graph

For the first full graph build, use the agent skill:

- Codex: `$graphify .`
- clients that support slash form: `/graphify .`

This should create `graphify-out/` including:

- `GRAPH_REPORT.md`
- `graph.html`
- `graph.json`

Daily refresh after meaningful changes:

```powershell
graphify update .
```

Reason:

- the installed Graphify CLI exposes `update`, `query`, `path`, and related commands directly
- the first full graph extraction is still intended to happen through the agent skill

## Step 4: Install Obsidian Agent Client

Recommended method:

1. Install BRAT from Obsidian Community Plugins
2. BRAT -> Add Beta Plugin
3. Add `https://github.com/RAIT-09/obsidian-agent-client`
4. Enable `Agent Client`

Alternative manual install:

1. Download `main.js`, `manifest.json`, `styles.css`
2. Put them under `VaultFolder/.obsidian/plugins/agent-client/`
3. Enable the plugin in Obsidian

## Step 5: Configure Agent Client

Agent Client supports Codex via Zed's ACP adapter.

Typical setup path:

1. Install Node.js LTS
2. Install the Codex ACP adapter:

```powershell
npm install -g @zed-industries/codex-acp
```

3. Find the installed path:

```powershell
where.exe codex-acp
where.exe node
```

4. In Obsidian:
   - Settings -> Agent Client
   - set Node path if auto-detect fails
   - set Codex agent path to the `codex-acp` command path

If Windows native setup is flaky, use the plugin's WSL mode instead.

On this machine, the vault config points Agent Client to:

- Node: `C:\Program Files\nodejs\node.exe`
- Codex ACP: `C:\Users\Pushakar\AppData\Roaming\npm\codex-acp.cmd`

## Step 6: Cursor sharing

Simplest option:

- Open the same repo folder in Cursor directly

If you really need a second path, prefer a junction on Windows:

```powershell
New-Item -ItemType Junction -Path "C:\path\to\CursorView\LifeLmao" -Target "C:\Users\Pushakar\Desktop\LifeLmao"
```

Do not create duplicate copies of the project.

## Daily workflow

1. Make changes in Obsidian notes, code, or docs
2. Refresh the graph.

If you changed code only:

```powershell
graphify update .
```

Run that from a terminal whose current folder is the repo root.

If you changed docs, notes, papers, or images and want semantic updates too:

- Codex: `$graphify . --update`
- slash-capable clients: `/graphify . --update`

3. Open Codex, Cursor, or Obsidian Agent Client
4. Read:
   - `PROJECT_CONTEXT.md`
   - `docs/ROADMAP.md`
   - `docs/CODEBASE_SUMMARY.md`
   - `graphify-out/GRAPH_REPORT.md` if present
5. Continue coding

## What to do when switching IDEs

Paste this into the new IDE if needed:

```text
Read PROJECT_CONTEXT.md, docs/ROADMAP.md, docs/CODEBASE_SUMMARY.md, and graphify-out/GRAPH_REPORT.md if it exists.
This repo is a LinkedIn-first MVP for CA/finance job discovery with a strict 24-hour freshness filter and a 2-hour priority window.
Do not add heavy infra or multi-source complexity unless explicitly requested.
Update living docs when architecture or file responsibilities change.
```

## What can break

- Graphify install may fail if Python user scripts are not on PATH
- Agent Client may fail if Node path or `codex-acp` path is wrong
- Windows native shells can be less reliable than WSL for ACP-based agents
- Symlinks on Windows may require elevated permissions; junctions are safer
