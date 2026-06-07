# Onyx Status

Last updated: 2026-04-30
Status: not installed, not runnable in this environment

## Why it was not run

- `docker` is not installed on this machine in the current shell environment.
- `docker compose` is therefore also unavailable.
- Onyx's official local quickstart is Docker-based.

## What this means

- No local `onyx_data/` deployment directory was created.
- No running Onyx containers exist from this session.
- No Onyx UI, agent, or connector state files were generated here.

## Practical next step

Install Docker Desktop first, then run the official Onyx quickstart from PowerShell.

After that, the expected first local deployment artifact is:

- `onyx_data/`

The official quickstart also says the generated `onyx_data` directory includes an additional README.

## Why I did not fake it

Creating placeholder Onyx output files without Docker would be misleading.
The right status here is "prepared to plan, not actually deployed."

## Recommended follow-up when ready

1. Install Docker Desktop.
2. Re-open a terminal so `docker` and `docker compose` are available.
3. Run the official Onyx install flow.
4. Capture the actual deployed file layout into this folder afterward.
