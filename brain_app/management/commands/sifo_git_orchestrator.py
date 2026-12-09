# -*- coding: utf-8 -*-
"""CLI for the three-store Git/SQLite orchestration architecture."""
import json
import logging
import signal
import time

from django.core.management.base import BaseCommand, CommandError

from brain_app import git_orchestration as orchestration

logger = logging.getLogger("sifo.git_orchestration")


class Command(BaseCommand):
    help = "Manage the primary, coding-notes, and real-work SQLite stores."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=(
            "init", "check", "status", "sync", "snapshot-primary", "snapshot-all", "search-context", "add-note",
            "start-work", "record-file", "auto-capture", "finish-work", "daemon",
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
        parser.add_argument("--interval", type=int, default=15)
        parser.add_argument("--snapshot-interval", type=int, default=900)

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
            elif action == "snapshot-all":
                result = orchestration.snapshot_all_stores()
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
            elif action == "daemon":
                self.run_daemon(opts["interval"], opts["snapshot_interval"])
                return
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))

    def run_daemon(self, interval, snapshot_interval):
        if not 3 <= int(interval) <= 300:
            raise CommandError("--interval harus 3..300 detik.")
        if not 60 <= int(snapshot_interval) <= 86_400:
            raise CommandError("--snapshot-interval harus 60..86400 detik.")
        stopping = False
        last_snapshot_revision = None
        last_snapshot_at = 0.0
        last_snapshot_attempt = 0.0

        def request_stop(signum, frame):
            nonlocal stopping
            stopping = True

        previous = {}
        for sig in (signal.SIGTERM, signal.SIGINT):
            previous[sig] = signal.signal(sig, request_stop)
        self.stdout.write("SIFO Git/SQLite orchestrator daemon aktif.")
        try:
            while not stopping:
                try:
                    result = orchestration.run_maintenance_once()
                    if not result["health"]["healthy"] or result["errors"]:
                        logger.error("Orchestration maintenance reported problems: %s", result)
                    elif any(result["synced"].values()) or any(result["synced_after_capture"].values()):
                        logger.info("Orchestration maintenance: %s", result)
                    revision = orchestration._store_revision_token()
                    now = time.monotonic()
                    if (revision != last_snapshot_revision
                            and now - last_snapshot_attempt >= min(int(snapshot_interval), 300)
                            and (last_snapshot_revision is None
                                 or now - last_snapshot_at >= int(snapshot_interval))):
                        last_snapshot_attempt = now
                        try:
                            snapshot = orchestration.snapshot_all_stores()
                            last_snapshot_revision = snapshot["revision"]
                            last_snapshot_at = time.monotonic()
                            logger.info("All three SQLite stores snapshotted to Git: %s", snapshot)
                        except Exception:
                            logger.exception("Git snapshot failed; it will be retried after the backoff.")
                except Exception:
                    logger.exception("Orchestration maintenance tick failed; retrying next interval.")
                for _ in range(int(interval)):
                    if stopping:
                        break
                    time.sleep(1)
        except orchestration.OrchestrationError as exc:
            raise CommandError(str(exc)) from exc

    def run_daemon(self, interval, snapshot_interval):
        if not 3 <= int(interval) <= 300:
            raise CommandError("--interval harus 3..300 detik.")
        if not 60 <= int(snapshot_interval) <= 86_400:
            raise CommandError("--snapshot-interval harus 60..86400 detik.")
        stopping = False
        last_snapshot_revision = None
        last_snapshot_at = 0.0
        last_snapshot_attempt = 0.0

        def request_stop(signum, frame):
            nonlocal stopping
            stopping = True

        previous = {}
        for sig in (signal.SIGTERM, signal.SIGINT):
            previous[sig] = signal.signal(sig, request_stop)
        self.stdout.write("SIFO Git/SQLite orchestrator daemon aktif.")
        try:
            while not stopping:
                try:
                    result = orchestration.run_maintenance_once()
                    if not result["health"]["healthy"] or result["errors"]:
                        logger.error("Orchestration maintenance reported problems: %s", result)
                    elif any(result["synced"].values()) or any(result["synced_after_capture"].values()):
                        logger.info("Orchestration maintenance: %s", result)
                    revision = orchestration._store_revision_token()
                    now = time.monotonic()
                    if (revision != last_snapshot_revision
                            and now - last_snapshot_attempt >= min(int(snapshot_interval), 300)
                            and (last_snapshot_revision is None
                                 or now - last_snapshot_at >= int(snapshot_interval))):
                        last_snapshot_attempt = now
                        try:
                            snapshot = orchestration.snapshot_all_stores()
                            last_snapshot_revision = snapshot["revision"]
                            last_snapshot_at = time.monotonic()
                            logger.info("All three SQLite stores snapshotted to Git: %s", snapshot)
                        except Exception:
                            logger.exception("Git snapshot failed; it will be retried after the backoff.")
                except Exception:
                    logger.exception("Orchestration maintenance tick failed; retrying next interval.")
                for _ in range(int(interval)):
                    if stopping:
                        break
                    time.sleep(1)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
            self.stdout.write("SIFO Git/SQLite orchestrator daemon berhenti.")
