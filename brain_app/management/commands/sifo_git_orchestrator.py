# -*- coding: utf-8 -*-
"""CLI and systemd worker for SIFO's three-store Git/SQLite orchestration."""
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
            "init", "check", "status", "sync", "snapshot-primary", "snapshot-all",
            "restore", "cache-sync", "cache-status",
            "search-context", "add-note", "start-work", "record-file",
            "auto-capture", "finish-work", "daemon",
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
        parser.add_argument("--cache-sync-interval", type=int, default=21_600)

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
            elif action == "restore":
                result = orchestration.restore_stores()
            elif action == "cache-sync":
                result = orchestration.sync_github_cache()
            elif action == "cache-status":
                result = orchestration.github_cache_status()
            elif action == "search-context":
                result = orchestration.search_context(opts["query"], opts["limit"])
            elif action == "add-note":
                result = orchestration.add_coding_note(
                    opts["project"], opts["title"], opts["body"]
                )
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
                self.run_daemon(
                    opts["interval"], opts["snapshot_interval"],
                    opts["cache_sync_interval"],
                )
                return
            else:
                raise CommandError(f"Action tidak dikenal: {action}")
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
        except orchestration.OrchestrationError as exc:
            raise CommandError(str(exc)) from exc

    def run_daemon(self, interval, snapshot_interval, cache_sync_interval=21_600):
        if not 3 <= int(interval) <= 300:
            raise CommandError("--interval harus 3..300 detik.")
        if not 60 <= int(snapshot_interval) <= 86_400:
            raise CommandError("--snapshot-interval harus 60..86400 detik.")
        if not 600 <= int(cache_sync_interval) <= 604_800:
            raise CommandError("--cache-sync-interval harus 600..604800 detik.")

        stopping = False
        last_snapshot_revision = None
        last_snapshot_at = 0.0
        last_snapshot_attempt = 0.0
        last_cache_sync_at = time.monotonic() - int(cache_sync_interval)

        def request_stop(signum, frame):
            nonlocal stopping
            stopping = True

        previous_handlers = {}
        for sig in (signal.SIGTERM, signal.SIGINT):
            previous_handlers[sig] = signal.signal(sig, request_stop)

        self.stdout.write("SIFO Git/SQLite orchestrator daemon aktif.")
        try:
            while not stopping:
                try:
                    result = orchestration.run_maintenance_once()
                    if not result["health"]["healthy"]:
                        logger.error("Orchestration stores are unhealthy: %s", result["health"])
                        try:
                            restored = orchestration.restore_stores()
                            health_after = orchestration.check()
                            if health_after["healthy"]:
                                logger.warning("Automatic three-store recovery succeeded: %s", restored)
                            else:
                                logger.critical("Automatic recovery finished but health checks still fail: %s", health_after)
                        except Exception:
                            logger.exception(
                                "Automatic recovery could not complete; current DB files and Git history were preserved."
                            )
                    elif result["errors"]:
                        logger.error("Orchestration maintenance reported problems: %s", result)
                    elif any(result["synced"].values()) or any(result["synced_after_capture"].values()):
                        logger.info("Orchestration maintenance: %s", result)

                    revision = orchestration._store_revision_token()
                    now = time.monotonic()
                    retry_after = min(int(snapshot_interval), 300)
                    snapshot_due = (
                        revision != last_snapshot_revision
                        and now - last_snapshot_attempt >= retry_after
                        and (
                            last_snapshot_revision is None
                            or now - last_snapshot_at >= int(snapshot_interval)
                        )
                    )
                    if snapshot_due:
                        last_snapshot_attempt = now
                        try:
                            snapshot = orchestration.snapshot_all_stores()
                            last_snapshot_revision = snapshot["revision"]
                            last_snapshot_at = time.monotonic()
                            logger.info("All three SQLite stores snapshotted to Git: %s", snapshot)
                        except Exception:
                            logger.exception(
                                "Git snapshot failed; it will be retried after the backoff."
                            )

                    if now - last_cache_sync_at >= int(cache_sync_interval):
                        last_cache_sync_at = now
                        try:
                            cache = orchestration.sync_github_cache()
                            if cache.get("synchronized"):
                                logger.info("GitHub repository mirror updated: %s", cache)
                            elif cache.get("available"):
                                logger.warning(
                                    "GitHub offline/unavailable; retained local repository cache."
                                )
                            else:
                                logger.warning("Local GitHub mirror unavailable: %s", cache)
                        except Exception:
                            logger.exception(
                                "GitHub mirror sync failed; existing local cache was retained."
                            )
                except Exception:
                    logger.exception(
                        "Orchestration maintenance tick failed; checking whether safe restore is required."
                    )
                    try:
                        health = orchestration.check()
                        if not health["healthy"]:
                            restored = orchestration.restore_stores()
                            logger.warning("Automatic three-store recovery completed: %s", restored)
                    except Exception:
                        logger.exception(
                            "Automatic recovery failed; existing database files and Git history were preserved."
                        )

                for _ in range(int(interval)):
                    if stopping:
                        break
                    time.sleep(1)
        finally:
            for sig, handler in previous_handlers.items():
                signal.signal(sig, handler)
            self.stdout.write("SIFO Git/SQLite orchestrator daemon berhenti.")
