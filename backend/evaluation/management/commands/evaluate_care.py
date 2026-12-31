import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from evaluation.scenarios import SCENARIOS, validate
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
        if opts["config"]:
            data = json.loads(opts["config"].read_text(encoding="utf-8-sig"))
            base = data.get("config", data)
        names = SCENARIOS if opts["scenario"] == "all" else [base.get("scenario", opts["scenario"])]
        for name in names:
            raw = {**base, "scenario": name}
            raw.update({k: opts[k] for k in ("seed", "runs") if opts[k] is not None})
            try:
                config = validate(raw, cli=True)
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
                (folder / (stem+".json.gz")).write_bytes(record.artifact)
                (folder / (stem+".csv")).write_text(spreadsheet(result), encoding="utf8", newline="")
                (folder / (stem+".json")).write_text(json.dumps(config, indent=2)+"\n", encoding="utf8")

