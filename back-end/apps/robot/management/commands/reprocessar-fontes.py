"""Replay saved document evidence locally, without Drive, DB writes or API calls."""

import importlib
import hashlib
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.robot.extraction.document import ExtractedPage
from apps.robot.extraction.service import inspect_pages
from apps.robot.extraction.reporting import audit_result, possible_duplicates, reference_catalog
from apps.robot.extraction.coverage import source_progress, work_queue
from apps.robot.publication_receipts import apply_receipts
from apps.robot.extraction.reconciliation import reconcile_eloy


def evidence_path(value, report_path):
    path = Path(value).resolve()
    if not path.exists():
        # Baselines written with paths relative to the repository remain portable
        # when manage.py is invoked from back-end instead of the repository root.
        path = report_path.parent / Path(value).parent.name / Path(value).name
    path = path.resolve()
    if not path.is_relative_to(report_path.parent):
        raise ValueError("Evidence outside report directory")
    return path


class Command(BaseCommand):
    help = "Reprocessa evidências de uma prévia local com parsers atuais, preservando a entrada."

    def add_arguments(self, parser):
        parser.add_argument("--input-report", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        parser.add_argument("--source", action="append", default=[])
        parser.add_argument("--publication-receipts", type=Path, help="Comprovantes de conferência de publicação por versão")

    def handle(self, *args, **options):
        original = options["input_report"].resolve()
        output = options["output"].resolve()
        if original == output or original.parent != output.parent:
            raise CommandError("Use outro nome de relatório no mesmo diretório da entrada.")
        try:
            baseline = json.loads(original.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise CommandError("Relatório de entrada indisponível ou inválido.") from None
        known = {source["code"] for source in baseline["sources"]}
        if set(options["source"]) - known:
            raise CommandError("Fonte ausente do relatório de entrada.")
        write_report = importlib.import_module("apps.robot.management.commands.extrair-fontes").Command.write_report
        report = {"mode": "replay", "status": "running", "input_report": str(original),
                  "started_at": timezone.now().isoformat(), "sources": [], "documents": [],
                  "errors": [], "mapped": 0, "staged": 0, "imported": 0}
        results = []
        evidence_dir = output.parent / (output.stem + "-documents")
        try:
            input_evidence = {evidence_path(row["evidence_file"], original) for row in baseline["documents"] if row.get("evidence_file")}
        except ValueError:
            raise CommandError("Evidências devem ficar no diretório do relatório de entrada.") from None
        if any(path.is_relative_to(evidence_dir) for path in input_evidence):
            raise CommandError("A saída não pode substituir evidências de entrada.")
        write_report(output, report)
        for source in baseline["sources"]:
            if options["source"] and source["code"] not in options["source"]:
                continue
            code = source["code"]
            summary = {key: source[key] for key in ("code", "folder_id", "files", "tables") if key in source}
            report["sources"].append(summary)
            for old in (row for row in baseline["documents"] if row["source"] == code):
                row = {key: old[key] for key in ("source", "file_id", "filename", "project", "drive_url", "size", "mime_type") if key in old}
                report["documents"].append(row)
                if not old.get("evidence_file"):
                    row.update(error=old.get("error", "EVIDENCIA_AUSENTE"), error_reason=old.get("error_reason", "EVIDENCIA_AUSENTE"))
                    report["errors"].append({"source": code, "file_id": row["file_id"], "error": row["error"]})
                    continue
                try:
                    path = evidence_path(old["evidence_file"], original)
                    evidence = json.loads(path.read_text(encoding="utf-8"))
                    pages = [ExtractedPage(**page) for page in evidence["pages"]]
                    result = inspect_pages(pages, evidence["filename"], evidence["context"], source["folder_id"], evidence["content_sha256"])
                    # An untrusted file ID must not turn into an arbitrary write path.
                    target_path = evidence_dir / (hashlib.sha256(row["file_id"].encode()).hexdigest() + ".json")
                    write_report(target_path, result)
                    row.update(parser=result["parser_version"], units=len(result["units"]), warnings=result["warnings"],
                               evidence_file=str(target_path), previous_extraction={"parser": evidence["parser_version"], "units": len(evidence["units"])},
                               **audit_result(result))
                    results.append((code, row["file_id"], result))
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    row["error"] = type(exc).__name__
                    report["errors"].append({"source": code, "file_id": row["file_id"], "error": row["error"]})
                write_report(output, report)
            documents = [row for row in report["documents"] if row["source"] == code]
            summary.update(processed=len(documents), units=sum(row.get("units", 0) for row in documents),
                           pending_units=sum(row.get("pending_units", 0) for row in documents),
                           zero_unit_documents=sum(row.get("zero_units", False) for row in documents),
                           failed_documents=sum("error" in row for row in documents))
            summary["status"] = "partial" if summary["failed_documents"] or len(documents) != source.get("tables", len(documents)) else "complete"
            summary["progress"] = source_progress(summary, documents)
            if source.get("status") == "failed" and not documents:
                summary.update(status="failed", error=source.get("error", "SOURCE_SCAN_FAILED"))
                report["errors"].append({"source": code, "error": summary["error"]})
            self.stdout.write(f"Fonte {code}: {summary['units']} candidatos; {summary['failed_documents']} falhas.")
        report['reference_reconciliation'] = reconcile_eloy(results)
        for code, file_id, result in results:
            row = next(row for row in report['documents'] if row['source'] == code and row['file_id'] == file_id)
            row.update(audit_result(result))
            write_report(Path(row['evidence_file']), result)
        for summary in report['sources']:
            documents = [row for row in report['documents'] if row['source'] == summary['code']]
            summary['progress'] = source_progress(summary, documents)
        if options["publication_receipts"]:
            receipts = json.loads(options["publication_receipts"].read_text(encoding="utf-8"))
            apply_receipts(report["sources"], report["documents"], receipts)
        report.update(mapped=sum(s["units"] for s in report["sources"]),
                      possible_duplicates=possible_duplicates(results), references=reference_catalog(results),
                      work_queue=work_queue(report["sources"]),
                      finished_at=timezone.now().isoformat())
        report["status"] = "partial" if any(s["status"] != "complete" for s in report["sources"]) else "complete"
        write_report(output, report)
        self.stdout.write(f"{report['mapped']} candidatos; {len(report['possible_duplicates'])} grupos entre fontes para revisão. {output}")
