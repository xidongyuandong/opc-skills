"""Create the standalone ZIP from reviewed files only. Run from a clean checkout."""
from pathlib import Path
import json
import zipfile

root = Path(__file__).resolve().parents[1]
name = "self-improvement-session"
base = root / "plugins" / "opc-skills" / "skills" / name
version = json.loads((base / "manifest.json").read_text(encoding="utf-8"))["version"]
files = """SKILL.md README.md reference.md manifest.json config.example.json agents/openai.yaml
templates/answers.json templates/evidence.json templates/example.md
tests/fixtures/applied-closure.json""".split()
files += ["scripts/" + s + ".py" for s in
          "adapters apply_receipt archive decision_ledger doctor check_closure_consistency evaluate_summary_quality reflection_flow reflection_metrics reflection_quality".split()]
files += ["tests/test_" + s + ".py" for s in
          "archive decisions doctor portable reflection_flow reflection_metrics reflection_quality scripts".split()]
output = root / "downloads" / f"{name}-{version}.zip"
output.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(output, "w") as bundle:
    for path in sorted(files + ["LICENSE"]):
        source = root / path if path == "LICENSE" else base / path
        if source.is_symlink() or source.resolve() != source:
            raise ValueError(path)
        entry = zipfile.ZipInfo(f"{name}/{path}")
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        bundle.writestr(entry, source.read_bytes())
print(output)
