import logging
from datetime import datetime

logger = logging.getLogger(__name__)


def log(msg: str):
    logger.info(f"[{datetime.now()}]: {msg}")
