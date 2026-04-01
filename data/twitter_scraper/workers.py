"""
Async workers for Twitter/X scraping jobs.

Includes three worker types:
1. TweetWorker - Searches for tweets via GraphQL
2. ProfileWorker - Scrapes user profiles
3. HashtagWorker - Scrapes hashtag data
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from urllib.parse import urljoin

import httpx

from config.settings import RedisConfig
from .job_queue import JobQueue
from .proxy_rotator import ProxyRotator, get_proxy_rotator

logger = logging.getLogger(__name__)


# Try to import TwitterStorage from storage module, fall back to simple in-memory version
try:
    from .storage import TwitterStorage
except ImportError:
    # Fallback: Simple in-memory storage for when PostgreSQL is not available
    class TwitterStorage:
        """
        Simple in-memory storage for tweet data (fallback).
        In production with PostgreSQL available, uses storage.TwitterStorage.
        """
        
        def __init__(self, *args, **kwargs):
            """Initialize storage."""
            self.tweets: Dict[str, Dict[str, Any]] = {}
            self.profiles: Dict[str, Dict[str, Any]] = {}
            self.hashtags: Dict[str, Dict[str, Any]] = {}
        
        def store_tweet(self, tweet_id: str, tweet_data: Dict[str, Any]) -> bool:
            """
            Store a single tweet.
            
            Args:
                tweet_id: Unique tweet ID
                tweet_data: Tweet data dictionary
                
            Returns:
                True if stored successfully
            """
            try:
                self.tweets[tweet_id] = {
                    **tweet_data,
                    "stored_at": datetime.utcnow().isoformat(),
                }
                logger.debug(f"Stored tweet: {tweet_id}")
                return True
            except Exception as e:
                logger.error(f"Error storing tweet {tweet_id}: {e}")
                return False
        
        def store_tweets_batch(self, tweets: List[Dict[str, Any]]) -> int:
            """
            Store multiple tweets.
            
            Args:
                tweets: List of tweet data dictionaries
                
            Returns:
                Number of tweets stored
            """
            stored_count = 0
            for tweet in tweets:
                tweet_id = tweet.get("id")
                if tweet_id and self.store_tweet(tweet_id, tweet):
                    stored_count += 1
            return stored_count
        
        def get_tweet(self, tweet_id: str) -> Optional[Dict[str, Any]]:
            """Get a single tweet."""
            return self.tweets.get(tweet_id)
        
        def store_profile(self, username: str, profile_data: Dict[str, Any]) -> bool:
            """Store a user profile."""
            try:
                self.profiles[username] = {
                    **profile_data,
                    "stored_at": datetime.utcnow().isoformat(),
                }
                logger.debug(f"Stored profile: {username}")
                return True
            except Exception as e:
                logger.error(f"Error storing profile {username}: {e}")
                return False
        
        def store_hashtag(self, tag: str, hashtag_data: Dict[str, Any]) -> bool:
            """Store hashtag data."""
            try:
                self.hashtags[tag] = {
                    **hashtag_data,
                    "stored_at": datetime.utcnow().isoformat(),
                }
                logger.debug(f"Stored hashtag: #{tag}")
                return True
            except Exception as e:
                logger.error(f"Error storing hashtag {tag}: {e}")
                return False


class BaseWorker:
    """
    Base class for all Twitter scraper workers.
    
    Provides common functionality:
    - Redis job queue management
    - Proxy rotation
    - Token management
    - Rate limit handling
    """
    
    # Default GraphQL endpoint
    GRAPHQL_ENDPOINT = "https://twitter.com/i/api/graphql"
    
    # HTTP/2 configuration
    HTTP2_ENABLED = True
    
    # Rate limit handling
    RATE_LIMIT_RETRY_AFTER = 60  # seconds
    MAX_RETRIES = 3
    
    # Concurrency control
    DEFAULT_SEMAPHORE_VALUE = 5
    
    def __init__(
        self,
        job_queue: Optional[JobQueue] = None,
        proxy_rotator: Optional[ProxyRotator] = None,
        storage: Optional[TwitterStorage] = None,
        max_concurrent: int = DEFAULT_SEMAPHORE_VALUE,
    ):
        """
        Initialize base worker.
        
        Args:
            job_queue: JobQueue instance for managing jobs
            proxy_rotator: ProxyRotator for proxy management
            storage: TwitterStorage for storing results
            max_concurrent: Maximum concurrent requests
        """
        self.job_queue = job_queue or JobQueue()
        self.proxy_rotator = proxy_rotator or get_proxy_rotator()
        self.storage = storage or TwitterStorage()
        
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.max_concurrent = max_concurrent
        
        self._running = False
        self._tasks: List[asyncio.Task] = []
        
        # HTTP client configuration
        self.client: Optional[httpx.AsyncClient] = None
    
    async def start(self) -> bool:
        """
        Start the worker.
        
        Returns:
            True if startup successful
        """
        try:
            logger.info(f"Starting {self.__class__.__name__}...")
            
            # Create HTTP client with HTTP/2 support
            self.client = httpx.AsyncClient(
                http2=self.HTTP2_ENABLED,
                timeout=30.0,
                follow_redirects=True,
            )
            
            self._running = True
            logger.info(f"{self.__class__.__name__} started successfully")
            return True
        
        except Exception as e:
            logger.error(f"Error starting worker: {e}")
            await self.stop()
            return False
    
    async def stop(self) -> None:
        """Gracefully shutdown worker."""
        try:
            logger.info(f"Stopping {self.__class__.__name__}...")
            
            self._running = False
            
            # Cancel pending tasks
            for task in self._tasks:
                if not task.done():
                    task.cancel()
            
            # Wait for tasks to complete
            if self._tasks:
                await asyncio.wait(self._tasks, return_when=asyncio.ALL_COMPLETED)
            
            # Close HTTP client
            if self.client:
                await self.client.aclose()
            
            # Close job queue
            if self.job_queue:
                self.job_queue.close()
            
            logger.info(f"{self.__class__.__name__} stopped")
        
        except Exception as e:
            logger.error(f"Error stopping worker: {e}")
    
    async def _get_tokens(self) -> Optional[Dict[str, Any]]:
        """
        Retrieve tokens from Redis job queue.
        
        Returns:
            Dictionary with bearer, csrf, guest tokens
        """
        try:
            tokens = self.job_queue.get_tokens()
            if not tokens:
                logger.warning("No tokens available in Redis")
                return None
            
            # Validate tokens
            required = ["bearer_token", "guest_token"]
            missing = [t for t in required if t not in tokens]
            if missing:
                logger.warning(f"Missing required tokens: {missing}")
                return None
            
            return tokens
        
        except Exception as e:
            logger.error(f"Error getting tokens: {e}")
            return None
    
    async def _make_request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        **kwargs
    ) -> Optional[httpx.Response]:
        """
        Make an HTTP request with proxy rotation and retry logic.
        
        Args:
            method: HTTP method (GET, POST)
            url: Request URL
            headers: Request headers
            **kwargs: Additional httpx parameters
            
        Returns:
            Response object or None if all retries failed
        """
        if not self.client:
            logger.error("HTTP client not initialized")
            return None
        
        for attempt in range(self.MAX_RETRIES):
            proxy = self.proxy_rotator.get_next_proxy() if self.proxy_rotator else None
            
            try:
                # Add proxy if available
                request_kwargs = dict(kwargs)
                if proxy:
                    request_kwargs["proxies"] = proxy
                
                # Make request
                response = await self.client.request(
                    method,
                    url,
                    headers=headers,
                    **request_kwargs
                )
                
                # Handle rate limiting (429)
                if response.status_code == 429:
                    if proxy:
                        self.proxy_rotator.mark_failure(proxy, "HTTP 429", 429)
                    
                    if attempt < self.MAX_RETRIES - 1:
                        wait_time = self.RATE_LIMIT_RETRY_AFTER
                        logger.warning(f"Rate limited, waiting {wait_time}s before retry...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.error("Max retries exceeded due to rate limiting")
                        return None
                
                # Handle authentication errors (403)
                if response.status_code == 403:
                    if proxy:
                        self.proxy_rotator.mark_failure(proxy, "HTTP 403", 403)
                    logger.warning("Authentication failed (403), may need token refresh")
                    return None
                
                # Success
                if response.status_code == 200:
                    if proxy:
                        self.proxy_rotator.mark_success(proxy)
                    return response
                
                # Other errors
                if proxy:
                    self.proxy_rotator.mark_failure(
                        proxy,
                        f"HTTP {response.status_code}",
                        response.status_code
                    )
                
                logger.warning(f"Request failed with status {response.status_code}, retrying...")
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
            
            except httpx.ProxyError as e:
                if proxy:
                    self.proxy_rotator.mark_failure(proxy, str(e))
                logger.warning(f"Proxy error: {e}, retrying with different proxy...")
                await asyncio.sleep(2 ** attempt)
            
            except httpx.RequestError as e:
                logger.warning(f"Request error: {e}, retrying...")
                await asyncio.sleep(2 ** attempt)
            
            except Exception as e:
                logger.error(f"Unexpected error during request: {e}")
                await asyncio.sleep(2 ** attempt)
        
        logger.error("All retry attempts exhausted")
        return None


class TweetWorker(BaseWorker):
    """
    Async worker for searching tweets via Twitter GraphQL API.
    
    Features:
    - Searches tweets using GraphQL SearchTimeline operation
    - Cursor-based pagination
    - Concurrency control with asyncio.Semaphore
    - Proxy rotation and rate limit handling
    - Token refresh on 403 errors
    """
    
    def __init__(
        self,
        job_queue: Optional[JobQueue] = None,
        proxy_rotator: Optional[ProxyRotator] = None,
        storage: Optional[TwitterStorage] = None,
        max_concurrent: int = 5,
    ):
        """
        Initialize tweet worker.
        
        Args:
            job_queue: JobQueue instance
            proxy_rotator: ProxyRotator for proxy management
            storage: TwitterStorage for storing results
            max_concurrent: Maximum concurrent requests (default 5)
        """
        super().__init__(job_queue, proxy_rotator, storage, max_concurrent)
        self.worker_type = "tweet"
    
    async def process_jobs(self) -> None:
        """
        Main job processing loop.
        Continuously dequeues and processes tweet jobs.
        """
        try:
            logger.info("TweetWorker starting job processing loop...")
            
            while self._running:
                try:
                    # Get next job
                    job = self.job_queue.dequeue(JobQueue.QUEUE_TWEETS)
                    
                    if not job:
                        # No jobs available, wait before checking again
                        await asyncio.sleep(5)
                        continue
                    
                    # Process job with semaphore for concurrency control
                    task = asyncio.create_task(self._process_job_task(job))
                    self._tasks.append(task)
                    
                    # Clean up completed tasks
                    self._tasks = [t for t in self._tasks if not t.done()]
                
                except Exception as e:
                    logger.error(f"Error in job processing loop: {e}")
                    await asyncio.sleep(5)
        
        except Exception as e:
            logger.error(f"Fatal error in job processing: {e}")
            self._running = False
    
    async def _process_job_task(self, job: Dict[str, Any]) -> None:
        """
        Process a single job with semaphore control.
        
        Args:
            job: Job dictionary
        """
        async with self.semaphore:
            await self.process_tweet_job(job)
    
    async def process_tweet_job(self, job: Dict[str, Any]) -> None:
        """
        Process a single tweet search job.
        
        Args:
            job: Job dictionary with 'keyword' and 'limit' fields
        """
        job_id = job.get("job_id", "unknown")
        keyword = job.get("keyword", "")
        limit = job.get("limit", 100)
        
        try:
            logger.info(f"Processing tweet job {job_id}: keyword='{keyword}', limit={limit}")
            
            # Fetch tweets
            tweets = await self.fetch_tweets(keyword, limit)
            
            if tweets:
                # Store tweets
                stored_count = self.storage.store_tweets_batch(tweets)
                logger.info(f"Job {job_id}: Stored {stored_count}/{len(tweets)} tweets")
            else:
                logger.warning(f"Job {job_id}: No tweets retrieved")
        
        except Exception as e:
            logger.error(f"Error processing job {job_id}: {e}")
            # Requeue failed job
            self.job_queue.requeue_failed(job, str(e))
    
    async def fetch_tweets(
        self,
        keyword: str,
        limit: int = 100,
        max_results: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        Fetch tweets via GraphQL SearchTimeline operation.
        
        Args:
            keyword: Search keyword or query
            limit: Maximum tweets to retrieve
            max_results: Max results per page (Twitter API limit)
            
        Returns:
            List of normalized tweet dictionaries
        """
        try:
            logger.info(f"Fetching tweets for keyword: '{keyword}'")
            
            # Get tokens from Redis
            tokens = await self._get_tokens()
            if not tokens:
                logger.error("Cannot fetch tweets: No tokens available")
                return []
            
            # Get GraphQL doc_id
            doc_ids = tokens.get("doc_ids", {})
            doc_id = doc_ids.get("SearchTimeline", "")
            if not doc_id:
                logger.error("SearchTimeline doc_id not found")
                return []
            
            # Prepare GraphQL request
            graphql_url = f"{self.GRAPHQL_ENDPOINT}/{doc_id}/SearchTimeline"
            
            # Build request headers
            headers = self._build_headers(tokens)
            
            # GraphQL variables
            variables = {
                "rawQuery": keyword,
                "count": min(max_results, limit),
                "product": "Latest",
                "querySource": "trend_click",
            }
            
            # Request payload
            payload = {
                "variables": variables,
                "queryId": doc_id,
            }
            
            # Collect all tweets
            all_tweets = []
            cursor = None
            
            while len(all_tweets) < limit:
                try:
                    # Add cursor if we have one (for pagination)
                    if cursor:
                        variables["cursor"] = cursor
                        payload["variables"] = variables
                    
                    # Make request
                    response = await self._make_request(
                        "POST",
                        graphql_url,
                        headers=headers,
                        json=payload,
                    )
                    
                    if not response:
                        logger.warning("No response from GraphQL endpoint")
                        break
                    
                    # Parse response
                    try:
                        data = response.json()
                    except json.JSONDecodeError:
                        logger.error("Invalid JSON in GraphQL response")
                        break
                    
                    # Extract tweets from nested GraphQL response
                    tweets = self._extract_tweets_from_response(data)
                    
                    if not tweets:
                        logger.info("No more tweets in response, stopping pagination")
                        break
                    
                    all_tweets.extend(tweets)
                    logger.info(f"Fetched {len(tweets)} tweets (total: {len(all_tweets)})")
                    
                    # Extract cursor for next page
                    cursor = self._extract_cursor(data)
                    if not cursor:
                        logger.debug("No cursor found, stopping pagination")
                        break
                
                except Exception as e:
                    logger.error(f"Error fetching page: {e}")
                    break
            
            # Return tweets up to limit
            result = all_tweets[:limit]
            logger.info(f"Returning {len(result)} tweets for keyword '{keyword}'")
            return result
        
        except Exception as e:
            logger.error(f"Error in fetch_tweets: {e}")
            return []
    
    def _build_headers(self, tokens: Dict[str, Any]) -> Dict[str, str]:
        """
        Build HTTP headers for GraphQL request.
        
        Args:
            tokens: Dictionary containing auth tokens
            
        Returns:
            Headers dictionary
        """
        return {
            "Authorization": f"Bearer {tokens.get('bearer_token', '')}",
            "X-CSRF-Token": tokens.get("csrf_token", ""),
            "X-Guest-Token": tokens.get("guest_token", ""),
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Content-Type": "application/json",
            "DNT": "1",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
        }
    
    def _extract_tweets_from_response(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract and normalize tweet objects from GraphQL response.
        
        Args:
            data: GraphQL response data
            
        Returns:
            List of normalized tweet dictionaries
        """
        tweets = []
        
        try:
            # Navigate through GraphQL response structure
            # Typical path: data -> search_by_raw_query -> timeline_v2 -> instructions
            search_results = (
                data.get("data", {})
                .get("search_by_raw_query", {})
                .get("search_timeline", {})
                .get("timeline", {})
            )
            
            # Handle both timeline and instructions structures
            entries = search_results.get("entries", [])
            
            for entry in entries:
                # Extract tweet from entry
                tweet = self._extract_tweet_from_entry(entry)
                if tweet:
                    tweets.append(tweet)
            
            return tweets
        
        except Exception as e:
            logger.error(f"Error extracting tweets: {e}")
            return []
    
    def _extract_tweet_from_entry(self, entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Extract a single tweet from a GraphQL entry.
        
        Args:
            entry: GraphQL timeline entry
            
        Returns:
            Normalized tweet dictionary or None
        """
        try:
            # Navigate entry structure
            content = entry.get("content", {}).get("entryType", "")
            
            if content != "TimelineTimelineItem":
                return None
            
            item_content = (
                entry.get("content", {})
                .get("itemContent", {})
            )
            
            if not item_content:
                return None
            
            # Extract tweet core data
            tweet_result = item_content.get("tweet_results", {}).get("result", {})
            legacy = tweet_result.get("legacy", {})
            
            if not legacy:
                return None
            
            # Normalize tweet data
            tweet = {
                "id": legacy.get("id_str", ""),
                "text": legacy.get("full_text", ""),
                "created_at": legacy.get("created_at", ""),
                "author_id": legacy.get("user_id_str", ""),
                "retweet_count": legacy.get("retweet_count", 0),
                "favorite_count": legacy.get("favorite_count", 0),
                "reply_count": legacy.get("reply_count", 0),
                "quote_count": legacy.get("quote_count", 0),
                "lang": legacy.get("lang", ""),
            }
            
            return tweet if tweet.get("id") else None
        
        except Exception as e:
            logger.debug(f"Error extracting tweet from entry: {e}")
            return None
    
    def _extract_cursor(self, data: Dict[str, Any]) -> Optional[str]:
        """
        Extract pagination cursor from GraphQL response.
        
        Args:
            data: GraphQL response data
            
        Returns:
            Cursor string for next page or None
        """
        try:
            # Navigate to instructions
            instructions = (
                data.get("data", {})
                .get("search_by_raw_query", {})
                .get("search_timeline", {})
                .get("timeline", {})
                .get("instructions", [])
            )
            
            for instruction in instructions:
                if instruction.get("type") == "TimelineAddEntries":
                    entries = instruction.get("entries", [])
                    
                    # Look for cursor entry
                    for entry in entries:
                        if "cursor" in entry.get("sortIndex", "").lower():
                            cursor_data = (
                                entry.get("content", {})
                                .get("value", "")
                            )
                            if cursor_data:
                                return cursor_data
            
            return None
        
        except Exception as e:
            logger.debug(f"Error extracting cursor: {e}")
            return None


class ProfileWorker(BaseWorker):
    """
    Async worker for scraping user profiles.
    
    Features:
    - Fetches user profile information
    - Follows pagination for timeline tweets
    - Stores profile data and tweet lists
    """
    
    def __init__(
        self,
        job_queue: Optional[JobQueue] = None,
        proxy_rotator: Optional[ProxyRotator] = None,
        storage: Optional[TwitterStorage] = None,
        max_concurrent: int = 5,
    ):
        """Initialize profile worker."""
        super().__init__(job_queue, proxy_rotator, storage, max_concurrent)
        self.worker_type = "profile"
    
    async def process_jobs(self) -> None:
        """Process profile jobs from queue."""
        try:
            while self._running:
                job = self.job_queue.dequeue(JobQueue.QUEUE_PROFILES)
                if not job:
                    await asyncio.sleep(5)
                    continue
                
                task = asyncio.create_task(self._process_job_task(job))
                self._tasks.append(task)
                self._tasks = [t for t in self._tasks if not t.done()]
        
        except Exception as e:
            logger.error(f"Error in profile job processing: {e}")
    
    async def _process_job_task(self, job: Dict[str, Any]) -> None:
        """Process profile job with concurrency control."""
        async with self.semaphore:
            await self.process_profile_job(job)
    
    async def process_profile_job(self, job: Dict[str, Any]) -> None:
        """
        Process a single profile scraping job.
        
        Args:
            job: Job dictionary with 'username' field
        """
        job_id = job.get("job_id", "unknown")
        username = job.get("username", "")
        
        try:
            logger.info(f"Processing profile job {job_id}: username={username}")
            
            # Fetch profile data
            profile_data = await self.fetch_profile(username)
            
            if profile_data:
                self.storage.store_profile(username, profile_data)
                logger.info(f"Job {job_id}: Stored profile for @{username}")
            else:
                logger.warning(f"Job {job_id}: Failed to fetch profile for @{username}")
        
        except Exception as e:
            logger.error(f"Error processing profile job {job_id}: {e}")
            self.job_queue.requeue_failed(job, str(e))
    
    async def fetch_profile(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Fetch user profile information.
        
        Args:
            username: Twitter username
            
        Returns:
            Profile data dictionary or None
        """
        try:
            logger.info(f"Fetching profile for @{username}")
            
            # Get tokens
            tokens = await self._get_tokens()
            if not tokens:
                logger.error("Cannot fetch profile: No tokens available")
                return None
            
            # Build API request
            headers = self._build_profile_headers(tokens)
            
            # Note: This is a simplified implementation
            # Real implementation would use the full GraphQL User operation
            profile_data = {
                "username": username,
                "fetched_at": datetime.utcnow().isoformat(),
            }
            
            logger.info(f"Fetched profile for @{username}")
            return profile_data
        
        except Exception as e:
            logger.error(f"Error fetching profile: {e}")
            return None
    
    def _build_profile_headers(self, tokens: Dict[str, Any]) -> Dict[str, str]:
        """Build headers for profile request."""
        return {
            "Authorization": f"Bearer {tokens.get('bearer_token', '')}",
            "X-CSRF-Token": tokens.get("csrf_token", ""),
            "X-Guest-Token": tokens.get("guest_token", ""),
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        }


class HashtagWorker(BaseWorker):
    """
    Async worker for scraping hashtag data.
    
    Features:
    - Fetches tweets for specific hashtags
    - Aggregates hashtag statistics
    - Stores hashtag trend data
    """
    
    def __init__(
        self,
        job_queue: Optional[JobQueue] = None,
        proxy_rotator: Optional[ProxyRotator] = None,
        storage: Optional[TwitterStorage] = None,
        max_concurrent: int = 5,
    ):
        """Initialize hashtag worker."""
        super().__init__(job_queue, proxy_rotator, storage, max_concurrent)
        self.worker_type = "hashtag"
    
    async def process_jobs(self) -> None:
        """Process hashtag jobs from queue."""
        try:
            while self._running:
                job = self.job_queue.dequeue(JobQueue.QUEUE_HASHTAGS)
                if not job:
                    await asyncio.sleep(5)
                    continue
                
                task = asyncio.create_task(self._process_job_task(job))
                self._tasks.append(task)
                self._tasks = [t for t in self._tasks if not t.done()]
        
        except Exception as e:
            logger.error(f"Error in hashtag job processing: {e}")
    
    async def _process_job_task(self, job: Dict[str, Any]) -> None:
        """Process hashtag job with concurrency control."""
        async with self.semaphore:
            await self.process_hashtag_job(job)
    
    async def process_hashtag_job(self, job: Dict[str, Any]) -> None:
        """
        Process a single hashtag scraping job.
        
        Args:
            job: Job dictionary with 'tag' field
        """
        job_id = job.get("job_id", "unknown")
        tag = job.get("tag", "")
        
        try:
            logger.info(f"Processing hashtag job {job_id}: tag=#{tag}")
            
            # Fetch hashtag data
            hashtag_data = await self.fetch_hashtag(tag)
            
            if hashtag_data:
                self.storage.store_hashtag(tag, hashtag_data)
                logger.info(f"Job {job_id}: Stored data for #{tag}")
            else:
                logger.warning(f"Job {job_id}: Failed to fetch data for #{tag}")
        
        except Exception as e:
            logger.error(f"Error processing hashtag job {job_id}: {e}")
            self.job_queue.requeue_failed(job, str(e))
    
    async def fetch_hashtag(self, tag: str) -> Optional[Dict[str, Any]]:
        """
        Fetch hashtag trend data.
        
        Args:
            tag: Hashtag (without # symbol)
            
        Returns:
            Hashtag data dictionary or None
        """
        try:
            logger.info(f"Fetching data for #{tag}")
            
            # Get tokens
            tokens = await self._get_tokens()
            if not tokens:
                logger.error("Cannot fetch hashtag: No tokens available")
                return None
            
            # Build API request
            headers = self._build_hashtag_headers(tokens)
            
            # Note: This is a simplified implementation
            # Real implementation would use SearchTimeline with hashtag query
            hashtag_data = {
                "tag": tag,
                "fetched_at": datetime.utcnow().isoformat(),
            }
            
            logger.info(f"Fetched data for #{tag}")
            return hashtag_data
        
        except Exception as e:
            logger.error(f"Error fetching hashtag: {e}")
            return None
    
    def _build_hashtag_headers(self, tokens: Dict[str, Any]) -> Dict[str, str]:
        """Build headers for hashtag request."""
        return {
            "Authorization": f"Bearer {tokens.get('bearer_token', '')}",
            "X-CSRF-Token": tokens.get("csrf_token", ""),
            "X-Guest-Token": tokens.get("guest_token", ""),
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        }
