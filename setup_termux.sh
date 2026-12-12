#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
pkg update -y
pkg install -y python git
python --version
if [ ! -f config.json ]; then
  cp config.example.json config.json
  python - <<'PY'
import json, secrets, uuid
from pathlib import Path
p = Path("config.json")
c = json.loads(p.read_text())
c["bridge_token"] = secrets.token_urlsafe(48)
c["device_id"] = str(uuid.uuid4())
p.write_text(json.dumps(c, indent=2) + "\n")
p.chmod(0o600)
PY
  echo "Created private config.json. Set your own Supabase URL, publishable key, and relay token."
else
  echo "Existing config.json preserved."
fi
python - <<'PY'
import json
from pathlib import Path
p = Path("config.json")
c = json.loads(p.read_text())
root = Path(c["workspace_root"]).expanduser()
root.mkdir(parents=True, exist_ok=True)
c["workspace_root"] = str(root)
p.write_text(json.dumps(c, indent=2) + "\\n")
p.chmod(0o600)
PY
mkdir -p logs run
echo "Setup complete. Review docs/SETUP_A_TO_Z.md."
