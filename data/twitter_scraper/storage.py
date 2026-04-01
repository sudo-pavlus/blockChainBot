"""
PostgreSQL storage layer for Twitter/X scraper.

Manages persistent storage of tweets, profiles, hashtags, and scrape audit logs.
Separate from the main SQLite database to handle large-scale Twitter data.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import execute_values, RealDictCursor
from psycopg2.pool import SimpleConnectionPool

from config.settings import PostgreSQLConfig

logger = logging.getLogger(__name__)


class TwitterStorage:
    """
    PostgreSQL storage for Twitter scraper data.
    
    Manages 4 tables:
    - tweets: Tweet content and metrics
    - profiles: User profile information
    - hashtags: Hashtags found in tweets
    - scrape_jobs: Audit log of scraping operations
    """
    
    def __init__(self, config: Optional[PostgreSQLConfig] = None):
        """
        Initialize TwitterStorage with database configuration.
        
        Args:
            config: PostgreSQLConfig instance. If None, uses default from settings.
        """
        self.config = config or PostgreSQLConfig()
        self._pool: Optional[SimpleConnectionPool] = None
        self._initialize_pool()
        
    def _initialize_pool(self) -> None:
        """Initialize connection pool for PostgreSQL."""
        try:
            self._pool = SimpleConnectionPool(
                1,  # minconn
                self.config.MAX_CONNECTIONS,  # maxconn
                host=self.config.HOST,
                port=self.config.PORT,
                database=self.config.DATABASE,
                user=self.config.USER,
                password=self.config.PASSWORD,
                connect_timeout=self.config.CONNECT_TIMEOUT,
            )
            logger.info(
                f"PostgreSQL connection pool initialized: "
                f"{self.config.HOST}:{self.config.PORT}/{self.config.DATABASE}"
            )
        except psycopg2.Error as e:
            logger.error(f"Failed to initialize PostgreSQL connection pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """
        Context manager for getting a database connection from the pool.
        
        Yields:
            psycopg2 connection object
            
        Raises:
            psycopg2.Error: If connection cannot be obtained
        """
        if self._pool is None:
            raise RuntimeError("Connection pool not initialized")
            
        conn = self._pool.getconn()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            self._pool.putconn(conn)
    
    def init_schema(self) -> None:
        """
        Create all tables if they don't exist.
        
        Tables created:
        - tweets: Tweet data with metrics
        - profiles: User profile information
        - hashtags: Hashtag extraction with tweet reference
        - scrape_jobs: Audit trail of scraping operations
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Create tweets table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS tweets (
                        id BIGINT PRIMARY KEY,
                        text TEXT NOT NULL,
                        author_username VARCHAR(255) NOT NULL,
                        created_at TIMESTAMP NOT NULL,
                        retweet_count INT DEFAULT 0,
                        reply_count INT DEFAULT 0,
                        like_count INT DEFAULT 0,
                        quote_count INT DEFAULT 0,
                        lang VARCHAR(10),
                        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (author_username) REFERENCES profiles(username) 
                            ON DELETE CASCADE
                    );
                """)
                
                # Create index on author_username for faster lookups
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_tweets_author 
                    ON tweets(author_username);
                """)
                
                # Create index on created_at for time-based queries
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_tweets_created_at 
                    ON tweets(created_at DESC);
                """)
                
                # Create profiles table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS profiles (
                        username VARCHAR(255) PRIMARY KEY,
                        name VARCHAR(255),
                        bio TEXT,
                        followers_count INT DEFAULT 0,
                        following_count INT DEFAULT 0,
                        tweet_count INT DEFAULT 0,
                        verified BOOLEAN DEFAULT FALSE,
                        created_at TIMESTAMP,
                        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # Create hashtags table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS hashtags (
                        id SERIAL PRIMARY KEY,
                        tag VARCHAR(255) NOT NULL,
                        tweet_id BIGINT NOT NULL,
                        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (tweet_id) REFERENCES tweets(id) ON DELETE CASCADE,
                        UNIQUE(tag, tweet_id)
                    );
                """)
                
                # Create index on tag for searching hashtags
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_hashtags_tag 
                    ON hashtags(tag);
                """)
                
                # Create index on tweet_id for hashtag retrieval
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_hashtags_tweet_id 
                    ON hashtags(tweet_id);
                """)
                
                # Create scrape_jobs table for audit logging
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS scrape_jobs (
                        id SERIAL PRIMARY KEY,
                        job_type VARCHAR(50) NOT NULL,
                        target VARCHAR(255) NOT NULL,
                        status VARCHAR(50) NOT NULL,
                        item_count INT DEFAULT 0,
                        error TEXT,
                        started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        completed_at TIMESTAMP
                    );
                """)
                
                # Create index on job_type and status for filtering
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_scrape_jobs_type_status 
                    ON scrape_jobs(job_type, status);
                """)
                
                # Create index on completed_at for time-based queries
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_scrape_jobs_completed_at 
                    ON scrape_jobs(completed_at DESC);
                """)
                
                conn.commit()
                logger.info("Twitter scraper schema initialized successfully")
    
    def insert_tweet(self, tweet_data: Dict[str, Any]) -> bool:
        """
        Insert or update a tweet record.
        
        Args:
            tweet_data: Dictionary containing:
                - id: Tweet ID from Twitter (bigint)
                - text: Tweet content (str)
                - author_username: Tweet author (str)
                - created_at: Tweet timestamp (datetime)
                - retweet_count: Number of retweets (int, optional)
                - reply_count: Number of replies (int, optional)
                - like_count: Number of likes (int, optional)
                - quote_count: Number of quote tweets (int, optional)
                - lang: Language code (str, optional)
        
        Returns:
            bool: True if inserted/updated successfully, False otherwise
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO tweets (
                            id, text, author_username, created_at,
                            retweet_count, reply_count, like_count, quote_count, lang
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            retweet_count = EXCLUDED.retweet_count,
                            reply_count = EXCLUDED.reply_count,
                            like_count = EXCLUDED.like_count,
                            quote_count = EXCLUDED.quote_count,
                            scraped_at = CURRENT_TIMESTAMP
                        RETURNING id;
                    """, (
                        tweet_data.get('id'),
                        tweet_data.get('text'),
                        tweet_data.get('author_username'),
                        tweet_data.get('created_at'),
                        tweet_data.get('retweet_count', 0),
                        tweet_data.get('reply_count', 0),
                        tweet_data.get('like_count', 0),
                        tweet_data.get('quote_count', 0),
                        tweet_data.get('lang'),
                    ))
                    return bool(cur.fetchone())
        except psycopg2.Error as e:
            logger.error(f"Error inserting tweet {tweet_data.get('id')}: {e}")
            return False
    
    def insert_profile(self, profile_data: Dict[str, Any]) -> bool:
        """
        Insert or update a user profile record.
        
        Args:
            profile_data: Dictionary containing:
                - username: User's username (str, primary key)
                - name: Display name (str, optional)
                - bio: User bio (str, optional)
                - followers_count: Follower count (int, optional)
                - following_count: Following count (int, optional)
                - tweet_count: Tweet count (int, optional)
                - verified: Verification status (bool, optional)
                - created_at: Account creation date (datetime, optional)
        
        Returns:
            bool: True if inserted/updated successfully, False otherwise
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO profiles (
                            username, name, bio, followers_count, following_count,
                            tweet_count, verified, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (username) DO UPDATE SET
                            name = EXCLUDED.name,
                            bio = EXCLUDED.bio,
                            followers_count = EXCLUDED.followers_count,
                            following_count = EXCLUDED.following_count,
                            tweet_count = EXCLUDED.tweet_count,
                            verified = EXCLUDED.verified,
                            scraped_at = CURRENT_TIMESTAMP
                        RETURNING username;
                    """, (
                        profile_data.get('username'),
                        profile_data.get('name'),
                        profile_data.get('bio'),
                        profile_data.get('followers_count', 0),
                        profile_data.get('following_count', 0),
                        profile_data.get('tweet_count', 0),
                        profile_data.get('verified', False),
                        profile_data.get('created_at'),
                    ))
                    return bool(cur.fetchone())
        except psycopg2.Error as e:
            logger.error(f"Error inserting profile {profile_data.get('username')}: {e}")
            return False
    
    def insert_hashtag(self, tag: str, tweet_id: int) -> bool:
        """
        Insert a hashtag associated with a tweet.
        
        Args:
            tag: Hashtag text (without # symbol)
            tweet_id: ID of the tweet containing this hashtag
        
        Returns:
            bool: True if inserted successfully, False if hashtag already exists for tweet
                  or on error
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO hashtags (tag, tweet_id)
                        VALUES (%s, %s)
                        ON CONFLICT (tag, tweet_id) DO NOTHING
                        RETURNING id;
                    """, (tag.lower(), tweet_id))
                    return bool(cur.fetchone())
        except psycopg2.Error as e:
            logger.error(f"Error inserting hashtag {tag} for tweet {tweet_id}: {e}")
            return False
    
    def log_scrape_job(
        self,
        job_type: str,
        target: str,
        status: str,
        item_count: int,
        error: Optional[str] = None
    ) -> int:
        """
        Log a scraping operation for audit trail.
        
        Args:
            job_type: Type of scrape job (tweet/profile/hashtag)
            target: Target of the scrape (keyword/username/tag)
            status: Job status (success/failed)
            item_count: Number of items scraped
            error: Error message if job failed, None if successful
        
        Returns:
            int: ID of the logged scrape job
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO scrape_jobs (
                            job_type, target, status, item_count, error, completed_at
                        ) VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                        RETURNING id;
                    """, (job_type, target, status, item_count, error))
                    result = cur.fetchone()
                    job_id = result[0] if result else None
                    
                    if job_id:
                        logger.info(
                            f"Scrape job logged: {job_type}:{target} "
                            f"status={status} items={item_count}"
                        )
                    return job_id
        except psycopg2.Error as e:
            logger.error(f"Error logging scrape job: {e}")
            return None
    
    def get_recent_tweets(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Retrieve recent tweets from the database.
        
        Args:
            limit: Maximum number of tweets to retrieve (default: 100)
        
        Returns:
            List of tweet dictionaries, sorted by creation date (newest first)
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT * FROM tweets
                        ORDER BY created_at DESC
                        LIMIT %s;
                    """, (limit,))
                    return cur.fetchall()
        except psycopg2.Error as e:
            logger.error(f"Error retrieving recent tweets: {e}")
            return []
    
    def get_profile(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a user profile by username.
        
        Args:
            username: User's username
        
        Returns:
            Profile dictionary if found, None otherwise
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT * FROM profiles
                        WHERE username = %s;
                    """, (username,))
                    return cur.fetchone()
        except psycopg2.Error as e:
            logger.error(f"Error retrieving profile {username}: {e}")
            return None
    
    def get_tweets_by_hashtag(self, tag: str, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Retrieve tweets containing a specific hashtag.
        
        Args:
            tag: Hashtag to search for (without # symbol)
            limit: Maximum number of tweets to retrieve
        
        Returns:
            List of tweet dictionaries matching the hashtag
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT DISTINCT t.* FROM tweets t
                        JOIN hashtags h ON t.id = h.tweet_id
                        WHERE LOWER(h.tag) = LOWER(%s)
                        ORDER BY t.created_at DESC
                        LIMIT %s;
                    """, (tag, limit))
                    return cur.fetchall()
        except psycopg2.Error as e:
            logger.error(f"Error retrieving tweets for hashtag {tag}: {e}")
            return []
    
    def cleanup_old_data(self, days: int = 30) -> Dict[str, int]:
        """
        Remove tweets and related data older than specified number of days.
        
        This helps manage database size by removing old data while keeping
        recent scrape jobs for audit purposes.
        
        Args:
            days: Number of days to keep (default: 30). Deletes older data.
        
        Returns:
            Dictionary with counts of deleted records:
                - tweets_deleted: Number of tweets removed
                - hashtags_deleted: Number of hashtags removed
                - profiles_deleted: Number of orphaned profiles removed
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        deleted_counts = {
            'tweets_deleted': 0,
            'hashtags_deleted': 0,
            'profiles_deleted': 0,
        }
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    # Delete hashtags for old tweets
                    cur.execute("""
                        DELETE FROM hashtags
                        WHERE tweet_id IN (
                            SELECT id FROM tweets WHERE created_at < %s
                        );
                    """, (cutoff_date,))
                    deleted_counts['hashtags_deleted'] = cur.rowcount
                    
                    # Delete old tweets
                    cur.execute("""
                        DELETE FROM tweets
                        WHERE created_at < %s;
                    """, (cutoff_date,))
                    deleted_counts['tweets_deleted'] = cur.rowcount
                    
                    # Delete orphaned profiles (no tweets)
                    cur.execute("""
                        DELETE FROM profiles p
                        WHERE NOT EXISTS (
                            SELECT 1 FROM tweets t WHERE t.author_username = p.username
                        );
                    """)
                    deleted_counts['profiles_deleted'] = cur.rowcount
                    
                    logger.info(
                        f"Cleanup complete: {deleted_counts['tweets_deleted']} tweets, "
                        f"{deleted_counts['hashtags_deleted']} hashtags, "
                        f"{deleted_counts['profiles_deleted']} orphaned profiles removed"
                    )
                    return deleted_counts
        except psycopg2.Error as e:
            logger.error(f"Error during data cleanup: {e}")
            return deleted_counts
    
    def get_scrape_jobs(
        self,
        job_type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Retrieve scrape job audit logs.
        
        Args:
            job_type: Filter by job type (tweet/profile/hashtag) - optional
            status: Filter by status (success/failed) - optional
            limit: Maximum number of records to retrieve
        
        Returns:
            List of scrape job records
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    query = "SELECT * FROM scrape_jobs WHERE 1=1"
                    params = []
                    
                    if job_type:
                        query += " AND job_type = %s"
                        params.append(job_type)
                    
                    if status:
                        query += " AND status = %s"
                        params.append(status)
                    
                    query += " ORDER BY completed_at DESC LIMIT %s"
                    params.append(limit)
                    
                    cur.execute(query, params)
                    return cur.fetchall()
        except psycopg2.Error as e:
            logger.error(f"Error retrieving scrape jobs: {e}")
            return []
    
    def close(self) -> None:
        """Close all database connections in the pool."""
        if self._pool:
            self._pool.closeall()
            logger.info("Database connection pool closed")


# Module-level singleton for easy access
_storage_instance: Optional[TwitterStorage] = None


def get_twitter_storage(config: Optional[PostgreSQLConfig] = None) -> TwitterStorage:
    """
    Get or create the TwitterStorage singleton instance.
    
    Args:
        config: PostgreSQLConfig instance (only used on first call)
    
    Returns:
        TwitterStorage instance
    """
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = TwitterStorage(config)
    return _storage_instance


def reset_twitter_storage() -> None:
    """Reset the TwitterStorage singleton instance."""
    global _storage_instance
    if _storage_instance:
        _storage_instance.close()
    _storage_instance = None
