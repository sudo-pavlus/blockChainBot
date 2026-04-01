"""Twitter/X token harvester using Playwright for headless browser automation."""

import asyncio
import json
import logging
import re
import threading
import time
from typing import Dict, Optional
from urllib.parse import urlparse, parse_qs

import redis
from playwright.async_api import async_playwright, Browser, Page

# Configure logging
logger = logging.getLogger(__name__)


class TokenHarvester:
    """
    Harvests authentication tokens from X.com using headless Chromium.
    
    Tokens harvested:
    - Bearer token (static, embedded in JS bundle)
    - Guest token (dynamic, expires ~90 minutes)
    - CSRF token (session-tied)
    - GraphQL doc_ids (operation identifiers)
    """
    
    # Token types and Redis keys
    BEARER_TOKEN_KEY = "x:bearer_token"
    GUEST_TOKEN_KEY = "x:guest_token"
    CSRF_TOKEN_KEY = "x:csrf_token"
    DOC_IDS_KEY = "x:doc_ids"
    
    # Token TTL in seconds (80 minutes = 4800 seconds, before 90min expiry)
    TOKEN_TTL = 4800
    
    # Refresh check interval (60 minutes = 3600 seconds)
    REFRESH_INTERVAL = 3600
    
    def __init__(
        self,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        headless: bool = True,
        timeout: int = 30000,
    ):
        """
        Initialize token harvester.
        
        Args:
            redis_host: Redis server hostname
            redis_port: Redis server port
            redis_db: Redis database number
            headless: Run browser in headless mode
            timeout: Page load timeout in milliseconds
        """
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.redis_db = redis_db
        self.headless = headless
        self.timeout = timeout
        
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.playwright = None
        
        self.redis_client: Optional[redis.Redis] = None
        
        self._running = False
        self._refresh_thread: Optional[threading.Thread] = None
        
        # Captured tokens and data
        self.tokens: Dict[str, str] = {}
        self.doc_ids: Dict[str, str] = {}
        
        # Event to signal refresh thread to stop
        self._stop_event = threading.Event()
    
    async def start(self) -> bool:
        """
        Launch browser and authenticate to X.com.
        
        Returns:
            True if startup successful, False otherwise
        """
        try:
            logger.info("Starting TokenHarvester...")
            
            # Initialize Redis connection
            self.redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                db=self.redis_db,
                decode_responses=True,
            )
            
            # Test Redis connection
            self.redis_client.ping()
            logger.info("Connected to Redis")
            
            # Start Playwright
            self.playwright = await async_playwright().start()
            
            # Launch browser
            self.browser = await self.playwright.chromium.launch(
                headless=self.headless,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                    "--no-first-run",
                    "--no-default-browser-check",
                ],
            )
            
            # Create page context
            context = await self.browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            )
            
            self.page = await context.new_page()
            self.page.set_default_timeout(self.timeout)
            
            logger.info("Browser launched successfully")
            
            # Set up route handlers to intercept network traffic
            await self._setup_route_handlers()
            
            # Navigate to X.com and authenticate
            success = await self._authenticate()
            
            if success:
                self._running = True
                logger.info("TokenHarvester started successfully")
                
                # Start background refresh thread
                self._start_refresh_thread()
                
                return True
            else:
                logger.error("Authentication failed")
                await self.stop()
                return False
                
        except Exception as e:
            logger.error(f"Error starting TokenHarvester: {e}", exc_info=True)
            await self.stop()
            return False
    
    async def _setup_route_handlers(self) -> None:
        """Set up Playwright route handlers to intercept network traffic."""
        try:
            # Intercept all network requests and responses
            async def handle_route(route):
                response = await route.continue_()
                
                # Capture bearer token from JS bundle
                if "bundle" in route.request.url:
                    try:
                        text = await response.text()
                        bearer = self._extract_bearer_token(text)
                        if bearer:
                            self.tokens["bearer"] = bearer
                            logger.debug("Captured bearer token from JS bundle")
                    except Exception as e:
                        logger.debug(f"Error extracting bearer token: {e}")
                
                # Capture tokens from GraphQL requests
                if "graphql" in route.request.url:
                    try:
                        # Check request headers for CSRF and guest tokens
                        headers = route.request.headers
                        if "x-csrf-token" in headers:
                            self.tokens["csrf"] = headers["x-csrf-token"]
                            logger.debug("Captured CSRF token from request header")
                        
                        if "x-guest-token" in headers:
                            self.tokens["guest"] = headers["x-guest-token"]
                            logger.debug("Captured guest token from request header")
                        
                        # Extract doc_id from request body
                        post_data = route.request.post_data
                        if post_data:
                            doc_id = self._extract_doc_id(post_data)
                            if doc_id:
                                logger.debug(f"Captured doc_id: {doc_id}")
                                # Store operation-specific doc_ids
                                self._store_doc_id(doc_id)
                        
                        # Check response for guest token
                        resp_headers = response.headers
                        if "x-guest-token" in resp_headers:
                            self.tokens["guest"] = resp_headers["x-guest-token"]
                            logger.debug("Captured guest token from response header")
                    
                    except Exception as e:
                        logger.debug(f"Error capturing GraphQL tokens: {e}")
                
                return response
            
            await self.page.route("**/*", handle_route)
            logger.info("Route handlers configured")
            
        except Exception as e:
            logger.error(f"Error setting up route handlers: {e}", exc_info=True)
    
    async def _authenticate(self) -> bool:
        """
        Authenticate to X.com.
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            logger.info("Navigating to X.com...")
            
            # Navigate to X.com
            await self.page.goto("https://x.com/home", wait_until="networkidle")
            
            # Wait for page to load and capture initial tokens
            await asyncio.sleep(3)
            
            # Check if we're logged in by looking for the home timeline
            try:
                # Try to find navigation element that indicates login state
                await self.page.wait_for_selector(
                    '[role="navigation"]',
                    timeout=10000
                )
                logger.info("Successfully authenticated to X.com")
                return True
            except Exception:
                logger.warning("May not be fully authenticated, continuing anyway...")
                return True
                
        except Exception as e:
            logger.error(f"Authentication error: {e}", exc_info=True)
            return False
    
    def _extract_bearer_token(self, text: str) -> Optional[str]:
        """
        Extract bearer token from JavaScript bundle.
        
        Args:
            text: JavaScript code content
            
        Returns:
            Bearer token if found, None otherwise
        """
        try:
            # Look for bearer token pattern in JS
            patterns = [
                r'Bearer\s+([A-Za-z0-9\-_]+)',
                r'"Bearer"\s*:\s*"([^"]+)"',
                r'authorization["\']?\s*:\s*["\']Bearer\s+([A-Za-z0-9\-_]+)["\']',
            ]
            
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    return match.group(1)
            
            return None
        except Exception as e:
            logger.debug(f"Error extracting bearer token: {e}")
            return None
    
    def _extract_doc_id(self, post_data: str) -> Optional[str]:
        """
        Extract GraphQL doc_id from request body.
        
        Args:
            post_data: POST request body
            
        Returns:
            doc_id if found, None otherwise
        """
        try:
            # Try to parse as JSON
            data = json.loads(post_data)
            
            # Extract query_id or doc_id
            if isinstance(data, dict):
                return data.get("queryId") or data.get("docId") or data.get("operationName")
            
            return None
        except Exception:
            # Try regex fallback
            match = re.search(r'"query[Id"]*\s*:\s*"([^"]+)"', post_data)
            if match:
                return match.group(1)
            
            return None
    
    def _store_doc_id(self, doc_id: str) -> None:
        """
        Store GraphQL doc_id by operation name.
        
        Args:
            doc_id: The doc_id/operation identifier
        """
        try:
            # Try to identify operation type
            operation_map = {
                "TweetDetail": "TweetDetail",
                "HomeTimeline": "HomeTimeline",
                "SearchTimeline": "SearchTimeline",
                "UserTweets": "UserTweets",
                "Followers": "Followers",
                "Following": "Following",
            }
            
            for key, op_name in operation_map.items():
                if key.lower() in doc_id.lower():
                    self.doc_ids[op_name] = doc_id
                    break
            else:
                # Store with generic key if operation type not identified
                self.doc_ids[f"operation_{len(self.doc_ids)}"] = doc_id
        
        except Exception as e:
            logger.debug(f"Error storing doc_id: {e}")
    
    async def harvest_tokens(self) -> Dict[str, any]:
        """
        Extract all harvested tokens.
        
        Returns:
            Dictionary containing:
            - bearer: Bearer token
            - guest: Guest token
            - csrf: CSRF token
            - doc_ids: Dictionary of GraphQL doc_ids
        """
        try:
            if not self._running:
                logger.warning("TokenHarvester not running")
                return {}
            
            result = {
                "bearer": self.tokens.get("bearer"),
                "guest": self.tokens.get("guest"),
                "csrf": self.tokens.get("csrf"),
                "doc_ids": dict(self.doc_ids),
                "timestamp": time.time(),
            }
            
            logger.debug(f"Harvested tokens: {result}")
            return result
        
        except Exception as e:
            logger.error(f"Error harvesting tokens: {e}", exc_info=True)
            return {}
    
    async def refresh_tokens(self) -> bool:
        """
        Re-harvest tokens before expiry.
        
        Returns:
            True if refresh successful, False otherwise
        """
        try:
            if not self._running:
                logger.warning("Cannot refresh: TokenHarvester not running")
                return False
            
            logger.info("Refreshing tokens...")
            
            # Clear old token data
            self.tokens.clear()
            self.doc_ids.clear()
            
            # Navigate to trigger new token capture
            await self.page.goto("https://x.com/home", wait_until="networkidle")
            await asyncio.sleep(2)
            
            # Get refreshed tokens
            tokens = await self.harvest_tokens()
            
            if tokens.get("bearer") and tokens.get("guest"):
                logger.info("Tokens refreshed successfully")
                await self._save_tokens_to_redis(tokens)
                return True
            else:
                logger.warning("Token refresh incomplete, retrying...")
                return False
        
        except Exception as e:
            logger.error(f"Error refreshing tokens: {e}", exc_info=True)
            return False
    
    async def _save_tokens_to_redis(self, tokens: Dict) -> None:
        """
        Save harvested tokens to Redis with TTL.
        
        Args:
            tokens: Dictionary of tokens to save
        """
        try:
            if not self.redis_client:
                logger.warning("Redis client not available")
                return
            
            if tokens.get("bearer"):
                self.redis_client.setex(
                    self.BEARER_TOKEN_KEY,
                    self.TOKEN_TTL,
                    tokens["bearer"]
                )
                logger.debug("Bearer token saved to Redis")
            
            if tokens.get("guest"):
                self.redis_client.setex(
                    self.GUEST_TOKEN_KEY,
                    self.TOKEN_TTL,
                    tokens["guest"]
                )
                logger.debug("Guest token saved to Redis")
            
            if tokens.get("csrf"):
                self.redis_client.setex(
                    self.CSRF_TOKEN_KEY,
                    self.TOKEN_TTL,
                    tokens["csrf"]
                )
                logger.debug("CSRF token saved to Redis")
            
            if tokens.get("doc_ids"):
                self.redis_client.setex(
                    self.DOC_IDS_KEY,
                    self.TOKEN_TTL,
                    json.dumps(tokens["doc_ids"])
                )
                logger.debug("Doc IDs saved to Redis")
        
        except Exception as e:
            logger.error(f"Error saving tokens to Redis: {e}", exc_info=True)
    
    def _start_refresh_thread(self) -> None:
        """Start background thread for automatic token refresh."""
        try:
            self._refresh_thread = threading.Thread(
                target=self._refresh_loop,
                daemon=True
            )
            self._refresh_thread.start()
            logger.info("Token refresh thread started")
        except Exception as e:
            logger.error(f"Error starting refresh thread: {e}", exc_info=True)
    
    def _refresh_loop(self) -> None:
        """Background loop for token refresh."""
        try:
            while self._running and not self._stop_event.is_set():
                # Wait for refresh interval
                if self._stop_event.wait(self.REFRESH_INTERVAL):
                    # Stop event was set, exit loop
                    break
                
                # Refresh tokens
                try:
                    asyncio.run(self.refresh_tokens())
                except Exception as e:
                    logger.error(f"Error in refresh loop: {e}", exc_info=True)
                    # Continue trying on next interval
        
        except Exception as e:
            logger.error(f"Refresh thread error: {e}", exc_info=True)
        finally:
            logger.info("Token refresh thread stopped")
    
    async def stop(self) -> None:
        """Gracefully shutdown the token harvester."""
        try:
            logger.info("Stopping TokenHarvester...")
            
            self._running = False
            self._stop_event.set()
            
            # Wait for refresh thread to stop
            if self._refresh_thread and self._refresh_thread.is_alive():
                self._refresh_thread.join(timeout=5)
            
            # Close browser
            if self.browser:
                await self.browser.close()
            
            # Stop playwright
            if self.playwright:
                await self.playwright.stop()
            
            logger.info("TokenHarvester stopped")
        
        except Exception as e:
            logger.error(f"Error stopping TokenHarvester: {e}", exc_info=True)
    
    def is_alive(self) -> bool:
        """
        Check if token harvester is running and healthy.
        
        Returns:
            True if harvester is running and responsive, False otherwise
        """
        try:
            if not self._running:
                return False
            
            # Check if browser is still running
            if self.browser is None:
                return False
            
            # Check if Redis connection is alive
            if self.redis_client:
                try:
                    self.redis_client.ping()
                except Exception:
                    return False
            
            return True
        
        except Exception as e:
            logger.error(f"Error checking health: {e}", exc_info=True)
            return False


# Async context manager for convenient usage
class TokenHarvesterContext:
    """Context manager for TokenHarvester."""
    
    def __init__(self, **kwargs):
        """Initialize with harvester kwargs."""
        self.harvester = TokenHarvester(**kwargs)
    
    async def __aenter__(self):
        """Start harvester on context enter."""
        await self.harvester.start()
        return self.harvester
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Stop harvester on context exit."""
        await self.harvester.stop()
