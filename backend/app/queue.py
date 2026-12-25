import os

from redis import Redis
from rq import Queue

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379")

redis_connection = Redis.from_url(REDIS_URL)

ocr_queue = Queue(
    "ocr",
    connection=redis_connection,
    default_timeout=600,
)

ml_queue = Queue(
    "ml",
    connection=redis_connection,
    default_timeout=1800,
)

tts_queue = Queue(
    "tts",
    connection=redis_connection,
    default_timeout=1800,
)