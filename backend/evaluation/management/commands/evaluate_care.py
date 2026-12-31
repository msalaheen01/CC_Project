import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from evaluation.scenarios import SCENARIOS
from evaluation.v3.world import validate
from evaluation.storage import save, spreadsheet


class Command(BaseCommand):
    help = "Run synthetic scheduling experiments. Saves to the Lab and optionally a directory."

    def add_arguments(self, parser):
        parser.add_argument("--scenario", choices=[*SCENARIOS, "all"], default="normal")
        parser.add_argument("--config", type=Path, help="JSON config or exported experiment")
        parser.add_argument("--runs", type=int)
        parser.add_argument("--seed", type=int)
        parser.add_argument("--output", type=Path)

    def handle(self, **opts):
        base = {}
        manifest = None
        if opts["config"]:
            data = json.loads(opts["config"].read_text(encoding="utf-8-sig"))
            base = data.get("config", data)
            manifest = data.get("manifest", data if "inputs" in data else None)
        names = SCENARIOS if opts["scenario"] == "all" else [base.get("scenario", opts["scenario"])]
        for name in names:
            raw = {**base, "scenario": name}
            raw.update({k: opts[k] for k in ("seed", "runs") if opts[k] is not None})
            try:
                config = validate(raw, cli=True)
                if manifest is not None:
                    from evaluation.v3.runner import check_manifest
                    if config.get("engine") != "3.0" or not isinstance(manifest, dict):
                        raise CommandError("Invalid simulation manifest.")
                    check_manifest(config, manifest)
            except ValidationError as exc:
                raise CommandError(str(exc.detail)) from exc
            record, result = save(config)
            self.stdout.write(f"{name} · saved experiment {record.pk}")
            if opts["output"]:
                folder = opts["output"]
                folder.mkdir(parents=True, exist_ok=True)
                stem = f"{name}-{record.pk}"
                if any(folder.glob(stem+".*")):
                    raise CommandError(f"Saved #{record.pk} in the Lab. Choose an empty export directory to avoid overwriting a baseline.")
                if "manifest" in result:
                    (folder / (stem+".manifest.json")).write_text(
                        json.dumps(result["manifest"], indent=2)+"\n", encoding="utf8")
                (folder / (stem+".json.gz")).write_bytes(record.artifact)
                (folder / (stem+".csv")).write_text(spreadsheet(result), encoding="utf8", newline="")
                (folder / (stem+".json")).write_text(json.dumps(config, indent=2)+"\n", encoding="utf8")

