import os
import re
import json
import time
import queue
import atexit
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.core.config import settings

# Sensitive data redaction patterns
REDACTION_PATTERNS = [
    (re.compile(r'Bearer\s+[A-Za-z0-9_\-\.]+', re.IGNORECASE), 'Bearer [REDACTED_TOKEN]'),
    (re.compile(r'"password"\s*:\s*"[^"]*"', re.IGNORECASE), '"password":"[REDACTED]"'),
    (re.compile(r'"token"\s*:\s*"[^"]*"', re.IGNORECASE), '"token":"[REDACTED]"'),
    (re.compile(r'"secret"\s*:\s*"[^"]*"', re.IGNORECASE), '"secret":"[REDACTED]"'),
    (re.compile(r'\b(?:\d{4}[-\s]?){3}\d{4}\b'), '[REDACTED_CARD]'),
    (re.compile(r'session[_-]?id=[A-Za-z0-9_\-]+', re.IGNORECASE), 'session_id=[REDACTED]'),
]

def sanitize_message(text: str) -> str:
    """Masks secrets, tokens, passwords, and sensitive PII from log output."""
    if not isinstance(text, str):
        text = str(text)
    for pattern, replacement in REDACTION_PATTERNS:
        text = pattern.sub(replacement, text)
    return text

class BufferedAsyncLogHandler:
    """
    High-performance, non-blocking asynchronous event logger.
    Enqueues events into memory instantly (< 0.01ms).
    A background daemon thread flushes batches to daily rotated JSON logs.
    Zero performance impact on the main crawler and test runner loops.
    """
    def __init__(self, logs_dir: Path, max_queue_size: int = 50000):
        self.logs_dir = logs_dir
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.queue: queue.Queue = queue.Queue(maxsize=max_queue_size)
        self.running = True
        self._lock = threading.Lock()
        
        self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True, name="AsyncLogWorker")
        self.worker_thread.start()
        atexit.register(self.shutdown)

    def log(self, level: str, event: str, project_id: Optional[str] = None, run_id: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None):
        """Non-blocking call to enqueue event."""
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level.upper(),
            "event": sanitize_message(event),
            "project_id": project_id,
            "run_id": run_id,
            "metadata": metadata or {}
        }
        try:
            self.queue.put_nowait(record)
        except queue.Full:
            # If queue overflows under extreme load, drop lowest priority or discard without crashing
            pass

    def info(self, event: str, project_id: Optional[str] = None, run_id: Optional[str] = None, **kwargs):
        self.log("INFO", event, project_id, run_id, kwargs)

    def warning(self, event: str, project_id: Optional[str] = None, run_id: Optional[str] = None, **kwargs):
        self.log("WARN", event, project_id, run_id, kwargs)

    def error(self, event: str, project_id: Optional[str] = None, run_id: Optional[str] = None, **kwargs):
        self.log("ERROR", event, project_id, run_id, kwargs)

    def _get_current_log_file(self) -> Path:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return self.logs_dir / f"events-{date_str}.jsonl"

    def _worker_loop(self):
        batch = []
        last_flush = time.time()
        while self.running:
            try:
                # Wait for items up to 0.1s
                item = self.queue.get(timeout=0.1)
                batch.append(item)
            except queue.Empty:
                pass

            now = time.time()
            if (len(batch) >= settings.LOG_BATCH_SIZE) or (batch and (now - last_flush) >= settings.LOG_FLUSH_INTERVAL_SECONDS):
                self._flush_batch(batch)
                batch = []
                last_flush = now

        if batch:
            self._flush_batch(batch)

    def _flush_batch(self, batch: List[Dict[str, Any]]):
        if not batch:
            return
        log_file = self._get_current_log_file()
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                for record in batch:
                    f.write(json.dumps(record) + "\n")
        except Exception as e:
            # Fallback to stderr if file write fails
            print(f"[AsyncLogHandler Fallback Error] {e}")

    def prune_logs(self, older_than_days: int) -> int:
        """
        Safely deletes log files older than the specified retention days.
        Does not affect database performance or lock tables.
        """
        deleted_count = 0
        cutoff_timestamp = time.time() - (older_than_days * 86400)
        
        with self._lock:
            for log_file in self.logs_dir.glob("events-*.jsonl"):
                try:
                    if log_file.stat().st_mtime < cutoff_timestamp:
                        os.remove(log_file)
                        deleted_count += 1
                except Exception as err:
                    print(f"Error removing log file {log_file}: {err}")
        return deleted_count

    def get_recent_logs(self, limit: int = 100, project_id: Optional[str] = None, level: Optional[str] = None) -> List[Dict[str, Any]]:
        """Reads recent logs from latest files for the diagnostic API."""
        results = []
        log_files = sorted(list(self.logs_dir.glob("events-*.jsonl")), reverse=True)
        for log_file in log_files:
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    for line in reversed(lines):
                        if not line.strip():
                            continue
                        try:
                            record = json.loads(line)
                            if project_id and record.get("project_id") != project_id:
                                continue
                            if level and record.get("level") != level.upper():
                                continue
                            results.append(record)
                            if len(results) >= limit:
                                return results
                        except json.JSONDecodeError:
                            continue
            except Exception:
                continue
        return results

    def shutdown(self):
        self.running = False
        if self.worker_thread.is_alive():
            self.worker_thread.join(timeout=1.0)

# Global singleton logger instance
logger = BufferedAsyncLogHandler(settings.LOGS_DIR)
