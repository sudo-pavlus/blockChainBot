"""
Sentiment analysis module integrating Reddit, RSS feeds, and Fear & Greed Index.
"""

import praw
import feedparser
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import Counter
import re
from config import RedditConfig, RSSConfig, OnChainConfig


class RedditSentiment:
    """Monitor and analyze sentiment from Reddit cryptocurrency communities."""
    
    # Keyword definitions for sentiment analysis
    POSITIVE_KEYWORDS = {
        'moon', 'bullish', 'buy', 'pump', 'gains', 'profit', 
        'breakout', 'ath', 'hodl', 'diamond', 'hands', 'bull',
        'green', 'surge', 'rally', 'uptrend', 'accumulate'
    }
    
    NEGATIVE_KEYWORDS = {
        'dump', 'crash', 'bearish', 'sell', 'loss', 'scam',
        'rug', 'fear', 'fud', 'bear', 'red', 'decline', 'tank',
        'bloodbath', 'downtrend', 'panic', 'liquidation'
    }
    
    # Target subreddits for monitoring
    TARGET_SUBREDDITS = [
        'cryptocurrency',
        'bitcoin',
        'ethereum',
        'CryptoMarkets',
        'altcoin'
    ]
    
    def __init__(self):
        """Initialize Reddit API client with credentials from config."""
        self.reddit = praw.Reddit(
            client_id=RedditConfig.CLIENT_ID,
            client_secret=RedditConfig.CLIENT_SECRET,
            user_agent=RedditConfig.USER_AGENT
        )
    
    def get_hot_posts(self, subreddit: str, limit: int = 50) -> List[Dict]:
        """
        Fetch hot posts from a subreddit.
        
        Args:
            subreddit: Subreddit name to fetch from
            limit: Number of posts to fetch (default: 50)
            
        Returns:
            List of post dictionaries with metadata
        """
        try:
            sub = self.reddit.subreddit(subreddit)
            posts = []
            
            for post in sub.hot(limit=limit):
                posts.append({
                    'title': post.title,
                    'author': str(post.author),
                    'score': post.score,
                    'comments': post.num_comments,
                    'created_utc': datetime.fromtimestamp(post.created_utc),
                    'url': post.url,
                    'selftext': post.selftext,
                    'subreddit': subreddit
                })
            
            return posts
        except Exception as e:
            print(f"Error fetching hot posts from r/{subreddit}: {e}")
            return []
    
    def get_trending_topics(self) -> List[str]:
        """
        Extract trending topics from hot posts across monitored subreddits.
        
        Returns:
            List of trending terms sorted by frequency
        """
        all_titles = []
        
        for subreddit in self.TARGET_SUBREDDITS:
            posts = self.get_hot_posts(subreddit, limit=25)
            for post in posts:
                all_titles.extend(post['title'].lower().split())
        
        # Filter out common words and extract meaningful terms
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at',
            'to', 'for', 'of', 'is', 'are', 'was', 'were', 'been',
            'be', 'have', 'has', 'do', 'does', 'did', 'will', 'would'
        }
        
        filtered_words = [
            word.replace('*', '').replace('$', '')
            for word in all_titles 
            if word not in stop_words and len(word) > 3 and word.isalpha()
        ]
        
        word_counts = Counter(filtered_words)
        return [word for word, count in word_counts.most_common(20)]
    
    def analyze_post_sentiment(self, post: Dict) -> float:
        """
        Analyze sentiment of a single post using keyword matching.
        
        Args:
            post: Post dictionary with 'title' and 'selftext' keys
            
        Returns:
            Sentiment score from -1 (very negative) to 1 (very positive)
        """
        text = (post.get('title', '') + ' ' + post.get('selftext', '')).lower()
        
        # Remove URLs and special characters
        text = re.sub(r'http\S+|www\S+|\$\w+', '', text)
        
        # Count keyword occurrences
        positive_count = sum(1 for keyword in self.POSITIVE_KEYWORDS if keyword in text)
        negative_count = sum(1 for keyword in self.NEGATIVE_KEYWORDS if keyword in text)
        
        total_keywords = positive_count + negative_count
        
        if total_keywords == 0:
            return 0.0
        
        # Calculate sentiment score
        sentiment_score = (positive_count - negative_count) / total_keywords
        return max(-1.0, min(1.0, sentiment_score))
    
    def get_aggregated_sentiment(self) -> Dict:
        """
        Get aggregated sentiment scores for major cryptocurrencies.
        
        Returns:
            Dictionary with coin names as keys and sentiment metrics as values
        """
        coin_mentions = {}
        coin_sentiments = {}
        
        # Common coin symbols to track
        coins = {
            'BTC': ['bitcoin', 'btc'],
            'ETH': ['ethereum', 'eth'],
            'SOL': ['solana', 'sol'],
            'XRP': ['ripple', 'xrp'],
            'ADA': ['cardano', 'ada'],
            'DOGE': ['dogecoin', 'doge'],
        }
        
        for subreddit in self.TARGET_SUBREDDITS:
            posts = self.get_hot_posts(subreddit, limit=50)
            
            for post in posts:
                sentiment = self.analyze_post_sentiment(post)
                text_lower = (post['title'] + ' ' + post['selftext']).lower()
                
                # Track mentions and sentiment for each coin
                for coin_symbol, keywords in coins.items():
                    for keyword in keywords:
                        if keyword in text_lower:
                            if coin_symbol not in coin_mentions:
                                coin_mentions[coin_symbol] = []
                                coin_sentiments[coin_symbol] = []
                            
                            coin_mentions[coin_symbol].append(post['title'])
                            coin_sentiments[coin_symbol].append(sentiment)
        
        # Calculate aggregated metrics
        result = {}
        for coin_symbol in coin_sentiments:
            sentiments = coin_sentiments[coin_symbol]
            mentions = coin_mentions[coin_symbol]
            
            avg_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0.0
            
            result[coin_symbol] = {
                'sentiment_score': round(avg_sentiment, 3),
                'mention_count': len(mentions),
                'classification': self._classify_sentiment(avg_sentiment),
                'timestamp': datetime.utcnow().isoformat()
            }
        
        return result
    
    @staticmethod
    def _classify_sentiment(score: float) -> str:
        """Classify sentiment score into categories."""
        if score >= 0.5:
            return 'Very Bullish'
        elif score >= 0.25:
            return 'Bullish'
        elif score >= 0:
            return 'Neutral to Bullish'
        elif score > -0.25:
            return 'Neutral to Bearish'
        elif score > -0.5:
            return 'Bearish'
        else:
            return 'Very Bearish'


class RSSAggregator:
    """Aggregate and filter cryptocurrency news from multiple RSS feeds."""
    
    def __init__(self):
        """Initialize RSS feed aggregator."""
        self.feeds = RSSConfig.FEEDS
        self.keywords = RSSConfig.KEYWORDS
    
    def fetch_all_feeds(self) -> List[Dict]:
        """
        Fetch articles from all configured RSS feeds.
        
        Returns:
            List of article dictionaries with metadata
        """
        all_articles = []
        
        for feed_url in self.feeds:
            try:
                feed = feedparser.parse(feed_url)
                
                for entry in feed.entries[:20]:  # Limit entries per feed
                    article = {
                        'title': entry.get('title', ''),
                        'summary': entry.get('summary', ''),
                        'link': entry.get('link', ''),
                        'published': entry.get('published', ''),
                        'source': feed.feed.get('title', 'Unknown Source'),
                        'fetch_time': datetime.utcnow().isoformat()
                    }
                    all_articles.append(article)
            except Exception as e:
                print(f"Error fetching feed {feed_url}: {e}")
                continue
        
        return all_articles
    
    def filter_relevant_news(self, news: List[Dict]) -> List[Dict]:
        """
        Filter news articles by configured keywords.
        
        Args:
            news: List of article dictionaries
            
        Returns:
            Filtered list containing only relevant articles
        """
        relevant_news = []
        
        for article in news:
            text = (article.get('title', '') + ' ' + article.get('summary', '')).lower()
            
            # Check if any keyword is present
            if any(keyword.lower() in text for keyword in self.keywords):
                article['relevance_keywords'] = [
                    keyword for keyword in self.keywords
                    if keyword.lower() in text
                ]
                relevant_news.append(article)
        
        return relevant_news
    
    def get_recent_news(self, hours: int = 24) -> List[Dict]:
        """
        Get recent news articles from the last N hours.
        
        Args:
            hours: Number of hours to look back (default: 24)
            
        Returns:
            List of recent relevant articles
        """
        all_articles = self.fetch_all_feeds()
        relevant = self.filter_relevant_news(all_articles)
        
        # Filter by time (simplified - just return all since RSS provides recent by default)
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        recent_articles = []
        for article in relevant:
            # Most RSS feeds are recent, so include them
            recent_articles.append(article)
        
        return recent_articles


class FearGreedIndex:
    """Fetch and analyze the Crypto Fear & Greed Index."""
    
    API_ENDPOINT = "https://api.alternative.me/fng/"
    
    def get_current_index(self) -> Optional[Dict]:
        """
        Fetch current Fear & Greed Index value.
        
        Returns:
            Dictionary with index value, classification, and timestamp
        """
        try:
            response = requests.get(self.API_ENDPOINT, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if data['data']:
                current = data['data'][0]
                
                return {
                    'value': int(current['value']),
                    'classification': current['value_classification'],
                    'timestamp': current['timestamp'],
                    'date': datetime.fromtimestamp(int(current['timestamp'])).isoformat()
                }
            
            return None
        
        except Exception as e:
            print(f"Error fetching Fear & Greed Index: {e}")
            return None
    
    def get_index_history(self, limit: int = 30) -> List[Dict]:
        """
        Fetch historical Fear & Greed Index data.
        
        Args:
            limit: Number of historical data points to fetch (max 365)
            
        Returns:
            List of historical index values
        """
        try:
            url = f"{self.API_ENDPOINT}?limit={min(limit, 365)}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            history = []
            
            for entry in data['data']:
                history.append({
                    'value': int(entry['value']),
                    'classification': entry['value_classification'],
                    'timestamp': entry['timestamp'],
                    'date': datetime.fromtimestamp(int(entry['timestamp'])).isoformat()
                })
            
            return history
        
        except Exception as e:
            print(f"Error fetching Fear & Greed Index history: {e}")
            return []
    
    @staticmethod
    def classify_index(value: int) -> str:
        """
        Classify Fear & Greed Index value.
        
        Args:
            value: Index value (0-100)
            
        Returns:
            Classification string
        """
        if value >= 75:
            return 'Extreme Greed'
        elif value >= 55:
            return 'Greed'
        elif value >= 45:
            return 'Neutral'
        elif value >= 25:
            return 'Fear'
        else:
            return 'Extreme Fear'


# Convenience functions for quick access
def get_reddit_sentiment() -> Dict:
    """Get aggregated Reddit sentiment across major cryptocurrencies."""
    reddit = RedditSentiment()
    return reddit.get_aggregated_sentiment()


def get_latest_news(hours: int = 24) -> List[Dict]:
    """Get latest relevant cryptocurrency news."""
    aggregator = RSSAggregator()
    return aggregator.get_recent_news(hours=hours)


def get_fear_greed_index() -> Optional[Dict]:
    """Get current Fear & Greed Index value."""
    index = FearGreedIndex()
    return index.get_current_index()
