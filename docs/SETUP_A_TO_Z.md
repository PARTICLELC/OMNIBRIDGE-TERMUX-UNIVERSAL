# OMNIBRIDGE TERMUX — UNIVERSAL A-TO-Z HANDBOOK

This is a fresh, self-hosted installation guide. It contains no device-specific credentials, project identifiers, files, logs, or database records.

## 1. Architecture

- **ChatGPT:** operator interface. Connect the Supabase integration separately.
- **Supabase database:** queue, device registry, and audit events.
- **Supabase Edge Function:** validates the relay token and claims/completes jobs.
- **Termux worker:** polls the relay and dispatches authorized jobs.
- **Local bridge:** listens on loopback and confines file operations to one workspace.

Use a separate Supabase project and relay token for each independent deployment.

## 2. Requirements

- Android with Termux from a trusted distribution source.
- Python 3.10 or newer.
- A Supabase project you administer.
- Supabase Dashboard or CLI access.
- An authorized ChatGPT Supabase connection for the same project.

## 3. Create a Supabase project

Create a dedicated project. Do not reuse another operator's project unless you intentionally administer a shared deployment and understand the shared data and access boundaries.

Keep the project URL and publishable key for local client configuration. Never put a service-role or secret key in Termux client code.

## 4. Apply the schema

Apply `supabase/migrations/20261212000000_omnibridge.sql` in the new project's SQL editor or migration workflow. It creates:
- `omnibridge_jobs`
- `omnibridge_devices`
- `omnibridge_device_events`
- `omnibridge_claim` and `omnibridge_finish` queue functions

RLS is enabled and normal client roles are not granted direct queue access.

## 5. Configure Edge Function secrets

Generate a unique random relay token of at least 32 bytes. Store the raw token only in Supabase Edge Function secrets and the local device configuration.

Set:
- `OMNIBRIDGE_RELAY_TOKEN`: raw relay token.
- `SUPABASE_SERVICE_ROLE_KEY` or `SUPABASE_SECRET_KEYS`: server-side key available to the Edge Function.

Never commit these values, print them in logs, or paste them into ChatGPT.

## 6. Deploy the relay

Deploy `supabase/functions/omnibridge-relay/index.ts` as `omnibridge-relay`.

Set platform JWT verification to false because the function performs its own bearer-token validation. Do not disable that validation.

## 7. Install Termux files

Clone the repository and run:

```bash
bash setup_termux.sh
```

The script creates a local `config.json` from the example and generates local device and bridge identifiers. Edit the file:

```bash
nano config.json
```

Set your own Supabase URL, publishable key, relay token, device name, and workspace root. Keep `allow_exec` false unless you have reviewed and intentionally enabled the allowlist.

## 8. Start services

In one Termux session:

```bash
python bridge_server.py
```

In a second session:

```bash
python relay_worker.py
```

Use the menu:

```bash
python connection_menu.py
```

Run diagnostics and verify device last-seen before sending write jobs.

## 9. Connect ChatGPT

Connect the Supabase integration through ChatGPT's official connection flow and authorize only the intended project. Paste `docs/ACTIVATION.md` into a new conversation.

The activation prompt provides context; it does not create the integration or grant permissions. First activation must be read-only.

## 10. Queue actions

- `status`: local bridge status.
- `read_file`: read a relative path inside the configured workspace.
- `write_file`: write text only when the expected SHA-256 matches; existing files are backed up.
- `exec`: optional process execution with argv arrays, only when enabled and the executable is allowlisted.

Do not add arbitrary shell-string execution to a multi-operator deployment.

## 11. Device management

Each device has a generated UUID and display name. Jobs may target a specific device. Device registration and revocation are stored in that Supabase project's device table.

The relay token authorizes relay operations for that project. Protect it. For independent operators, use separate projects and tokens. A shared hosted service requires additional per-device authentication and authorization.

## 12. Backups and maintenance

- Back up the Supabase schema and required records using your approved process.
- Keep local `config.json` out of version control.
- Review local logs and audit events.
- Rotate the relay token if exposure is suspected.
- Revoke lost devices.
- Update source from reviewed releases; preserve local configuration.

## 13. Troubleshooting

- **401 from relay:** confirm the local relay token matches the Supabase secret. Do not print it.
- **Function configuration error:** verify Supabase URL and server key are configured in Edge Function secrets.
- **No jobs received:** check function deployment, worker process, device registration, and pending queue state.
- **Local bridge unavailable:** start `bridge_server.py`; verify loopback host and port.
- **File path rejected:** use a relative path inside the configured workspace.
- **Execution rejected:** confirm `allow_exec` and the exact executable allowlist entry.

## 14. Security boundary

This is a self-hosted operator tool, not a public anonymous command endpoint. Keep the relay token private, use separate projects for independent operators, and never expose the local HTTP service to the public internet. Process execution is disabled by default.
