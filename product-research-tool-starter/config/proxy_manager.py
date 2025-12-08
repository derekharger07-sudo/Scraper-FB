"""
Proxy Manager - Handles proxy rotation and state tracking for scrapers.

Tracks which proxy is in use, how many ads scraped per proxy, and auto-rotates
based on configurable thresholds (ads count or time).
"""

import os
import time
from typing import Optional, List, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class ProxyManager:
    """Manages proxy rotation with configurable thresholds."""
    
    def __init__(
        self,
        rotate_every_n_ads: int = 50,
        rotate_every_n_minutes: int = 5,
        rotate_on_error: bool = True
    ):
        """
        Initialize proxy manager.
        
        Args:
            rotate_every_n_ads: Rotate after scraping N ads
            rotate_every_n_minutes: Rotate after N minutes
            rotate_on_error: Rotate immediately on error
        """
        self.proxies = self._load_proxies()
        self.current_index = 0
        self.ads_scraped = 0
        self.last_rotation_time = datetime.now()
        self.error_count = 0
        
        self.rotate_every_n_ads = rotate_every_n_ads
        self.rotate_every_n_minutes = rotate_every_n_minutes
        self.rotate_on_error = rotate_on_error
        
        if not self.proxies:
            logger.warning("⚠️ No proxies loaded! Scraper will use direct connection.")
        else:
            logger.info(f"✅ Loaded {len(self.proxies)} proxies")
    
    def _load_proxies(self) -> List[str]:
        """Load proxies from PROXIES_LIST environment variable."""
        proxies_env = os.getenv("PROXIES_LIST", "")
        if not proxies_env:
            return []
        
        proxies = [p.strip() for p in proxies_env.split(",") if p.strip()]
        return proxies
    
    def get_current_proxy(self) -> Optional[str]:
        """Get current proxy without rotating."""
        if not self.proxies:
            return None
        return self.proxies[self.current_index]
    
    def should_rotate(self) -> Tuple[bool, str]:
        """
        Check if proxy should be rotated.
        
        Returns:
            (should_rotate, reason)
        """
        if not self.proxies or len(self.proxies) <= 1:
            return False, "No proxies or only 1 proxy"
        
        # Check ad count threshold
        if self.ads_scraped >= self.rotate_every_n_ads:
            return True, f"Reached {self.ads_scraped} ads (limit: {self.rotate_every_n_ads})"
        
        # Check time threshold
        time_elapsed = (datetime.now() - self.last_rotation_time).total_seconds() / 60
        if time_elapsed >= self.rotate_every_n_minutes:
            return True, f"Reached {time_elapsed:.1f} minutes (limit: {self.rotate_every_n_minutes})"
        
        return False, ""
    
    def rotate(self, reason: str = "Manual rotation") -> str:
        """
        Rotate to next proxy.
        
        Args:
            reason: Why we're rotating
        
        Returns:
            New proxy URL
        """
        if not self.proxies:
            return None
        
        old_proxy = self.get_current_proxy()
        self.current_index = (self.current_index + 1) % len(self.proxies)
        new_proxy = self.get_current_proxy()
        
        # Reset counters
        self.ads_scraped = 0
        self.last_rotation_time = datetime.now()
        self.error_count = 0
        
        logger.info(
            f"🔄 Rotating proxy [{self.current_index}/{len(self.proxies)}] | "
            f"Reason: {reason}"
        )
        
        return new_proxy
    
    def record_ad(self) -> None:
        """Record that one ad was scraped with current proxy."""
        self.ads_scraped += 1
        
        should_rotate, reason = self.should_rotate()
        if should_rotate:
            self.rotate(reason)
    
    def record_error(self, error: str = "Unknown error") -> Optional[str]:
        """
        Record an error and optionally rotate proxy.
        
        Args:
            error: Error description
        
        Returns:
            New proxy if rotated, else None
        """
        self.error_count += 1
        logger.error(f"❌ Error with proxy {self.current_index}: {error}")
        
        if self.rotate_on_error:
            return self.rotate(f"Error: {error}")
        
        return None
    
    def get_proxy_dict(self) -> dict:
        """
        Get proxy dict for requests library.
        
        Returns:
            Dict with 'http' and 'https' keys, or empty dict if no proxy
        """
        proxy = self.get_current_proxy()
        if not proxy:
            return {}
        
        return {
            'http': proxy,
            'https': proxy
        }
    
    def stats(self) -> dict:
        """Get current proxy manager statistics."""
        return {
            'total_proxies': len(self.proxies),
            'current_proxy_index': self.current_index,
            'current_proxy': self.get_current_proxy(),
            'ads_scraped_with_current': self.ads_scraped,
            'errors_with_current': self.error_count,
            'time_since_rotation': (datetime.now() - self.last_rotation_time).total_seconds() / 60,
            'should_rotate': self.should_rotate()[0]
        }


# Global proxy manager instance
_proxy_manager: Optional[ProxyManager] = None


def init_proxy_manager(
    rotate_every_n_ads: int = 50,
    rotate_every_n_minutes: int = 5,
    rotate_on_error: bool = True
) -> ProxyManager:
    """Initialize global proxy manager."""
    global _proxy_manager
    _proxy_manager = ProxyManager(rotate_every_n_ads, rotate_every_n_minutes, rotate_on_error)
    return _proxy_manager


def get_proxy_manager() -> ProxyManager:
    """Get global proxy manager instance."""
    global _proxy_manager
    if _proxy_manager is None:
        _proxy_manager = ProxyManager()
    return _proxy_manager
