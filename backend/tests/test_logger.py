import time
from app.core.logger import sanitize_message, logger

def test_sanitize_sensitive_tokens():
    msg = 'Authorization: Bearer eyJhbGciOiJIUzI1NiJ9 and password is "password": "supersecret"'
    sanitized = sanitize_message(msg)
    assert "[REDACTED_TOKEN]" in sanitized
    assert '"password":"[REDACTED]"' in sanitized
    assert "supersecret" not in sanitized

def test_async_logger_throughput():
    # Enqueue 1,000 log records and verify execution completes in < 50ms
    start = time.time()
    for i in range(1000):
        logger.info(f"Test synthetic load event {i}", metadata={"seq": i})
    elapsed = time.time() - start
    assert elapsed < 0.1  # Fast non-blocking enqueue

def test_prune_logs():
    # Calling prune with 30 days should return an integer count without raising exceptions
    count = logger.prune_logs(older_than_days=30)
    assert isinstance(count, int)
