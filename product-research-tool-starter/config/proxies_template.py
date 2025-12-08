"""
Proxy Configuration Template

Store actual proxies as environment variables in Replit secrets.
This file shows the structure only.

Format: PROXIES_LIST=[proxy1,proxy2,...] where each proxy is:
  - "http://username:password@host:port"
  - "socks5://username:password@host:port"
"""

import os
from typing import List

# Parse proxies from environment variable (comma-separated)
def get_proxy_list() -> List[str]:
    """
    Load proxy list from PROXIES_LIST environment variable.
    
    Returns:
        List of proxy URLs in format: http://user:pass@host:port
    """
    proxies_env = os.getenv("PROXIES_LIST", "")
    
    if not proxies_env:
        return []
    
    # Split by comma and strip whitespace
    proxies = [p.strip() for p in proxies_env.split(",") if p.strip()]
    return proxies


def get_proxy_for_request(index: int = 0) -> str:
    """
    Get a proxy from the list by index (for rotation).
    
    Args:
        index: Index in proxy list (use % len(proxies) for cycling)
    
    Returns:
        Proxy URL string
    """
    proxies = get_proxy_list()
    if not proxies:
        return None
    return proxies[index % len(proxies)]


# Example usage:
if __name__ == "__main__":
    proxies = get_proxy_list()
    print(f"✅ Loaded {len(proxies)} proxies")
    
    if proxies:
        for i, proxy in enumerate(proxies[:3]):
            print(f"  {i+1}. {proxy[:50]}...")  # Hide sensitive data
