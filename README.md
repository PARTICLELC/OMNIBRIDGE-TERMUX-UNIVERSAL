# OMNIBRIDGE TERMUX — Universal Edition

A self-hosted, open-source bridge for connecting an authorized ChatGPT workflow to a Termux device through a Supabase Edge Function and queue.

## Architecture

`ChatGPT / authorized client → Supabase Edge Function → Supabase job queue → Termux worker → local bridge → configured workspace`

Each deployment owns its Supabase project, relay token, device registry, and local configuration. This repository contains templates only: no live project identifiers, device identifiers, credentials, tokens, logs, backups, or user records.

## Package

- `bridge_server.py` — loopback-only local API for status, confined file access, and optional allowlisted process execution.
- `relay_worker.py` — Supabase relay poller and job dispatcher.
- `connection_menu.py` — setup, diagnostics, service start/stop, and handbook menu.
- `setup_termux.sh` — Termux prerequisites and local configuration bootstrap.
- `omnibridge_supervisor.sh`, `start.sh`, `stop.sh` — optional persistent worker/bridge supervision.
- `supabase/functions/omnibridge-relay/index.ts` — self-hosted relay Edge Function.
- `supabase/migrations/20261212000000_omnibridge.sql` — queue, device registry, audit table, and queue RPCs.
- `docs/ACTIVATION.md` — paste-in ChatGPT activation package.
- `docs/SETUP_A_TO_Z.md` — universal setup handbook.

## Quick start

1. Create a dedicated Supabase project.
2. Apply `supabase/migrations/20261212000000_omnibridge.sql`.
3. Set Edge Function secrets: `OMNIBRIDGE_RELAY_TOKEN` and `SUPABASE_SERVICE_ROLE_KEY` (or `SUPABASE_SECRET_KEYS`).
4. Deploy `supabase/functions/omnibridge-relay/index.ts` as `omnibridge-relay`. Set platform JWT verification to false because this function validates its own relay bearer token.
5. In Termux, clone this repository and run `bash setup_termux.sh`.
6. Configure `config.json` locally. Never commit it.
7. Run `bash start.sh` to start the supervised bridge and worker, or run the two Python processes in separate sessions.
8. Connect ChatGPT to the same Supabase project and paste `docs/ACTIVATION.md`.

See [the full handbook](docs/SETUP_A_TO_Z.md).

## Secure defaults

- Local API binds to `127.0.0.1` only.
- File operations are confined to the configured workspace.
- Process execution is disabled by default; when enabled, only explicitly allowlisted executables and argv arrays are accepted. No shell-string execution.
- Each device has a UUID and jobs can target a specific device.
- Keep relay and service-role credentials in secret stores, never in source control or ChatGPT messages.
- Use separate Supabase projects for independent operators. Do not expose the local API directly to the public internet.

## License

MIT — see [LICENSE](LICENSE).
