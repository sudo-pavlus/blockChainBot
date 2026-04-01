"""
Twitter/X scraper scheduler for managing periodic scraping jobs.

Manages periodic scraping of tweets, profiles, and hashtags using APScheduler.
Coordinates token harvesting, job queueing, and worker management.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from threading import Thread, Event

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.job import Job

from config.settings import RedisConfig
from .job_queue import JobQueue
from .token_harvester import TokenHarvester
from .workers import TweetWorker, ProfileWorker, HashtagWorker

logger = logging.getLogger(__name__)


class TwitterScraperScheduler:
    """
    Manages periodic Twitter/X scraping jobs and worker coordination.
    
    Features:
    - Schedule tweet search jobs at regular intervals (15-30 minutes)
    - Schedule profile scraping jobs (every few hours)
    - Schedule hashtag trending jobs (hourly)
    - Automatic token harvesting and refresh
    - Worker health monitoring
    - Graceful shutdown with cleanup
    """
    
    # Default crypto keywords for scraping
    DEFAULT_KEYWORDS = [
        "bitcoin",
        "ethereum", 
        "crypto",
        "altcoin",
        "defi",
        "$BTC",
        "$ETH",
    ]
    
    def __init__(
        self,
        redis_host: str = None,
        redis_port: int = None,
        redis_db: int = 0,
        redis_password: str = None,
    ):
        """
        Initialize the Twitter scraper scheduler.
        
        Args:
            redis_host: Redis host (from RedisConfig if not provided)
            redis_port: Redis port (from RedisConfig if not provided)
            redis_db: Redis database number
            redis_password: Redis password (from RedisConfig if not provided)
        """
        self.redis_host = redis_host or RedisConfig.REDIS_HOST
        self.redis_port = redis_port or RedisConfig.REDIS_PORT
        self.redis_db = redis_db
        self.redis_password = redis_password or RedisConfig.REDIS_PASSWORD
        
        # Initialize components
        self.job_queue: Optional[JobQueue] = None
        self.token_harvester: Optional[TokenHarvester] = None
        self.scheduler: Optional[BackgroundScheduler] = None
        
        # Worker management
        self.workers: Dict[str, List] = {
            "tweet": [],
            "profile": [],
            "hashtag": [],
        }
        self.worker_threads: Dict[str, List[Thread]] = {
            "tweet": [],
            "profile": [],
            "hashtag": [],
        }
        
        # Scheduled jobs
        self.scheduled_jobs: Dict[str, Job] = {}
        
        # Control flags
        self._running = False
        self._stop_event = Event()
        
        # Stats tracking
        self.stats = {
            "started_at": None,
            "jobs_enqueued": 0,
            "workers_started": 0,
            "token_refreshes": 0,
        }
    
    async def start(
        self,
        start_token_harvester: bool = True,
        start_scheduler: bool = True,
    ) -> bool:
        """
        Initialize scheduler and token harvester.
        
        Args:
            start_token_harvester: Whether to start the token harvester
            start_scheduler: Whether to start the APScheduler
            
        Returns:
            True if startup successful, False otherwise
        """
        try:
            logger.info("Starting Twitter scraper scheduler...")
            
            # Initialize job queue
            self.job_queue = JobQueue(
                host=self.redis_host,
                port=self.redis_port,
                db=self.redis_db,
                password=self.redis_password,
            )
            logger.info("Initialized JobQueue")
            
            # Initialize token harvester if requested
            if start_token_harvester:
                self.token_harvester = TokenHarvester(
                    redis_host=self.redis_host,
                    redis_port=self.redis_port,
                    redis_db=self.redis_db,
                    headless=True,
                    timeout=30000,
                )
                success = await self.token_harvester.start()
                if not success:
                    logger.error("Failed to start token harvester")
                    # Continue anyway - tokens might be cached
                logger.info("Initialized TokenHarvester")
            
            # Initialize APScheduler
            if start_scheduler:
                self.scheduler = BackgroundScheduler()
                self.scheduler.start()
                logger.info("Initialized APScheduler")
            
            self._running = True
            self.stats["started_at"] = datetime.utcnow().isoformat()
            
            logger.info("Twitter scraper scheduler started successfully")
            return True
        
        except Exception as e:
            logger.error(f"Error starting scheduler: {e}", exc_info=True)
            await self.stop()
            return False
    
    def add_tweet_search_jobs(
        self,
        keywords: Optional[List[str]] = None,
        interval_minutes: int = 15,
    ) -> List[str]:
        """
        Schedule tweet search jobs at regular intervals.
        
        Args:
            keywords: Keywords to search (uses DEFAULT_KEYWORDS if not provided)
            interval_minutes: Interval between job executions (15-30 recommended)
            
        Returns:
            List of scheduled job IDs
        """
        if not self._running:
            logger.warning("Scheduler not running, cannot add jobs")
            return []
        
        if keywords is None:
            keywords = self.DEFAULT_KEYWORDS
        
        if not keywords:
            logger.warning("No keywords provided for tweet search jobs")
            return []
        
        job_ids = []
        
        try:
            for keyword in keywords:
                # Create job function
                def enqueue_tweet_job(kw=keyword):
                    if self.job_queue:
                        job_id = self.job_queue.enqueue_tweet_job(kw, limit=100)
                        self.stats["jobs_enqueued"] += 1
                        logger.info(f"Enqueued tweet job for '{kw}'")
                        return job_id
                
                # Schedule the job
                trigger = IntervalTrigger(minutes=interval_minutes)
                job = self.scheduler.add_job(
                    enqueue_tweet_job,
                    trigger=trigger,
                    name=f"tweet-search-{keyword}",
                    id=f"tweet-search-{keyword}",
                    replace_existing=True,
                )
                
                self.scheduled_jobs[f"tweet-search-{keyword}"] = job
                job_ids.append(job.id)
                logger.info(
                    f"Scheduled tweet search job for '{keyword}' "
                    f"every {interval_minutes} minutes"
                )
        
        except Exception as e:
            logger.error(f"Error adding tweet search jobs: {e}", exc_info=True)
        
        return job_ids
    
    def add_profile_scrape_jobs(
        self,
        usernames: List[str],
        interval_hours: int = 4,
    ) -> List[str]:
        """
        Schedule profile scraping jobs at regular intervals.
        
        Args:
            usernames: Twitter usernames to scrape
            interval_hours: Interval between job executions (4 hours recommended)
            
        Returns:
            List of scheduled job IDs
        """
        if not self._running:
            logger.warning("Scheduler not running, cannot add jobs")
            return []
        
        if not usernames:
            logger.warning("No usernames provided for profile scrape jobs")
            return []
        
        job_ids = []
        
        try:
            for username in usernames:
                # Create job function
                def enqueue_profile_job(user=username):
                    if self.job_queue:
                        job_id = self.job_queue.enqueue_profile_job(user)
                        self.stats["jobs_enqueued"] += 1
                        logger.info(f"Enqueued profile job for '@{user}'")
                        return job_id
                
                # Schedule the job
                trigger = IntervalTrigger(hours=interval_hours)
                job = self.scheduler.add_job(
                    enqueue_profile_job,
                    trigger=trigger,
                    name=f"profile-scrape-{username}",
                    id=f"profile-scrape-{username}",
                    replace_existing=True,
                )
                
                self.scheduled_jobs[f"profile-scrape-{username}"] = job
                job_ids.append(job.id)
                logger.info(
                    f"Scheduled profile scrape job for '@{username}' "
                    f"every {interval_hours} hours"
                )
        
        except Exception as e:
            logger.error(f"Error adding profile scrape jobs: {e}", exc_info=True)
        
        return job_ids
    
    def add_hashtag_jobs(
        self,
        tags: List[str],
        interval_hours: int = 1,
    ) -> List[str]:
        """
        Schedule hashtag scraping jobs (trending/volume analysis).
        
        Args:
            tags: Hashtags to track (without # symbol)
            interval_hours: Interval between job executions (1 hour recommended)
            
        Returns:
            List of scheduled job IDs
        """
        if not self._running:
            logger.warning("Scheduler not running, cannot add jobs")
            return []
        
        if not tags:
            logger.warning("No tags provided for hashtag jobs")
            return []
        
        job_ids = []
        
        try:
            for tag in tags:
                # Ensure tag doesn't have # prefix
                tag = tag.lstrip("#")
                
                # Create job function
                def enqueue_hashtag_job(t=tag):
                    if self.job_queue:
                        job_id = self.job_queue.enqueue_hashtag_job(t)
                        self.stats["jobs_enqueued"] += 1
                        logger.info(f"Enqueued hashtag job for '#{t}'")
                        return job_id
                
                # Schedule the job
                trigger = IntervalTrigger(hours=interval_hours)
                job = self.scheduler.add_job(
                    enqueue_hashtag_job,
                    trigger=trigger,
                    name=f"hashtag-scrape-{tag}",
                    id=f"hashtag-scrape-{tag}",
                    replace_existing=True,
                )
                
                self.scheduled_jobs[f"hashtag-scrape-{tag}"] = job
                job_ids.append(job.id)
                logger.info(
                    f"Scheduled hashtag job for '#{tag}' "
                    f"every {interval_hours} hours"
                )
        
        except Exception as e:
            logger.error(f"Error adding hashtag jobs: {e}", exc_info=True)
        
        return job_ids
    
    def start_workers(
        self,
        num_tweet_workers: int = 2,
        num_profile_workers: int = 1,
        num_hashtag_workers: int = 1,
    ) -> Dict[str, int]:
        """
        Start worker instances for processing jobs.
        
        Args:
            num_tweet_workers: Number of TweetWorker instances to start
            num_profile_workers: Number of ProfileWorker instances to start
            num_hashtag_workers: Number of HashtagWorker instances to start
            
        Returns:
            Dict with counts of started workers by type
        """
        if not self._running:
            logger.warning("Scheduler not running, cannot start workers")
            return {}
        
        if not self.job_queue:
            logger.error("JobQueue not initialized")
            return {}
        
        started_counts = {
            "tweet": 0,
            "profile": 0,
            "hashtag": 0,
        }
        
        try:
            # Start tweet workers
            for i in range(num_tweet_workers):
                worker = TweetWorker(job_queue=self.job_queue)
                thread = Thread(
                    target=self._worker_loop,
                    args=(worker, "tweet"),
                    name=f"TweetWorker-{i}",
                    daemon=False,
                )
                thread.start()
                self.workers["tweet"].append(worker)
                self.worker_threads["tweet"].append(thread)
                started_counts["tweet"] += 1
                logger.info(f"Started TweetWorker-{i}")
            
            # Start profile workers
            for i in range(num_profile_workers):
                worker = ProfileWorker(job_queue=self.job_queue)
                thread = Thread(
                    target=self._worker_loop,
                    args=(worker, "profile"),
                    name=f"ProfileWorker-{i}",
                    daemon=False,
                )
                thread.start()
                self.workers["profile"].append(worker)
                self.worker_threads["profile"].append(thread)
                started_counts["profile"] += 1
                logger.info(f"Started ProfileWorker-{i}")
            
            # Start hashtag workers
            for i in range(num_hashtag_workers):
                worker = HashtagWorker(job_queue=self.job_queue)
                thread = Thread(
                    target=self._worker_loop,
                    args=(worker, "hashtag"),
                    name=f"HashtagWorker-{i}",
                    daemon=False,
                )
                thread.start()
                self.workers["hashtag"].append(worker)
                self.worker_threads["hashtag"].append(thread)
                started_counts["hashtag"] += 1
                logger.info(f"Started HashtagWorker-{i}")
            
            total_workers = sum(started_counts.values())
            self.stats["workers_started"] = total_workers
            logger.info(f"Started {total_workers} total workers")
        
        except Exception as e:
            logger.error(f"Error starting workers: {e}", exc_info=True)
        
        return started_counts
    
    def _worker_loop(self, worker: Any, worker_type: str) -> None:
        """
        Worker event loop that processes jobs.
        
        Args:
            worker: Worker instance to run
            worker_type: Type of worker (tweet, profile, hashtag)
        """
        try:
            logger.info(f"Starting worker loop for {worker_type} worker")
            
            # Run worker's async event loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                loop.run_until_complete(
                    self._run_worker_until_stop(worker, worker_type)
                )
            finally:
                loop.close()
        
        except Exception as e:
            logger.error(f"Error in {worker_type} worker loop: {e}", exc_info=True)
    
    async def _run_worker_until_stop(self, worker: Any, worker_type: str) -> None:
        """
        Run worker until stop event is triggered.
        
        Args:
            worker: Worker instance to run
            worker_type: Type of worker
        """
        try:
            # Start the worker (if it has a start method)
            if hasattr(worker, 'start'):
                await worker.start()
            
            # Process jobs until stop event
            while not self._stop_event.is_set():
                try:
                    # Process one job
                    if hasattr(worker, 'process_job'):
                        await worker.process_job()
                    
                    # Small delay to prevent busy-waiting
                    await asyncio.sleep(0.5)
                
                except Exception as e:
                    logger.error(f"Error processing job in {worker_type} worker: {e}")
                    await asyncio.sleep(1)  # Back off on error
        
        except Exception as e:
            logger.error(f"Error in worker loop for {worker_type}: {e}", exc_info=True)
        finally:
            # Stop the worker (if it has a stop method)
            if hasattr(worker, 'stop'):
                try:
                    await worker.stop()
                except Exception as e:
                    logger.error(f"Error stopping {worker_type} worker: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current status of scheduler, workers, and queues.
        
        Returns:
            Dictionary with status information
        """
        status = {
            "running": self._running,
            "timestamp": datetime.utcnow().isoformat(),
            "stats": dict(self.stats),
        }
        
        # Scheduler status
        if self.scheduler:
            status["scheduler"] = {
                "running": self.scheduler.running,
                "scheduled_jobs": len(self.scheduled_jobs),
                "jobs": [
                    {
                        "id": job.id,
                        "name": job.name,
                        "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                    }
                    for job in self.scheduler.get_jobs()
                ],
            }
        else:
            status["scheduler"] = {"running": False, "scheduled_jobs": 0, "jobs": []}
        
        # Worker status
        worker_counts = {
            "tweet": len(self.workers["tweet"]),
            "profile": len(self.workers["profile"]),
            "hashtag": len(self.workers["hashtag"]),
        }
        worker_alive = {
            "tweet": sum(1 for t in self.worker_threads["tweet"] if t.is_alive()),
            "profile": sum(1 for t in self.worker_threads["profile"] if t.is_alive()),
            "hashtag": sum(1 for t in self.worker_threads["hashtag"] if t.is_alive()),
        }
        
        status["workers"] = {
            "total_started": worker_counts,
            "currently_alive": worker_alive,
        }
        
        # Queue status
        if self.job_queue:
            try:
                queue_stats = self.job_queue.get_queue_stats()
                status["queues"] = queue_stats
            except Exception as e:
                logger.error(f"Error getting queue stats: {e}")
                status["queues"] = {"error": str(e)}
        else:
            status["queues"] = {"error": "JobQueue not initialized"}
        
        # Token harvester status
        if self.token_harvester:
            status["token_harvester"] = {
                "running": self.token_harvester.is_alive(),
            }
        else:
            status["token_harvester"] = {"running": False}
        
        return status
    
    async def stop(self) -> None:
        """
        Gracefully shutdown the scheduler and all workers.
        
        Stops:
        - Scheduler (no new jobs enqueued)
        - Workers (finish current jobs then exit)
        - Token harvester
        """
        try:
            logger.info("Stopping Twitter scraper scheduler...")
            
            # Signal all workers to stop
            self._stop_event.set()
            
            # Stop scheduler to prevent new job enqueuing
            if self.scheduler and self.scheduler.running:
                self.scheduler.shutdown(wait=True)
                logger.info("Scheduler stopped")
            
            # Wait for workers to finish gracefully
            logger.info("Waiting for workers to finish...")
            for worker_type, threads in self.worker_threads.items():
                for thread in threads:
                    if thread.is_alive():
                        thread.join(timeout=10)
                        if thread.is_alive():
                            logger.warning(f"{worker_type} worker thread did not stop gracefully")
            
            logger.info("All workers stopped")
            
            # Stop token harvester
            if self.token_harvester:
                await self.token_harvester.stop()
                logger.info("Token harvester stopped")
            
            # Close job queue
            if self.job_queue:
                self.job_queue.close()
                logger.info("JobQueue closed")
            
            self._running = False
            logger.info("Twitter scraper scheduler stopped")
        
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}", exc_info=True)
    
    def pause_scheduler(self) -> bool:
        """
        Pause the scheduler (stops new job enqueuing).
        
        Returns:
            True if successful
        """
        try:
            if self.scheduler and self.scheduler.running:
                self.scheduler.pause()
                logger.info("Scheduler paused")
                return True
            return False
        except Exception as e:
            logger.error(f"Error pausing scheduler: {e}", exc_info=True)
            return False
    
    def resume_scheduler(self) -> bool:
        """
        Resume the scheduler (resumes job enqueuing).
        
        Returns:
            True if successful
        """
        try:
            if self.scheduler and not self.scheduler.running:
                self.scheduler.resume()
                logger.info("Scheduler resumed")
                return True
            return False
        except Exception as e:
            logger.error(f"Error resuming scheduler: {e}", exc_info=True)
            return False
    
    def remove_job(self, job_id: str) -> bool:
        """
        Remove a scheduled job.
        
        Args:
            job_id: Job ID to remove
            
        Returns:
            True if successful
        """
        try:
            if self.scheduler:
                self.scheduler.remove_job(job_id)
                if job_id in self.scheduled_jobs:
                    del self.scheduled_jobs[job_id]
                logger.info(f"Removed job: {job_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error removing job {job_id}: {e}", exc_info=True)
            return False
    
    def get_jobs(self) -> List[Dict[str, Any]]:
        """
        Get all scheduled jobs.
        
        Returns:
            List of job information dictionaries
        """
        jobs = []
        try:
            if self.scheduler:
                for job in self.scheduler.get_jobs():
                    jobs.append({
                        "id": job.id,
                        "name": job.name,
                        "trigger": str(job.trigger),
                        "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                        "last_run_time": job.last_run_time.isoformat() if job.last_run_time else None,
                    })
        except Exception as e:
            logger.error(f"Error getting jobs: {e}", exc_info=True)
        
        return jobs


# Singleton instance for module-level access
_scheduler_instance: Optional[TwitterScraperScheduler] = None


def get_scheduler(
    redis_host: str = None,
    redis_port: int = None,
    redis_db: int = 0,
    redis_password: str = None,
) -> TwitterScraperScheduler:
    """
    Get or create the global scheduler instance.
    
    Args:
        redis_host: Redis host
        redis_port: Redis port
        redis_db: Redis database
        redis_password: Redis password
        
    Returns:
        TwitterScraperScheduler instance
    """
    global _scheduler_instance
    
    if _scheduler_instance is None:
        _scheduler_instance = TwitterScraperScheduler(
            redis_host=redis_host,
            redis_port=redis_port,
            redis_db=redis_db,
            redis_password=redis_password,
        )
    
    return _scheduler_instance


def reset_scheduler() -> None:
    """Reset the global scheduler instance."""
    global _scheduler_instance
    _scheduler_instance = None
