"""
Proxy Configuration - Load from proxies.txt file

Provides utilities to load and manage proxy list for scraping.
"""

import os
from typing import List

# Parse proxies from proxies.txt file
def get_proxy_list() -> List[str]:
    """
    Load proxy list from proxies.txt file.
    
    Returns:
        List of proxy URLs in format: http://user:pass@host:port
    """
    proxies_file = os.path.join(
        os.path.dirname(__file__), 
        "proxies.txt"
    )
    
    if not os.path.exists(proxies_file):
        return []
    
    try:
        with open(proxies_file, 'r') as f:
            proxies = [line.strip() for line in f if line.strip()]
        return proxies
    except Exception:
        return []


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
