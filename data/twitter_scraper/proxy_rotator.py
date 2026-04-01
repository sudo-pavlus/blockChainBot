"""
Residential Proxy Rotator for Twitter Scraper.

Manages a pool of residential proxies with:
- Round-robin rotation
- Health monitoring and automatic banning
- Failure tracking and recovery
- Pool statistics
"""

import os
import threading
import time
from dataclasses import dataclass, field
from typing import Optional, Dict, List
from urllib.parse import urlparse
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProxyStats:
    """Statistics for a single proxy."""
    proxy: str
    failures: int = 0
    successes: int = 0
    last_used: float = field(default_factory=time.time)
    last_error: Optional[str] = None
    is_banned: bool = False
    ban_reason: Optional[str] = None
    
    def mark_failure(self, error: Optional[str] = None) -> None:
        """Increment failure count and track error."""
        self.failures += 1
        self.last_error = error
        self.last_used = time.time()
    
    def mark_success(self) -> None:
        """Reset failure count and mark successful use."""
        self.failures = 0
        self.successes += 1
        self.last_used = time.time()
        self.last_error = None
    
    def ban(self, reason: str) -> None:
        """Mark proxy as banned."""
        self.is_banned = True
        self.ban_reason = reason
    
    def reset(self) -> None:
        """Reset proxy stats (unban)."""
        self.is_banned = False
        self.ban_reason = None
        self.failures = 0


class ProxyRotator:
    """
    Manages a pool of residential proxies with health monitoring.
    
    Features:
    - Round-robin rotation through proxy pool
    - Automatic banning after 3 consecutive failures
    - Manual banning for specific errors (403, 429)
    - Health monitoring and statistics
    - Thread-safe operations
    """
    
    # Default ban threshold
    BAN_THRESHOLD = 3
    
    def __init__(self, proxies: Optional[List[str]] = None, auto_ban_threshold: int = 3):
        """
        Initialize proxy rotator.
        
        Args:
            proxies: List of proxy URLs in format:
                     http://user:pass@host:port
                     https://user:pass@host:port
                     socks5://user:pass@host:port
            auto_ban_threshold: Number of failures before auto-banning
        """
        self.auto_ban_threshold = auto_ban_threshold
        self.proxy_stats: Dict[str, ProxyStats] = {}
        self.current_index = 0
        self.lock = threading.RLock()
        
        # Load proxies from environment or config if not provided
        if proxies is None:
            proxies = self._load_proxies_from_config()
        
        # Initialize proxy pool
        for proxy in (proxies or []):
            self.add_proxy(proxy)
        
        logger.info(f"ProxyRotator initialized with {len(self.proxy_stats)} proxies")
    
    def _load_proxies_from_config(self) -> List[str]:
        """Load proxies from environment or config file."""
        proxies = []
        
        # Try environment variable first
        env_proxies = os.getenv("PROXY_LIST", "").strip()
        if env_proxies:
            proxies = [p.strip() for p in env_proxies.split(",") if p.strip()]
            logger.info(f"Loaded {len(proxies)} proxies from PROXY_LIST environment variable")
            return proxies
        
        # Try config file
        config_file = os.getenv("PROXIES_FILE", "config/proxies.txt")
        if os.path.exists(config_file):
            try:
                with open(config_file, "r") as f:
                    proxies = [
                        line.strip() 
                        for line in f.readlines() 
                        if line.strip() and not line.strip().startswith("#")
                    ]
                logger.info(f"Loaded {len(proxies)} proxies from {config_file}")
            except Exception as e:
                logger.warning(f"Failed to load proxies from {config_file}: {e}")
        
        return proxies
    
    def add_proxy(self, proxy: str) -> bool:
        """
        Add a proxy to the pool.
        
        Args:
            proxy: Proxy URL
            
        Returns:
            True if added successfully, False if invalid or duplicate
        """
        with self.lock:
            proxy = proxy.strip()
            
            # Validate proxy format
            if not self._validate_proxy_format(proxy):
                logger.error(f"Invalid proxy format: {proxy}")
                return False
            
            # Check for duplicates
            if proxy in self.proxy_stats:
                logger.warning(f"Proxy already in pool: {proxy}")
                return False
            
            # Add proxy
            self.proxy_stats[proxy] = ProxyStats(proxy=proxy)
            logger.info(f"Added proxy: {proxy}")
            return True
    
    def remove_proxy(self, proxy: str) -> bool:
        """
        Remove a proxy from the pool.
        
        Args:
            proxy: Proxy URL
            
        Returns:
            True if removed, False if not found
        """
        with self.lock:
            if proxy in self.proxy_stats:
                del self.proxy_stats[proxy]
                logger.info(f"Removed proxy: {proxy}")
                return True
            return False
    
    def ban_proxy(self, proxy: str, reason: str = "Manual ban") -> bool:
        """
        Manually ban a proxy.
        
        Args:
            proxy: Proxy URL
            reason: Reason for banning
            
        Returns:
            True if banned, False if proxy not found
        """
        with self.lock:
            if proxy in self.proxy_stats:
                self.proxy_stats[proxy].ban(reason)
                logger.warning(f"Banned proxy: {proxy} - {reason}")
                return True
            return False
    
    def unban_proxy(self, proxy: str) -> bool:
        """
        Unban a previously banned proxy.
        
        Args:
            proxy: Proxy URL
            
        Returns:
            True if unbanned, False if proxy not found or not banned
        """
        with self.lock:
            if proxy in self.proxy_stats:
                if self.proxy_stats[proxy].is_banned:
                    self.proxy_stats[proxy].reset()
                    logger.info(f"Unbanned proxy: {proxy}")
                    return True
            return False
    
    def get_next_proxy(self) -> Optional[str]:
        """
        Get next proxy in rotation (round-robin).
        
        Returns:
            Next available proxy URL, or None if no proxies available
        """
        with self.lock:
            if not self.proxy_stats:
                logger.warning("No proxies available")
                return None
            
            # Get active proxies
            active_proxies = [
                p for p in self.proxy_stats.values() 
                if not p.is_banned
            ]
            
            if not active_proxies:
                logger.warning("No active proxies available (all banned)")
                return None
            
            # Round-robin selection
            self.current_index = self.current_index % len(active_proxies)
            proxy = active_proxies[self.current_index].proxy
            self.current_index += 1
            
            return proxy
    
    def mark_success(self, proxy: str) -> None:
        """
        Mark a proxy as successful.
        
        Args:
            proxy: Proxy URL
        """
        with self.lock:
            if proxy in self.proxy_stats:
                self.proxy_stats[proxy].mark_success()
                logger.debug(f"Marked success for proxy: {proxy}")
    
    def mark_failure(
        self, 
        proxy: str, 
        error: Optional[str] = None,
        status_code: Optional[int] = None
    ) -> None:
        """
        Mark a proxy as failed and check for auto-ban conditions.
        
        Auto-bans for:
        - 3 consecutive failures
        - HTTP 403 (Forbidden)
        - HTTP 429 (Too Many Requests)
        
        Args:
            proxy: Proxy URL
            error: Error message
            status_code: HTTP status code (if applicable)
        """
        with self.lock:
            if proxy not in self.proxy_stats:
                logger.warning(f"Unknown proxy: {proxy}")
                return
            
            stats = self.proxy_stats[proxy]
            stats.mark_failure(error)
            
            # Check for HTTP-based auto-ban conditions
            if status_code:
                if status_code == 403:
                    stats.ban("HTTP 403 Forbidden - Rate limited or blocked")
                    logger.warning(f"Auto-banned proxy (403): {proxy}")
                    return
                elif status_code == 429:
                    stats.ban("HTTP 429 Too Many Requests")
                    logger.warning(f"Auto-banned proxy (429): {proxy}")
                    return
            
            # Check for consecutive failure threshold
            if stats.failures >= self.auto_ban_threshold:
                stats.ban(f"{self.auto_ban_threshold} consecutive failures")
                logger.warning(
                    f"Auto-banned proxy ({self.auto_ban_threshold} failures): {proxy}"
                )
    
    def get_pool_health(self) -> Dict:
        """
        Get health statistics for the proxy pool.
        
        Returns:
            Dictionary with:
            - total: Total proxies in pool
            - active: Non-banned proxies
            - banned: Banned proxies
            - total_successes: Combined successful requests
            - total_failures: Combined failed requests
            - proxies: List of proxy details
        """
        with self.lock:
            if not self.proxy_stats:
                return {
                    "total": 0,
                    "active": 0,
                    "banned": 0,
                    "total_successes": 0,
                    "total_failures": 0,
                    "proxies": []
                }
            
            active = sum(1 for p in self.proxy_stats.values() if not p.is_banned)
            banned = len(self.proxy_stats) - active
            
            total_successes = sum(p.successes for p in self.proxy_stats.values())
            total_failures = sum(p.failures for p in self.proxy_stats.values())
            
            proxies_detail = []
            for proxy_url, stats in self.proxy_stats.items():
                proxies_detail.append({
                    "proxy": proxy_url,
                    "status": "banned" if stats.is_banned else "active",
                    "successes": stats.successes,
                    "failures": stats.failures,
                    "last_used": stats.last_used,
                    "last_error": stats.last_error,
                    "ban_reason": stats.ban_reason
                })
            
            return {
                "total": len(self.proxy_stats),
                "active": active,
                "banned": banned,
                "total_successes": total_successes,
                "total_failures": total_failures,
                "proxies": proxies_detail
            }
    
    @staticmethod
    def _validate_proxy_format(proxy: str) -> bool:
        """
        Validate proxy URL format.
        
        Args:
            proxy: Proxy URL to validate
            
        Returns:
            True if valid, False otherwise
        """
        try:
            # Parse URL
            parsed = urlparse(proxy)
            
            # Check scheme
            if parsed.scheme not in ["http", "https", "socks5"]:
                return False
            
            # Check for host and port
            if not parsed.hostname or not parsed.port:
                return False
            
            # Validate port is in valid range
            if not (1 <= parsed.port <= 65535):
                return False
            
            return True
        except Exception:
            return False
    
    def get_proxy_count(self) -> Dict[str, int]:
        """
        Get count of proxies in different states.
        
        Returns:
            Dictionary with counts of active, banned, and total proxies
        """
        with self.lock:
            total = len(self.proxy_stats)
            banned = sum(1 for p in self.proxy_stats.values() if p.is_banned)
            active = total - banned
            
            return {
                "total": total,
                "active": active,
                "banned": banned
            }
    
    def reset_all_stats(self) -> None:
        """Reset all proxy statistics."""
        with self.lock:
            for stats in self.proxy_stats.values():
                if stats.is_banned:
                    stats.reset()
            logger.info("Reset all proxy statistics")
    
    def reset_proxy_stats(self, proxy: str) -> bool:
        """
        Reset statistics for a specific proxy.
        
        Args:
            proxy: Proxy URL
            
        Returns:
            True if reset, False if proxy not found
        """
        with self.lock:
            if proxy in self.proxy_stats:
                self.proxy_stats[proxy].reset()
                logger.info(f"Reset stats for proxy: {proxy}")
                return True
            return False
    
    def get_active_proxies(self) -> List[str]:
        """
        Get list of all active (non-banned) proxies.
        
        Returns:
            List of proxy URLs
        """
        with self.lock:
            return [
                p.proxy 
                for p in self.proxy_stats.values() 
                if not p.is_banned
            ]
    
    def get_banned_proxies(self) -> List[str]:
        """
        Get list of all banned proxies.
        
        Returns:
            List of proxy URLs
        """
        with self.lock:
            return [
                p.proxy 
                for p in self.proxy_stats.values() 
                if p.is_banned
            ]


# Global proxy rotator instance (lazy initialization)
_proxy_rotator: Optional[ProxyRotator] = None
_rotator_lock = threading.Lock()


def get_proxy_rotator(proxies: Optional[List[str]] = None) -> ProxyRotator:
    """
    Get or create the global proxy rotator instance (singleton pattern).
    
    Args:
        proxies: Optional list of proxies to initialize with
        
    Returns:
        ProxyRotator instance
    """
    global _proxy_rotator
    
    if _proxy_rotator is None:
        with _rotator_lock:
            if _proxy_rotator is None:
                _proxy_rotator = ProxyRotator(proxies)
    
    return _proxy_rotator


def reset_proxy_rotator() -> None:
    """Reset the global proxy rotator instance."""
    global _proxy_rotator
    _proxy_rotator = None
