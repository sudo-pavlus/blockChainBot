"""
Sentiment Analysis Module for Crypto Trading Bot

Aggregates sentiment from multiple sources (Reddit, News, Fear & Greed Index)
and produces unified sentiment scores for cryptocurrencies.
"""

from typing import Dict, List, Optional
from datetime import datetime
import logging

from data.sentiment_data import get_reddit_sentiment, get_latest_news, get_fear_greed_index
from config import RSSConfig

# Try to import Twitter storage, gracefully handle if unavailable
try:
    from data.twitter_scraper.storage import get_twitter_storage
    TWITTER_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    TWITTER_AVAILABLE = False
    get_twitter_storage = None

logger = logging.getLogger(__name__)


class SentimentAnalyzer:
    """
    Aggregates sentiment from multiple sources to produce unified sentiment scores
    for cryptocurrencies.
    
    Weights different sources:
    - Reddit: 30%
    - News: 30%
    - Twitter: 20%
    - Fear & Greed Index: 20%
    """
    
    # Sentiment source weights
    WEIGHTS = {
        'reddit': 0.30,
        'news': 0.30,
        'fear_greed': 0.20,
        'twitter': 0.20
    }
    
    # Sentiment classification thresholds
    CLASSIFICATIONS = {
        'very_bullish': (0.5, 1.0),
        'bullish': (0.2, 0.5),
        'neutral': (-0.2, 0.2),
        'bearish': (-0.5, -0.2),
        'very_bearish': (-1.0, -0.5)
    }
    
    # Positive and negative keywords for news analysis
    POSITIVE_KEYWORDS = [
        'surge', 'rally', 'bull', 'bullish', 'gain', 'jump', 'spike', 'pump',
        'partnership', 'adoption', 'breakthrough', 'innovation', 'growth',
        'profit', 'recovery', 'rebound', 'upside', 'outperform', 'soar',
        'upgrade', 'approval', 'launch', 'success', 'positive', 'strong'
    ]
    
    NEGATIVE_KEYWORDS = [
        'crash', 'bear', 'bearish', 'decline', 'drop', 'slump', 'dump',
        'loss', 'risk', 'concern', 'warning', 'investigation', 'fraud',
        'hack', 'vulnerability', 'ban', 'regulation', 'negative', 'weak',
        'falling', 'sell', 'selloff', 'downside', 'underperform', 'plunge'
    ]
    
    def __init__(self):
        """Initialize the sentiment analyzer."""
        self.logger = logger
        self._reddit_cache = None
        self._news_cache = None
        self._fear_greed_cache = None
        self._twitter_cache = None
        self._cache_timestamp = None
    
    def analyze_reddit_sentiment(self) -> Dict[str, Dict]:
        """
        Analyze sentiment from Reddit discussions.
        
        Returns:
            {symbol: {score: float, trending: bool, post_count: int}}
            - score: sentiment score from -1.0 to 1.0
            - trending: whether the coin is trending on Reddit
            - post_count: number of posts analyzed
        """
        try:
            reddit_data = get_reddit_sentiment()
            if not reddit_data:
                self.logger.warning("No Reddit sentiment data available")
                return {}
            
            result = {}
            for symbol, data in reddit_data.items():
                # Normalize sentiment score to -1.0 to 1.0 range
                score = float(data.get('sentiment_score', 0))
                score = max(-1.0, min(1.0, score))  # Clamp to valid range
                
                result[symbol] = {
                    'score': score,
                    'trending': data.get('trending', False),
                    'post_count': data.get('post_count', 0)
                }
            
            self._reddit_cache = result
            return result
            
        except Exception as e:
            self.logger.error(f"Error analyzing Reddit sentiment: {e}")
            return {}
    
    def analyze_news_sentiment(self, news: Optional[List[Dict]] = None) -> Dict:
        """
        Analyze sentiment from news headlines and summaries using keyword-based analysis.
        
        Args:
            news: List of news items with 'title' and 'summary' fields.
                  If None, fetches latest news from data source.
        
        Returns:
            {
                overall_sentiment: float (weighted sentiment score),
                key_topics: list (main topics mentioned),
                coin_mentions: {symbol: mention_count}
            }
        """
        try:
            if news is None:
                news = get_latest_news()
            
            if not news:
                self.logger.warning("No news data available")
                return {
                    'overall_sentiment': 0.0,
                    'key_topics': [],
                    'coin_mentions': {}
                }
            
            sentiment_scores = []
            topics = {}
            coin_mentions = {}
            
            for article in news:
                text = f"{article.get('title', '')} {article.get('summary', '')}".lower()
                
                # Count positive and negative keywords
                positive_count = sum(1 for keyword in self.POSITIVE_KEYWORDS if keyword in text)
                negative_count = sum(1 for keyword in self.NEGATIVE_KEYWORDS if keyword in text)
                
                # Calculate sentiment score for this article
                total_keywords = positive_count + negative_count
                if total_keywords > 0:
                    article_sentiment = (positive_count - negative_count) / total_keywords
                else:
                    article_sentiment = 0.0
                
                sentiment_scores.append(article_sentiment)
                
                # Extract topics from article
                title = article.get('title', '')
                if title:
                    topics[title[:50]] = topics.get(title[:50], 0) + 1
                
                # Count cryptocurrency mentions
                for symbol in ['BTC', 'ETH', 'SOL', 'XRP', 'ADA', 'DOGE', 'MATIC', 'AVAX', 'DOT', 'LINK']:
                    if symbol in text:
                        coin_mentions[symbol] = coin_mentions.get(symbol, 0) + 1
            
            # Calculate overall sentiment
            overall_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0.0
            overall_sentiment = max(-1.0, min(1.0, overall_sentiment))
            
            # Get top topics
            key_topics = sorted(topics.items(), key=lambda x: x[1], reverse=True)[:5]
            key_topics = [topic[0] for topic in key_topics]
            
            result = {
                'overall_sentiment': overall_sentiment,
                'key_topics': key_topics,
                'coin_mentions': coin_mentions
            }
            
            self._news_cache = result
            return result
            
        except Exception as e:
            self.logger.error(f"Error analyzing news sentiment: {e}")
            return {
                'overall_sentiment': 0.0,
                'key_topics': [],
                'coin_mentions': {}
            }
    
    def get_fear_greed_impact(self) -> Dict:
        """
        Interpret Fear & Greed Index for trading signals.
        
        Fear & Greed Index interpretation:
        - Extreme Fear (<25): Contrarian buy opportunity (score: 0.6)
        - Fear (25-45): Potential support (score: 0.3)
        - Neutral (45-55): No strong signal (score: 0.0)
        - Greed (55-75): Potential resistance (score: -0.3)
        - Extreme Greed (>75): Potential sell signal (score: -0.6)
        
        Returns:
            {
                index_value: float,
                classification: str,
                sentiment_impact: float,
                signal: str,
                timestamp: str
            }
        """
        try:
            fear_greed_data = get_fear_greed_index()
            if not fear_greed_data:
                self.logger.warning("No Fear & Greed Index data available")
                return {
                    'index_value': 50.0,
                    'classification': 'Neutral',
                    'sentiment_impact': 0.0,
                    'signal': 'Hold',
                    'timestamp': datetime.now().isoformat()
                }
            
            index_value = float(fear_greed_data.get('value', 50))
            
            # Classify Fear & Greed level
            if index_value < 25:
                classification = 'Extreme Fear'
                sentiment_impact = 0.6
                signal = 'Strong Buy - Contrarian Opportunity'
            elif index_value < 45:
                classification = 'Fear'
                sentiment_impact = 0.3
                signal = 'Buy - Potential Support'
            elif index_value < 55:
                classification = 'Neutral'
                sentiment_impact = 0.0
                signal = 'Hold - No Strong Signal'
            elif index_value < 75:
                classification = 'Greed'
                sentiment_impact = -0.3
                signal = 'Sell - Potential Resistance'
            else:
                classification = 'Extreme Greed'
                sentiment_impact = -0.6
                signal = 'Strong Sell - Profit Taking Opportunity'
            
            result = {
                'index_value': index_value,
                'classification': classification,
                'sentiment_impact': sentiment_impact,
                'signal': signal,
                'timestamp': fear_greed_data.get('timestamp', datetime.now().isoformat())
            }
            
            self._fear_greed_cache = result
            return result
            
        except Exception as e:
            self.logger.error(f"Error getting Fear & Greed impact: {e}")
            return {
                'index_value': 50.0,
                'classification': 'Neutral',
                'sentiment_impact': 0.0,
                'signal': 'Hold',
                'timestamp': datetime.now().isoformat()
            }
     
    def _analyze_tweet_text(self, text: str) -> float:
        """
        Apply positive/negative keyword scoring to tweet text.
        
        Args:
            text: Tweet text content
        
        Returns:
            Sentiment score from -1.0 to 1.0
        """
        try:
            if not text:
                return 0.0
            
            text_lower = text.lower()
            
            # Count positive and negative keywords
            positive_count = sum(1 for keyword in self.POSITIVE_KEYWORDS if keyword in text_lower)
            negative_count = sum(1 for keyword in self.NEGATIVE_KEYWORDS if keyword in text_lower)
            
            # Calculate sentiment score
            total_keywords = positive_count + negative_count
            if total_keywords > 0:
                sentiment_score = (positive_count - negative_count) / total_keywords
            else:
                sentiment_score = 0.0
            
            # Clamp to valid range
            return max(-1.0, min(1.0, sentiment_score))
            
        except Exception as e:
            self.logger.error(f"Error analyzing tweet text: {e}")
            return 0.0
    
    def analyze_twitter_sentiment(self) -> Dict[str, Dict]:
        """
        Analyze sentiment from Twitter/X posts about cryptocurrencies.
        
        Queries recent tweets from TwitterStorage and performs keyword-based
        sentiment analysis similar to Reddit analysis.
        
        Returns:
            {symbol: {score: float, tweet_count: int, trending: bool}}
            - score: sentiment score from -1.0 to 1.0
            - tweet_count: number of tweets analyzed
            - trending: whether the coin is trending on Twitter
        """
        try:
            if not TWITTER_AVAILABLE or get_twitter_storage is None:
                self.logger.warning("Twitter integration not available - module not found")
                return {}
            
            # Get Twitter storage instance
            twitter_storage = get_twitter_storage()
            if not twitter_storage:
                self.logger.warning("Could not initialize Twitter storage")
                return {}
            
            # Query recent tweets
            recent_tweets = twitter_storage.get_recent_tweets()
            if not recent_tweets:
                self.logger.warning("No recent tweets available")
                return {}
            
            # Organize tweets by symbol
            tweets_by_symbol = {}
            for tweet in recent_tweets:
                symbol = tweet.get('symbol', '').upper()
                if not symbol:
                    continue
                
                if symbol not in tweets_by_symbol:
                    tweets_by_symbol[symbol] = []
                tweets_by_symbol[symbol].append(tweet)
            
            result = {}
            
            # Analyze tweets for each symbol
            for symbol, tweets in tweets_by_symbol.items():
                if not tweets:
                    continue
                
                # Calculate sentiment scores for each tweet
                sentiment_scores = []
                for tweet in tweets:
                    text = tweet.get('text', '')
                    if text:
                        score = self._analyze_tweet_text(text)
                        sentiment_scores.append(score)
                
                # Calculate average sentiment
                if sentiment_scores:
                    avg_sentiment = sum(sentiment_scores) / len(sentiment_scores)
                    avg_sentiment = max(-1.0, min(1.0, avg_sentiment))
                else:
                    avg_sentiment = 0.0
                
                # Determine if trending (simple heuristic: more tweets = trending)
                trending = len(tweets) > 10  # Threshold for trending
                
                result[symbol] = {
                    'score': avg_sentiment,
                    'tweet_count': len(tweets),
                    'trending': trending
                }
            
            self._twitter_cache = result
            return result
            
        except Exception as e:
            self.logger.error(f"Error analyzing Twitter sentiment: {e}")
            return {}
    
    def get_composite_sentiment(self, symbol: str) -> Dict:
        """
        Combine all sentiment sources into a single composite score.
        
        Args:
            symbol: Cryptocurrency symbol (e.g., 'BTC', 'ETH')
        
        Returns:
            {
                score: float (-1.0 to 1.0),
                classification: str,
                confidence: float (0.0 to 1.0),
                sources: {
                    reddit: {score, weight, component},
                    news: {score, weight, component},
                    twitter: {score, weight, component},
                    fear_greed: {score, weight, component}
                }
            }
        """
        try:
            # Get sentiment from all sources
            reddit_data = self._reddit_cache or self.analyze_reddit_sentiment()
            news_data = self._news_cache or self.analyze_news_sentiment()
            fear_greed_data = self._fear_greed_cache or self.get_fear_greed_impact()
            twitter_data = self._twitter_cache or self.analyze_twitter_sentiment()
            
            # Extract scores
            reddit_score = reddit_data.get(symbol, {}).get('score', 0.0) if reddit_data else 0.0
            news_score = news_data.get('overall_sentiment', 0.0) if news_data else 0.0
            fear_greed_score = fear_greed_data.get('sentiment_impact', 0.0) if fear_greed_data else 0.0
            twitter_score = twitter_data.get(symbol, {}).get('score', 0.0) if twitter_data else 0.0
            
            # Calculate weighted composite score
            composite_score = (
                reddit_score * self.WEIGHTS['reddit'] +
                news_score * self.WEIGHTS['news'] +
                fear_greed_score * self.WEIGHTS['fear_greed'] +
                twitter_score * self.WEIGHTS['twitter']
            )
            
            # Clamp to valid range
            composite_score = max(-1.0, min(1.0, composite_score))
            
            # Determine classification
            classification = self._classify_sentiment(composite_score)
            
            # Calculate confidence based on agreement between sources
            scores = [reddit_score, news_score, fear_greed_score, twitter_score]
            score_variance = max(scores) - min(scores)
            confidence = 1.0 - (score_variance / 2.0)  # Higher agreement = higher confidence
            confidence = max(0.0, min(1.0, confidence))
            
            result = {
                'score': composite_score,
                'classification': classification,
                'confidence': confidence,
                'sources': {
                    'reddit': {
                        'score': reddit_score,
                        'weight': self.WEIGHTS['reddit'],
                        'component': reddit_score * self.WEIGHTS['reddit']
                    },
                    'news': {
                        'score': news_score,
                        'weight': self.WEIGHTS['news'],
                        'component': news_score * self.WEIGHTS['news']
                    },
                    'twitter': {
                        'score': twitter_score,
                        'weight': self.WEIGHTS['twitter'],
                        'component': twitter_score * self.WEIGHTS['twitter']
                    },
                    'fear_greed': {
                        'score': fear_greed_score,
                        'weight': self.WEIGHTS['fear_greed'],
                        'component': fear_greed_score * self.WEIGHTS['fear_greed']
                    }
                }
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error calculating composite sentiment for {symbol}: {e}")
            return {
                'score': 0.0,
                'classification': 'Neutral',
                'confidence': 0.0,
                'sources': {
                    'reddit': {'score': 0.0, 'weight': self.WEIGHTS['reddit'], 'component': 0.0},
                    'news': {'score': 0.0, 'weight': self.WEIGHTS['news'], 'component': 0.0},
                    'twitter': {'score': 0.0, 'weight': self.WEIGHTS['twitter'], 'component': 0.0},
                    'fear_greed': {'score': 0.0, 'weight': self.WEIGHTS['fear_greed'], 'component': 0.0}
                }
            }
    
    
    def _classify_sentiment(self, score: float) -> str:
        """
        Classify sentiment score into one of five categories.
        
        Args:
            score: Sentiment score from -1.0 to 1.0
        
        Returns:
            Sentiment classification string
        """
        for classification, (min_val, max_val) in self.CLASSIFICATIONS.items():
            if min_val <= score <= max_val:
                # Convert classification to title case
                return ' '.join(word.capitalize() for word in classification.split('_'))
        
        return 'Neutral'  # Fallback
    
    def get_multiple_sentiment(self, symbols: List[str]) -> Dict[str, Dict]:
        """
        Get composite sentiment for multiple cryptocurrencies.
        
        Args:
            symbols: List of cryptocurrency symbols
        
        Returns:
            {symbol: sentiment_result_dict}
        """
        results = {}
        for symbol in symbols:
            results[symbol] = self.get_composite_sentiment(symbol)
        return results
    
    def clear_cache(self):
        """Clear cached sentiment data to force refresh on next analysis."""
        self._reddit_cache = None
        self._news_cache = None
        self._fear_greed_cache = None
        self._twitter_cache = None
        self._cache_timestamp = None
