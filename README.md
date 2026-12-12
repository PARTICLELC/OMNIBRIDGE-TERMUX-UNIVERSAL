# OMNIBRIDGE TERMUX — Universal Edition

**Built and owned by PARTICLE LC.**

OMNIBRIDGE is a self-hosted bridge for connecting an authorized ChatGPT workflow to a Termux device through a Supabase Edge Function and queue. PARTICLE LC makes this project publicly available for non-commercial use. Public availability does not transfer ownership or grant commercial rights.

## Ownership and permitted public use

- PARTICLE LC is the creator and owner of OMNIBRIDGE and its project materials.
- Individuals and organizations may use, copy, and redistribute this project for non-commercial purposes, subject to the PARTICLE LC Public Non-Commercial Use License in [LICENSE](LICENSE).
- Copies and redistributions must retain the PARTICLE LC copyright and ownership notices and include the full license.
- Commercial use, sale, sublicensing for commercial purposes, or incorporation into a commercial product or service requires prior written permission from PARTICLE LC.
- No transfer of ownership is granted. Public access is not a dedication to the public domain.
- This is source-available software with a non-commercial permission grant; it is not an OSI-approved open-source license.

## Architecture

`ChatGPT / authorized client → Supabase Edge Function → Supabase job queue → Termux worker → local bridge → configured workspace`

Each independent deployment configures its own Supabase project, relay token, device registry, and local configuration. This repository contains generic templates only; do not publish live project identifiers, device identifiers, credentials, tokens, logs, backups, or user records.

## Package

- `bridge_server.py` — loopback-only local API for status, confined file access, and optional allowlisted process execution.
- `relay_worker.py` — Supabase relay poller and job dispatcher.
- `connection_menu.py` — setup, diagnostics, service start/stop, and handbook menu.
- `setup_termux.sh` — Termux prerequisites and local configuration bootstrap.
- `omnibridge_supervisor.sh`, `start.sh`, `stop.sh` — optional persistent worker/bridge supervision.
- `supabase/functions/omnibridge-relay/index.ts` — self-hosted relay Edge Function.
- `supabase/migrations/20261212000000_omnibridge.sql` — queue, device registry, audit table, and queue RPCs.
- `docs/ACTIVATION.md` — ChatGPT activation package.
- `docs/SETUP_A_TO_Z.md` — setup handbook.

## Quick start

1. Create a dedicated Supabase project.
2. Apply `supabase/migrations/20261212000000_omnibridge.sql`.
3. Set Edge Function secrets: `OMNIBRIDGE_RELAY_TOKEN` and `SUPABASE_SERVICE_ROLE_KEY` (or `SUPABASE_SECRET_KEYS`).
4. Deploy `supabase/functions/omnibridge-relay/index.ts` as `omnibridge-relay`. Disable platform JWT verification because this function validates its own relay bearer token.
5. In Termux, clone this repository and run `bash setup_termux.sh`.
6. Configure `config.json` locally. Never commit it.
7. Run `bash start.sh` to start the supervised bridge and worker, or run the two Python processes in separate sessions.
8. Connect ChatGPT to the same Supabase project and use `docs/ACTIVATION.md`.

See [the setup handbook](docs/SETUP_A_TO_Z.md).

## Security defaults

- The local API binds to `127.0.0.1` only.
- File operations are confined to the configured workspace.
- Process execution is disabled by default; when enabled, only explicitly allowlisted executables and argument arrays are accepted.
- Each device has a UUID and jobs can target a specific device.
- Keep relay and service-role credentials in secret stores, never in source control or chat messages.
- Use separate Supabase projects for independent operators. Do not expose the local API directly to the public internet.

## License

PARTICLE LC Public Non-Commercial Use License — see [LICENSE](LICENSE).