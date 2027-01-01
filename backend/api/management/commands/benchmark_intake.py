"""Single-operator offline benchmark. Never register as an HTTP handler."""
import json
import os
import sys
import re
import time
import uuid
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from api.intake import providers
from api.intake.contract import proposal, unique, validate
from api.intake.metrics import score

ROOT = Path(__file__).resolve().parents[3] / ".intake-private"
FOLDERS = ("development", "manual", "truth", "results", "scores")


def read(path):
    if path.stat().st_size > 512_000:
        raise ValueError
    return json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)


def safe(path):
    if (path.is_symlink() or getattr(path, "is_junction", lambda: False)()
            or path.resolve() != path.absolute() or (path.is_file() and path.stat().st_nlink != 1)):
        raise CommandError("Access denied")
    return path


def save(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2)


class Command(BaseCommand):
    help = "Local fictional intake development benchmark"
    requires_system_checks = []
    requires_migrations_checks = False

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["init", "extract", "score", "purge"])
        parser.add_argument("--document")
        parser.add_argument("--provider", choices=providers.PROVIDERS)
        parser.add_argument("--run", default="v1")
        parser.add_argument("--synthetic", action="store_true")
        parser.add_argument("--minutes", type=int)
        parser.add_argument("--delete-source", action="store_true")

    def handle(self, *args, **opts):
        try:
            self.execute_local(**opts)
        except providers.Failure as exc:
            raise CommandError(str(exc)) from None
        except FileExistsError:
            raise CommandError("Duplicate run. Inspect existing local record.") from None
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            raise CommandError("Invalid or inaccessible local input") from None

    def execute_local(self, action, document, provider, run, synthetic, minutes,
                      delete_source, **opts):
        safe(ROOT)
        if action == "init":
            if os.name == "nt" and sys.version_info < (3, 13):
                raise CommandError("Use Python 3.13+ for private Windows folders")
            ROOT.mkdir(mode=0o700, exist_ok=True)
            for name in FOLDERS:
                safe(ROOT / name).mkdir(mode=0o700, exist_ok=True)
            return
        if action == "purge":
            if minutes is None or minutes < 0:
                raise CommandError("Give nonnegative --minutes")
            cutoff = time.time() - minutes * 60
            for folder in FOLDERS:
                for path in safe(ROOT / folder).iterdir():
                    if (re.fullmatch(r"P0[1-8](?:-(?:clean|variant))?(?:-(?:manual|ocr|openai|mock)-[a-z0-9]{1,16})?\.(?:png|jpe?g|json|tmp)", path.name)
                            and safe(path).is_file() and path.stat().st_mtime <= cutoff):
                        path.unlink()
            return
        if not synthetic or not provider or not re.fullmatch(
                r"P0[1-8]-(clean|variant)", document or "") or not re.fullmatch("[a-z0-9]{1,16}", run):
            raise CommandError("Require synthetic development ID, provider and valid run")
        filename = f"{document}-{provider}-{run}.json"
        result = safe(ROOT / "results" / filename)
        if action == "score":
            record = read(result)
            report = {"document": document, "provider": provider, "run": run,
                      "failure": record["failure"]}
            if not record["failure"]:
                truth = validate(read(safe(ROOT / "truth" / (document + ".json"))))
                report["metrics"] = score(truth, record["proposal"]["fields"])
            save(safe(ROOT / "scores" / filename), report)
            return
        if result.exists() or safe(ROOT / "scores" / filename).exists():
            raise FileExistsError
        if provider == "openai":
            providers.configure()
        if provider == "manual":
            source = safe(ROOT / "manual" / (document + ".json"))
        else:
            paths = [safe(ROOT / "development" / (document + ext))
                     for ext in (".jpg", ".jpeg", ".png")]
            source, = [path for path in paths if path.is_file()]
        # Exclusive reservation survives crashes. Never automatically retry a billable call.
        save(result, {"failure": "interrupted_or_running"})
        record = dict(document=document, provider=provider, run=run, model=provider,
                      prompt=None, preprocessing="exif-rgb-png/1" if provider != "manual" else None,
                      tokens=None, usd=None if provider == "openai" else 0, failure=None)
        method, extract = providers.PROVIDERS[provider]
        start = time.monotonic()
        try:
            if provider == "manual":
                entry = read(source)
                if type(entry["milliseconds"]) != int or entry["milliseconds"] <= 0:
                    raise ValueError
                record["manual_ms"] = entry["milliseconds"]
                data = entry["fields"]
            else:
                data = providers.prepare(source)
            fields = extract(data, record, synthetic=synthetic)
            record["proposal"] = proposal(fields, uuid.uuid4().hex, method, record["model"],
                                          record["prompt"] or "local/1")
        except providers.Failure as exc:
            record["failure"] = str(exc)
        except Exception:
            record["failure"] = "invalid_output"
        record["processing_ms"] = round(1000 * (time.monotonic() - start))
        temp = safe(result.with_suffix(".tmp"))
        try:
            save(temp, record)
            os.replace(temp, result)
        finally:
            temp.unlink(missing_ok=True)
        if delete_source and not record["failure"]:
            source.unlink()
        if record["failure"]:
            raise CommandError(record["failure"])

