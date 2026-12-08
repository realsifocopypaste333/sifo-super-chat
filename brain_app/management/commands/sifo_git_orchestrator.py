# -*- coding: utf-8 -*-
"""CLI for the three-store Git/SQLite orchestration architecture."""
import json

from django.core.management.base import BaseCommand, CommandError

from brain_app import git_orchestration as orchestration


class Command(BaseCommand):
    help = "Manage the primary, coding-notes, and real-work SQLite stores."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=(
            "init", "check", "status", "sync", "snapshot-primary", "search-context", "add-note",
            "start-work", "record-file", "auto-capture", "finish-work",
        ))
        parser.add_argument("--query", default="")
        parser.add_argument("--limit", type=int, default=8)
        parser.add_argument("--project", default="")
        parser.add_argument("--title", default="")
        parser.add_argument("--body", default="")
        parser.add_argument("--project-root", default="")
        parser.add_argument("--goal", default="")
        parser.add_argument("--session", default="")
        parser.add_argument("--path", default="")
        parser.add_argument("--operation", default="modified")
        parser.add_argument("--test-result", default="")
        parser.add_argument("--status", default="completed")

    def handle(self, *args, **opts):
        action = opts["action"]
        try:
            if action == "init":
                result = orchestration.initialize()
            elif action == "check":
                result = orchestration.check()
                if not result["healthy"]:
                    raise CommandError(json.dumps(result, ensure_ascii=False, indent=2))
            elif action == "status":
                result = orchestration.status()
            elif action == "sync":
                result = orchestration.sync_outboxes()
            elif action == "snapshot-primary":
                result = orchestration.snapshot_primary()
            elif action == "search-context":
                result = orchestration.search_context(opts["query"], opts["limit"])
            elif action == "add-note":
                result = orchestration.add_coding_note(opts["project"], opts["title"], opts["body"])
            elif action == "start-work":
                result = orchestration.start_work(opts["project_root"], opts["goal"])
            elif action == "record-file":
                result = orchestration.record_file_change(
                    opts["session"], opts["path"], opts["operation"], opts["test_result"]
                )
            elif action == "auto-capture":
                result = orchestration.capture_workspace(opts["session"])
            elif action == "finish-work":
                result = orchestration.finish_work(opts["session"], opts["status"])
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
        except orchestration.OrchestrationError as exc:
            raise CommandError(str(exc)) from exc
