"""
Redis-based job queue system for Twitter scraper.
Manages tweet, profile, and hashtag scraping jobs with worker coordination.
"""

import json
import logging
import time
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

import redis
from redis.connection import ConnectionPool

from config.settings import RedisConfig

logger = logging.getLogger(__name__)


class JobQueue:
    """
    Redis-based job queue for managing Twitter scraping tasks.
    
    Maintains 4 queues:
    - tweets: Tweet search jobs
    - profiles: Profile scraping jobs
    - hashtags: Hashtag scraping jobs
    - retry: Failed jobs awaiting retry
    
    Also manages worker authentication tokens with TTL.
    """
    
    # Queue names
    QUEUE_TWEETS = "queue:tweets"
    QUEUE_PROFILES = "queue:profiles"
    QUEUE_HASHTAGS = "queue:hashtags"
    QUEUE_RETRY = "queue:retry"
    
    # Token storage
    TOKEN_KEY = "worker:tokens"
    
    # All queue names for monitoring
    ALL_QUEUES = [QUEUE_TWEETS, QUEUE_PROFILES, QUEUE_HASHTAGS, QUEUE_RETRY]
    
    def __init__(self, 
                 host: str = None, 
                 port: int = None,
                 db: int = 0,
                 password: str = None,
                 max_connections: int = 10,
                 decode_responses: bool = True):
        """
        Initialize Redis job queue.
        
        Args:
            host: Redis host (from RedisConfig if not provided)
            port: Redis port (from RedisConfig if not provided)
            db: Redis database number
            password: Redis password (from RedisConfig if not provided)
            max_connections: Connection pool size
            decode_responses: Return strings instead of bytes
        """
        self.host = host or RedisConfig.REDIS_HOST
        self.port = port or RedisConfig.REDIS_PORT
        self.db = db
        self.password = password or RedisConfig.REDIS_PASSWORD
        self.decode_responses = decode_responses
        
        # Create connection pool for efficiency
        self.pool = ConnectionPool(
            host=self.host,
            port=self.port,
            db=self.db,
            password=self.password if self.password else None,
            max_connections=max_connections,
            decode_responses=decode_responses,
            socket_keepalive=True,
            socket_keepalive_options={
                1: 1,  # TCP_KEEPIDLE
                2: 1,  # TCP_KEEPINTVL
                3: 1,  # TCP_KEEPCNT
            }
        )
        self.redis_client = redis.Redis(connection_pool=self.pool)
        
        # Verify connection
        try:
            self.redis_client.ping()
            logger.info(f"Connected to Redis at {self.host}:{self.port}")
        except redis.ConnectionError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    def enqueue_tweet_job(self, keyword: str, limit: int = 100) -> str:
        """
        Enqueue a tweet search job.
        
        Args:
            keyword: Search keyword or query
            limit: Maximum tweets to retrieve
            
        Returns:
            Job ID
        """
        job = {
            "type": "tweet",
            "keyword": keyword,
            "limit": limit,
            "created_at": datetime.utcnow().isoformat(),
        }
        job_id = self._generate_job_id("tweet", keyword)
        job["job_id"] = job_id
        
        job_json = json.dumps(job)
        self.redis_client.rpush(self.QUEUE_TWEETS, job_json)
        logger.info(f"Enqueued tweet job: {job_id} for keyword '{keyword}'")
        
        return job_id
    
    def enqueue_profile_job(self, username: str) -> str:
        """
        Enqueue a profile scraping job.
        
        Args:
            username: Twitter username to scrape
            
        Returns:
            Job ID
        """
        job = {
            "type": "profile",
            "username": username,
            "created_at": datetime.utcnow().isoformat(),
        }
        job_id = self._generate_job_id("profile", username)
        job["job_id"] = job_id
        
        job_json = json.dumps(job)
        self.redis_client.rpush(self.QUEUE_PROFILES, job_json)
        logger.info(f"Enqueued profile job: {job_id} for username '{username}'")
        
        return job_id
    
    def enqueue_hashtag_job(self, tag: str) -> str:
        """
        Enqueue a hashtag scraping job.
        
        Args:
            tag: Hashtag to scrape (without # symbol)
            
        Returns:
            Job ID
        """
        # Remove # if present
        tag = tag.lstrip("#")
        
        job = {
            "type": "hashtag",
            "tag": tag,
            "created_at": datetime.utcnow().isoformat(),
        }
        job_id = self._generate_job_id("hashtag", tag)
        job["job_id"] = job_id
        
        job_json = json.dumps(job)
        self.redis_client.rpush(self.QUEUE_HASHTAGS, job_json)
        logger.info(f"Enqueued hashtag job: {job_id} for tag '#{tag}'")
        
        return job_id
    
    def dequeue(self, queue_name: str) -> Optional[Dict[str, Any]]:
        """
        Dequeue the next job from specified queue.
        Uses LPOP for FIFO ordering.
        
        Args:
            queue_name: Name of queue (e.g., 'queue:tweets')
            
        Returns:
            Job dict or None if queue is empty
        """
        if queue_name not in self.ALL_QUEUES:
            logger.warning(f"Invalid queue name: {queue_name}")
            return None
        
        try:
            job_json = self.redis_client.lpop(queue_name)
            if job_json:
                job = json.loads(job_json)
                logger.debug(f"Dequeued job from {queue_name}: {job.get('job_id')}")
                return job
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode job from {queue_name}: {e}")
            return None
        except redis.RedisError as e:
            logger.error(f"Redis error dequeuing from {queue_name}: {e}")
            return None
    
    def requeue_failed(self, job: Dict[str, Any], error: str, max_retries: int = 3) -> bool:
        """
        Move failed job to retry queue with error information.
        
        Args:
            job: Failed job dict
            error: Error message/description
            max_retries: Maximum number of retry attempts
            
        Returns:
            True if requeued, False if max retries exceeded
        """
        retry_count = job.get("retry_count", 0)
        
        if retry_count >= max_retries:
            logger.warning(f"Job {job.get('job_id')} exceeded max retries ({max_retries})")
            return False
        
        # Increment retry count and add error info
        job["retry_count"] = retry_count + 1
        job["last_error"] = error
        job["last_error_time"] = datetime.utcnow().isoformat()
        job["original_queue"] = job.get("original_queue", self._get_queue_for_job(job))
        
        try:
            job_json = json.dumps(job)
            self.redis_client.rpush(self.QUEUE_RETRY, job_json)
            logger.info(f"Requeued failed job {job.get('job_id')} (attempt {job['retry_count']}/{max_retries})")
            return True
        except redis.RedisError as e:
            logger.error(f"Failed to requeue job {job.get('job_id')}: {e}")
            return False
    
    def set_tokens(self, tokens: Dict[str, Any], ttl_minutes: int = 80) -> bool:
        """
        Store fresh worker tokens in Redis with TTL.
        
        Args:
            tokens: Dict of token data (e.g., {'bearer_token': '...', 'api_key': '...'})
            ttl_minutes: Time to live in minutes (default 80 for Twitter API token rotation)
            
        Returns:
            True if successful
        """
        try:
            tokens_json = json.dumps(tokens)
            self.redis_client.setex(
                self.TOKEN_KEY,
                ttl_minutes * 60,  # Convert to seconds
                tokens_json
            )
            logger.info(f"Updated worker tokens with {ttl_minutes} minute TTL")
            return True
        except redis.RedisError as e:
            logger.error(f"Failed to store tokens: {e}")
            return False
    
    def get_tokens(self) -> Optional[Dict[str, Any]]:
        """
        Retrieve stored worker tokens from Redis.
        
        Returns:
            Dict of tokens or None if not found/expired
        """
        try:
            tokens_json = self.redis_client.get(self.TOKEN_KEY)
            if tokens_json:
                tokens = json.loads(tokens_json)
                logger.debug("Retrieved worker tokens from Redis")
                return tokens
            logger.warning("No tokens found in Redis")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode tokens: {e}")
            return None
        except redis.RedisError as e:
            logger.error(f"Redis error retrieving tokens: {e}")
            return None
    
    def get_queue_sizes(self) -> Dict[str, int]:
        """
        Get current size of all queues for monitoring.
        
        Returns:
            Dict with queue names and their sizes
        """
        sizes = {}
        try:
            for queue_name in self.ALL_QUEUES:
                size = self.redis_client.llen(queue_name)
                sizes[queue_name] = size
            return sizes
        except redis.RedisError as e:
            logger.error(f"Redis error getting queue sizes: {e}")
            return {queue: 0 for queue in self.ALL_QUEUES}
    
    def get_queue_stats(self) -> Dict[str, Any]:
        """
        Get detailed statistics about all queues.
        
        Returns:
            Dict with queue names, sizes, and type counts
        """
        stats = {
            "timestamp": datetime.utcnow().isoformat(),
            "queues": {},
            "total_jobs": 0,
        }
        
        try:
            for queue_name in self.ALL_QUEUES:
                size = self.redis_client.llen(queue_name)
                stats["queues"][queue_name] = {
                    "size": size,
                    "type": self._get_queue_type(queue_name),
                }
                stats["total_jobs"] += size
            
            # Check token status
            tokens_exists = self.redis_client.exists(self.TOKEN_KEY)
            if tokens_exists:
                ttl = self.redis_client.ttl(self.TOKEN_KEY)
                stats["tokens"] = {
                    "exists": True,
                    "ttl_seconds": ttl,
                    "ttl_minutes": ttl / 60 if ttl > 0 else 0,
                }
            else:
                stats["tokens"] = {"exists": False, "ttl_seconds": 0}
            
            return stats
        except redis.RedisError as e:
            logger.error(f"Redis error getting stats: {e}")
            return stats
    
    def clear_queue(self, queue_name: str) -> bool:
        """
        Clear all jobs from a specific queue.
        
        Args:
            queue_name: Name of queue to clear
            
        Returns:
            True if successful
        """
        if queue_name not in self.ALL_QUEUES:
            logger.warning(f"Invalid queue name: {queue_name}")
            return False
        
        try:
            deleted = self.redis_client.delete(queue_name)
            logger.info(f"Cleared queue {queue_name}")
            return True
        except redis.RedisError as e:
            logger.error(f"Failed to clear queue {queue_name}: {e}")
            return False
    
    def clear_all_queues(self) -> bool:
        """
        Clear all jobs from all queues.
        
        Returns:
            True if successful
        """
        try:
            self.redis_client.delete(*self.ALL_QUEUES)
            logger.info("Cleared all job queues")
            return True
        except redis.RedisError as e:
            logger.error(f"Failed to clear all queues: {e}")
            return False
    
    def close(self) -> None:
        """Close Redis connection pool."""
        try:
            self.pool.disconnect()
            logger.info("Closed Redis connection pool")
        except Exception as e:
            logger.error(f"Error closing Redis pool: {e}")
    
    # Private helper methods
    
    @staticmethod
    def _generate_job_id(job_type: str, identifier: str) -> str:
        """
        Generate unique job ID.
        
        Args:
            job_type: Type of job (tweet, profile, hashtag)
            identifier: Job-specific identifier (keyword, username, tag)
            
        Returns:
            Job ID string
        """
        timestamp = int(time.time() * 1000)  # Milliseconds
        # Clean identifier for use in ID
        clean_id = identifier.replace(" ", "_").replace("/", "_").lower()[:20]
        return f"{job_type}-{clean_id}-{timestamp}"
    
    @staticmethod
    def _get_queue_type(queue_name: str) -> str:
        """Get the job type for a queue."""
        if queue_name == JobQueue.QUEUE_TWEETS:
            return "tweet"
        elif queue_name == JobQueue.QUEUE_PROFILES:
            return "profile"
        elif queue_name == JobQueue.QUEUE_HASHTAGS:
            return "hashtag"
        elif queue_name == JobQueue.QUEUE_RETRY:
            return "retry"
        return "unknown"
    
    @staticmethod
    def _get_queue_for_job(job: Dict[str, Any]) -> str:
        """Get the appropriate queue for a job type."""
        job_type = job.get("type", "")
        if job_type == "tweet":
            return JobQueue.QUEUE_TWEETS
        elif job_type == "profile":
            return JobQueue.QUEUE_PROFILES
        elif job_type == "hashtag":
            return JobQueue.QUEUE_HASHTAGS
        return JobQueue.QUEUE_RETRY
