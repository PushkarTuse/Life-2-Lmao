# Start Here

This folder is now meant to be used directly as:

- your Obsidian vault
- your Codex project folder
- your Cursor project folder

## One-time setup check

1. Open this folder in Obsidian as a vault.
2. If Obsidian shows "Restricted mode" for community plugins, turn on community plugins once.
3. Open the `Agent Client` plugin in Obsidian.
4. Confirm the default agent is `Codex`.

## First graph build

The installed Graphify version supports terminal `update`, but the first full graph build is still intended to happen through the agent skill.

Use one of these:

- in Codex: `$graphify .`
- in any client that supports the slash form: `/graphify .`

This should create:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`
- `graphify-out/graph.html`

## Daily workflow

1. Change code or notes.
2. Refresh the graph.

If you changed code only:

```powershell
graphify update .
```

Run that from:

- a terminal opened at `C:\Users\Pushakar\Desktop\LifeLmao`, or
- this Codex chat by asking me to run `graphify update .`

If you changed notes, docs, papers, or images and want semantic graph updates too:

- in Codex: `$graphify . --update`
- in slash-capable clients: `/graphify . --update`

3. Keep coding in Codex, Cursor, or Obsidian Agent Client.

## Which place should you run Graphify from

- First full semantic build:
  Run it in an AI assistant session, not a plain terminal.
- Fast code-only update:
  Run it from a terminal at the project root or ask me to run it here.
- Semantic update for docs/notes:
  Run it in the AI assistant session again.

## Always-read files for any AI tool

- `PROJECT_CONTEXT.md`
- `docs/ROADMAP.md`
- `docs/CODEBASE_SUMMARY.md`
- `graphify-out/GRAPH_REPORT.md` after the first graph build

## Notes

- Cursor is configured to always include project context rules.
- Codex has Graphify hooks installed in this repo.
- Obsidian Agent Client is installed in `.obsidian/plugins/agent-client/`.
