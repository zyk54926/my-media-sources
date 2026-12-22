"""Store the latest two successful sites in a separate checkout."""

import json, shutil
from pathlib import Path

r = Path(".state")
r.mkdir(exist_ok=True)
if (r / "current").exists():
    shutil.rmtree(r / "previous", ignore_errors=True)
    (r / "current").rename(r / "previous")
    if (r / "runtime.json").exists():
        shutil.copy2(r / "runtime.json", r / "before.json")
shutil.copytree("dist", r / "current")
data = json.loads(Path(".runtime.json").read_text())
# Use the public state branch only for non-secret public inputs and operational state.
data["cache"] = {k: v for k, v in data.get("cache", {}).items() if len(v) < 6000000}
(r / "runtime.json").write_text(
    json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1)
)
