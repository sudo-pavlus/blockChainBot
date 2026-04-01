"""Twitter/X scraper module for crypto bot.

Provides tools for scraping Twitter data and analyzing cryptocurrency sentiment.
Includes residential proxy rotation for reliable data collection.
Manages job queues for distributed scraping with Redis.
Uses PostgreSQL for large-scale Twitter data storage.
"""

from .proxy_rotator import (
    ProxyRotator,
    ProxyStats,
    get_proxy_rotator,
    reset_proxy_rotator,
)

# Import optional dependencies
_imports = []
_failed_imports = []

try:
    from .job_queue import JobQueue
    _imports.append("JobQueue")
except ImportError as e:
    _failed_imports.append(f"JobQueue (requires redis): {e}")

try:
    from .token_harvester import TokenHarvester
    _imports.append("TokenHarvester")
except ImportError as e:
    _failed_imports.append(f"TokenHarvester: {e}")

try:
    from .storage import TwitterStorage, get_twitter_storage, reset_twitter_storage
    _imports.extend(["TwitterStorage", "get_twitter_storage", "reset_twitter_storage"])
except ImportError as e:
    _failed_imports.append(f"TwitterStorage (requires psycopg2-binary): {e}")

try:
    from .workers import (
        TweetWorker,
        ProfileWorker,
        HashtagWorker,
        BaseWorker,
    )
    _imports.extend([
        "TweetWorker",
        "ProfileWorker",
        "HashtagWorker",
        "BaseWorker",
    ])
except ImportError as e:
    _failed_imports.append(f"Workers (requires httpx): {e}")

try:
    from .influencer_discovery import InfluencerDiscovery
    _imports.append("InfluencerDiscovery")
except ImportError as e:
    _failed_imports.append(f"InfluencerDiscovery (requires workers and storage): {e}")

try:
    from .scheduler import TwitterScraperScheduler, get_scheduler, reset_scheduler
    _imports.extend([
        "TwitterScraperScheduler",
        "get_scheduler",
        "reset_scheduler",
    ])
except ImportError as e:
    _failed_imports.append(f"TwitterScraperScheduler (requires apscheduler): {e}")

# Always include proxy rotator in exports
_imports.extend(["ProxyRotator", "ProxyStats", "get_proxy_rotator", "reset_proxy_rotator"])

__all__ = list(set(_imports))

__version__ = "1.0.0"

if _failed_imports:
    import logging
    logger = logging.getLogger(__name__)
    for msg in _failed_imports:
        logger.debug(f"Optional import unavailable: {msg}")


