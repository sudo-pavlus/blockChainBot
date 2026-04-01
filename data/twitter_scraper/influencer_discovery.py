"""
Crypto influencer auto-discovery module.

Discovers and ranks top crypto experts on Twitter based on engagement metrics,
follower counts, and crypto relevance. Maintains a persistent list of influencers
organized by category (bitcoin, ethereum, defi, nft, trading, analysis).
"""

import logging
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from .workers import TweetWorker, ProfileWorker
from .storage import TwitterStorage
from .job_queue import JobQueue

logger = logging.getLogger(__name__)


class InfluencerDiscovery:
    """
    Discovers and ranks crypto influencers on Twitter.
    
    Features:
    - Discovers influencers via hashtag searches
    - Scores profiles based on followers, engagement, and crypto relevance
    - Organizes influencers into categories
    - Periodically updates influencer list
    - Stores influential accounts for monitoring
    
    Categories: bitcoin, ethereum, defi, nft, trading, analysis
    """
    
    # Crypto-related hashtags and keywords for discovery
    CRYPTO_HASHTAGS = [
        "Bitcoin", "Ethereum", "Crypto", "DeFi", "NFT", "Web3",
        "Blockchain", "CryptoTrading", "Altcoin", "Hodl",
        "CryptoCurrency", "Tokenomics", "DAO", "SmartContract"
    ]
    
    # Keywords to identify crypto content
    CRYPTO_KEYWORDS = {
        "bitcoin": ["bitcoin", "btc", "satoshi"],
        "ethereum": ["ethereum", "eth", "smart contract", "defi"],
        "defi": ["defi", "decentralized finance", "yield", "liquidity", "swap"],
        "nft": ["nft", "nfts", "digital collectible", "erc-721"],
        "trading": ["trading", "trader", "chart", "ta", "technical analysis"],
        "analysis": ["analysis", "analyst", "research", "market insight"],
    }
    
    # Spam patterns to filter out low-quality accounts
    SPAM_PATTERNS = [
        r"follow.*bot",
        r"click.*link",
        r"buy.*now",
        r"join.*group",
        r"\$\w+\s+(pump|moon|rocket)",  # Price prediction spam
    ]
    
    # Minimum requirements for influencer status
    MIN_FOLLOWERS = 1000
    MIN_TWEETS = 50
    
    def __init__(
        self,
        tweet_worker: Optional[TweetWorker] = None,
        profile_worker: Optional[ProfileWorker] = None,
        storage: Optional[TwitterStorage] = None,
        job_queue: Optional[JobQueue] = None,
    ):
        """
        Initialize InfluencerDiscovery.
        
        Args:
            tweet_worker: TweetWorker instance for searching tweets
            profile_worker: ProfileWorker instance for fetching profiles
            storage: TwitterStorage instance for persisting data
            job_queue: JobQueue instance for managing scraping jobs
        """
        self.tweet_worker = tweet_worker or TweetWorker()
        self.profile_worker = profile_worker or ProfileWorker()
        self.storage = storage or TwitterStorage()
        self.job_queue = job_queue or JobQueue()
        
        # In-memory influencer cache
        self.influencers: Dict[str, Dict] = {}
        self.influencer_categories: Dict[str, List[str]] = defaultdict(list)
        
        # Last update timestamp for periodic refresh
        self.last_update: Optional[datetime] = None
        self.update_interval = timedelta(days=7)  # Weekly refresh
    
    def discover_influencers(self, limit: int = 50) -> List[Dict]:
        """
        Discover top crypto influencers by searching crypto hashtags.
        
        Strategy:
        1. Search for crypto-related hashtags
        2. Extract tweet authors with high engagement
        3. Fetch their profiles via ProfileWorker
        4. Score and rank them
        5. Store discovered influencers
        
        Args:
            limit: Maximum number of influencers to discover (default: 50)
            
        Returns:
            List of influencer dictionaries with scores and metadata
        """
        logger.info(f"Starting influencer discovery (limit: {limit})")
        
        discovered_influencers: Dict[str, Dict] = {}
        
        try:
            # Search crypto hashtags to find candidate influencers
            for hashtag in self.CRYPTO_HASHTAGS:
                if len(discovered_influencers) >= limit * 2:  # Get more candidates than limit
                    break
                
                logger.debug(f"Searching hashtag: #{hashtag}")
                tweets = self._search_hashtag(hashtag)
                
                if not tweets:
                    continue
                
                # Extract authors and their engagement metrics
                for tweet in tweets:
                    if len(discovered_influencers) >= limit * 2:
                        break
                    
                    author = tweet.get("author_username")
                    if not author or author in discovered_influencers:
                        continue
                    
                    # Fetch full profile
                    profile = self._fetch_profile(author)
                    if not profile or not self._meets_minimum_requirements(profile):
                        continue
                    
                    # Collect recent tweets for quality assessment
                    recent_tweets = self._fetch_recent_tweets(author, limit=10)
                    
                    # Score the profile
                    score = self.score_profile(profile, recent_tweets)
                    if score > 0:
                        discovered_influencers[author] = {
                            "username": author,
                            "score": score,
                            "profile": profile,
                            "discovered_at": datetime.utcnow().isoformat(),
                            "category": self._categorize_influencer(profile, recent_tweets),
                        }
            
            # Sort by score and keep top limit
            sorted_influencers = sorted(
                discovered_influencers.values(),
                key=lambda x: x["score"],
                reverse=True
            )[:limit]
            
            # Store influencers
            for influencer in sorted_influencers:
                self._store_influencer_data(influencer)
            
            logger.info(f"Discovered {len(sorted_influencers)} influencers")
            return sorted_influencers
        
        except Exception as e:
            logger.error(f"Error during influencer discovery: {e}")
            return []
    
    def score_profile(self, profile: Dict, recent_tweets: List[Dict]) -> float:
        """
        Calculate influencer score based on multiple factors.
        
        Scoring algorithm:
        - Base score: followers_count / 1000 (min 0, max 1000+)
        - Engagement boost: (retweets + likes) / followers × 100 (capped at +50)
        - Crypto relevance: percentage of tweets mentioning crypto (0-30)
        - Quality penalty: reduce for spam patterns or low engagement (-10 to 0)
        
        Args:
            profile: User profile dictionary with followers_count, etc.
            recent_tweets: List of recent tweets from the user
            
        Returns:
            Numeric score (0-200+)
        """
        try:
            score = 0.0
            
            # Base score: followers count (normalized)
            followers = profile.get("followers_count", 0)
            base_score = min(followers / 1000, 200)  # Cap base score
            score += base_score
            
            # Engagement boost
            if followers > 0 and recent_tweets:
                total_engagement = sum(
                    tweet.get("like_count", 0) + tweet.get("retweet_count", 0)
                    for tweet in recent_tweets
                )
                engagement_rate = (total_engagement / followers) * 100
                engagement_boost = min(engagement_rate, 50)  # Cap boost at 50
                score += engagement_boost
            
            # Crypto relevance score (0-30 points)
            if recent_tweets:
                crypto_tweets = sum(
                    1 for tweet in recent_tweets
                    if self._is_crypto_content(tweet.get("text", ""))
                )
                crypto_percentage = (crypto_tweets / len(recent_tweets)) * 100
                crypto_score = (crypto_percentage / 100) * 30  # Max 30 points
                score += crypto_score
            
            # Quality penalty (check for spam patterns)
            quality_penalty = self._calculate_quality_penalty(profile, recent_tweets)
            score += quality_penalty  # Will be 0 or negative
            
            return max(score, 0)  # Never negative
        
        except Exception as e:
            logger.error(f"Error scoring profile {profile.get('username')}: {e}")
            return 0.0
    
    def get_top_influencers(self, category: str = "all", limit: int = 20) -> List[Dict]:
        """
        Retrieve top-ranked influencers, optionally filtered by category.
        
        Args:
            category: Filter by category (all, bitcoin, ethereum, defi, nft, trading, analysis)
            limit: Maximum number to return (default: 20)
            
        Returns:
            List of top influencer dictionaries sorted by score
        """
        try:
            if category == "all":
                influencers = list(self.influencers.values())
            else:
                # Get influencers in specified category
                usernames = self.influencer_categories.get(category, [])
                influencers = [
                    self.influencers[u] for u in usernames
                    if u in self.influencers
                ]
            
            # Sort by score (descending)
            sorted_influencers = sorted(
                influencers,
                key=lambda x: x.get("score", 0),
                reverse=True
            )[:limit]
            
            logger.debug(
                f"Retrieved {len(sorted_influencers)} top influencers "
                f"(category: {category})"
            )
            return sorted_influencers
        
        except Exception as e:
            logger.error(f"Error getting top influencers: {e}")
            return []
    
    def update_influencer_list(self) -> bool:
        """
        Periodically refresh the influencer list.
        
        Checks if update interval has passed since last update,
        then rediscovers and rescores all influencers.
        
        Returns:
            True if update was performed, False if interval not met
        """
        now = datetime.utcnow()
        
        # Check if update is needed
        if self.last_update and (now - self.last_update) < self.update_interval:
            logger.debug(
                f"Update skipped: last update was "
                f"{(now - self.last_update).total_seconds():.0f}s ago"
            )
            return False
        
        try:
            logger.info("Updating influencer list...")
            
            # Rediscover influencers
            discovered = self.discover_influencers(limit=50)
            
            # Rescore existing influencers
            for username, influencer_data in self.influencers.items():
                profile = influencer_data.get("profile", {})
                recent_tweets = self._fetch_recent_tweets(username, limit=10)
                
                new_score = self.score_profile(profile, recent_tweets)
                influencer_data["score"] = new_score
                influencer_data["last_updated"] = now.isoformat()
            
            self.last_update = now
            logger.info(f"Influencer list updated ({len(self.influencers)} total)")
            return True
        
        except Exception as e:
            logger.error(f"Error updating influencer list: {e}")
            return False
    
    def store_influencer(self, username: str, score: float, category: str) -> bool:
        """
        Store a single influencer in the cache and database.
        
        Args:
            username: Twitter username (without @)
            score: Numeric score for ranking
            category: Category classification (bitcoin, ethereum, defi, nft, trading, analysis)
            
        Returns:
            True if storage successful
        """
        try:
            if username not in self.influencers:
                logger.error(f"Influencer {username} not found in cache")
                return False
            
            # Update category mapping
            if username not in self.influencer_categories[category]:
                self.influencer_categories[category].append(username)
            
            # Store in cache
            influencer_data = self.influencers[username]
            influencer_data["category"] = category
            influencer_data["score"] = score
            
            # Persist to storage (if database method exists)
            if hasattr(self.storage, "store_influencer"):
                self.storage.store_influencer({
                    "username": username,
                    "score": score,
                    "category": category,
                    "profile": influencer_data.get("profile", {}),
                    "stored_at": datetime.utcnow().isoformat(),
                })
            
            logger.debug(f"Stored influencer: @{username} (score: {score:.1f}, {category})")
            return True
        
        except Exception as e:
            logger.error(f"Error storing influencer {username}: {e}")
            return False
    
    # ========== Private helper methods ==========
    
    def _search_hashtag(self, hashtag: str) -> List[Dict]:
        """
        Search for tweets with a specific hashtag.
        
        Args:
            hashtag: Hashtag to search (without #)
            
        Returns:
            List of tweet dictionaries
        """
        try:
            # Try to use tweet worker
            if hasattr(self.tweet_worker, "search"):
                tweets = self.tweet_worker.search(f"#{hashtag}", limit=100)
                return tweets if tweets else []
            
            return []
        except Exception as e:
            logger.error(f"Error searching hashtag #{hashtag}: {e}")
            return []
    
    def _fetch_profile(self, username: str) -> Optional[Dict]:
        """
        Fetch full user profile.
        
        Args:
            username: Twitter username (without @)
            
        Returns:
            Profile dictionary or None if not found
        """
        try:
            # Try to use profile worker
            if hasattr(self.profile_worker, "fetch_profile"):
                profile = self.profile_worker.fetch_profile(username)
                return profile
            
            return None
        except Exception as e:
            logger.error(f"Error fetching profile {username}: {e}")
            return None
    
    def _fetch_recent_tweets(self, username: str, limit: int = 10) -> List[Dict]:
        """
        Fetch recent tweets from a user.
        
        Args:
            username: Twitter username
            limit: Maximum tweets to fetch
            
        Returns:
            List of tweet dictionaries
        """
        try:
            # Try to use tweet worker
            if hasattr(self.tweet_worker, "search_user_tweets"):
                tweets = self.tweet_worker.search_user_tweets(username, limit=limit)
                return tweets if tweets else []
            
            return []
        except Exception as e:
            logger.error(f"Error fetching tweets for {username}: {e}")
            return []
    
    def _meets_minimum_requirements(self, profile: Dict) -> bool:
        """
        Check if profile meets minimum requirements for influencer status.
        
        Args:
            profile: Profile dictionary
            
        Returns:
            True if meets requirements
        """
        followers = profile.get("followers_count", 0)
        tweets = profile.get("tweet_count", 0)
        
        return followers >= self.MIN_FOLLOWERS and tweets >= self.MIN_TWEETS
    
    def _is_crypto_content(self, text: str) -> bool:
        """
        Check if tweet contains crypto-related keywords.
        
        Args:
            text: Tweet text
            
        Returns:
            True if content is crypto-related
        """
        if not text:
            return False
        
        text_lower = text.lower()
        
        # Check for any crypto keyword
        all_keywords = []
        for keywords in self.CRYPTO_KEYWORDS.values():
            all_keywords.extend(keywords)
        
        return any(keyword in text_lower for keyword in all_keywords)
    
    def _categorize_influencer(self, profile: Dict, recent_tweets: List[Dict]) -> str:
        """
        Categorize influencer based on their content focus.
        
        Args:
            profile: User profile
            recent_tweets: List of recent tweets
            
        Returns:
            Category name (bitcoin, ethereum, defi, nft, trading, analysis)
        """
        try:
            if not recent_tweets:
                return "analysis"  # Default category
            
            # Count keyword mentions in recent tweets
            category_counts = defaultdict(int)
            
            for tweet in recent_tweets:
                text = tweet.get("text", "").lower()
                
                for category, keywords in self.CRYPTO_KEYWORDS.items():
                    for keyword in keywords:
                        if keyword in text:
                            category_counts[category] += 1
            
            # Return most common category
            if category_counts:
                top_category = max(category_counts.items(), key=lambda x: x[1])[0]
                return top_category
            
            return "analysis"
        
        except Exception as e:
            logger.error(f"Error categorizing influencer: {e}")
            return "analysis"
    
    def _calculate_quality_penalty(self, profile: Dict, recent_tweets: List[Dict]) -> float:
        """
        Calculate quality penalty for spam patterns or low engagement.
        
        Returns a penalty (0 or negative) to reduce score for low-quality accounts.
        
        Args:
            profile: Profile dictionary
            recent_tweets: Recent tweets
            
        Returns:
            Penalty score (0 or negative)
        """
        penalty = 0.0
        
        try:
            bio = profile.get("bio", "").lower()
            
            # Check for spam patterns in bio
            for pattern in self.SPAM_PATTERNS:
                if re.search(pattern, bio, re.IGNORECASE):
                    penalty -= 20
                    break
            
            # Check for very low engagement (if we have recent tweets)
            if recent_tweets:
                avg_engagement = sum(
                    tweet.get("like_count", 0) + tweet.get("retweet_count", 0)
                    for tweet in recent_tweets
                ) / len(recent_tweets)
                
                # If average engagement is extremely low relative to followers
                followers = profile.get("followers_count", 1)
                engagement_ratio = avg_engagement / followers
                
                if engagement_ratio < 0.0001:  # Less than 0.01% engagement
                    penalty -= 10
            
            # Penalize accounts with suspicious follower/tweet ratios
            followers = profile.get("followers_count", 0)
            tweets = profile.get("tweet_count", 1)
            follower_per_tweet = followers / tweets if tweets > 0 else 0
            
            if follower_per_tweet > 100:  # Likely bot-inflated
                penalty -= 15
            
            return penalty
        
        except Exception as e:
            logger.error(f"Error calculating quality penalty: {e}")
            return 0.0
    
    def _store_influencer_data(self, influencer: Dict) -> bool:
        """
        Store influencer data in memory cache.
        
        Args:
            influencer: Influencer dictionary
            
        Returns:
            True if stored successfully
        """
        try:
            username = influencer.get("username")
            if not username:
                return False
            
            self.influencers[username] = influencer
            
            # Add to category index
            category = influencer.get("category", "analysis")
            if username not in self.influencer_categories[category]:
                self.influencer_categories[category].append(username)
            
            logger.debug(f"Cached influencer: @{username}")
            return True
        
        except Exception as e:
            logger.error(f"Error storing influencer data: {e}")
            return False
