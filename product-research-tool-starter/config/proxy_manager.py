"""
Per-Agent Proxy Manager - 25 agents, 2 proxies each, per-keyword rotation.

Each agent gets 2 dedicated proxies and rotates between them when a keyword finishes.
"""

import os
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class PerAgentProxyManager:
    """Manages proxy allocation for 25 agents (2 proxies per agent)."""
    
    def __init__(self, proxies_file: str = "config/proxies.txt"):
        """
        Initialize per-agent proxy manager.
        
        Args:
            proxies_file: Path to proxies.txt file
        """
        self.proxies = self._load_proxies_from_file(proxies_file)
        self.agent_proxies: Dict[int, List[str]] = {}
        self.agent_current_idx: Dict[int, int] = {}
        self.agent_stats: Dict[int, Dict] = {}
        
        if len(self.proxies) >= 50:
            self._allocate_proxies_to_agents()
        else:
            logger.warning(f"⚠️ Only {len(self.proxies)} proxies loaded. Need 50 for 25 agents.")
    
    def _load_proxies_from_file(self, proxies_file: str) -> List[str]:
        """Load proxies from file."""
        try:
            file_path = Path(proxies_file)
            if not file_path.exists():
                logger.error(f"❌ Proxies file not found: {proxies_file}")
                return []
            
            with open(file_path, 'r') as f:
                proxies = [line.strip() for line in f if line.strip()]
            
            logger.info(f"✅ Loaded {len(proxies)} proxies from {proxies_file}")
            return proxies
        except Exception as e:
            logger.error(f"❌ Error loading proxies: {e}")
            return []
    
    def _allocate_proxies_to_agents(self) -> None:
        """Allocate 2 proxies to each of 25 agents."""
        for agent_id in range(25):
            # Agent 0 gets proxies 0-1, Agent 1 gets 2-3, etc.
            proxy_pair = [
                self.proxies[agent_id * 2],
                self.proxies[agent_id * 2 + 1]
            ]
            self.agent_proxies[agent_id] = proxy_pair
            self.agent_current_idx[agent_id] = 0
            self.agent_stats[agent_id] = {
                "keywords_completed": 0,
                "current_proxy": proxy_pair[0],
                "last_rotation": datetime.now(),
            }
        
        logger.info(f"✅ Allocated {len(self.proxies)} proxies to 25 agents")
    
    def get_proxy_for_agent(self, agent_id: int) -> Optional[str]:
        """Get current proxy for agent (without rotating)."""
        if agent_id not in self.agent_proxies:
            logger.warning(f"⚠️ Agent {agent_id} not found")
            return None
        
        idx = self.agent_current_idx[agent_id]
        return self.agent_proxies[agent_id][idx]
    
    def rotate_proxy_for_agent(self, agent_id: int, keyword: str = "") -> Optional[str]:
        """
        Rotate to next proxy when keyword finishes.
        
        Args:
            agent_id: Agent ID (0-24)
            keyword: Keyword that just finished (for logging)
        
        Returns:
            New proxy URL
        """
        if agent_id not in self.agent_proxies:
            return None
        
        # Rotate between the 2 proxies
        self.agent_current_idx[agent_id] = (self.agent_current_idx[agent_id] + 1) % 2
        new_proxy = self.agent_proxies[agent_id][self.agent_current_idx[agent_id]]
        
        # Update stats
        self.agent_stats[agent_id]["keywords_completed"] += 1
        self.agent_stats[agent_id]["current_proxy"] = new_proxy
        self.agent_stats[agent_id]["last_rotation"] = datetime.now()
        
        logger.info(
            f"🔄 Agent {agent_id} rotated to proxy after keyword '{keyword}' | "
            f"Keywords: {self.agent_stats[agent_id]['keywords_completed']}"
        )
        
        return new_proxy
    
    def get_agent_stats(self, agent_id: int) -> Optional[Dict]:
        """Get statistics for an agent."""
        return self.agent_stats.get(agent_id)
    
    def get_all_stats(self) -> Dict:
        """Get statistics for all agents."""
        return {
            "total_proxies": len(self.proxies),
            "agents": self.agent_stats
        }


# Global instance
_proxy_manager: Optional[PerAgentProxyManager] = None


def init_proxy_manager(proxies_file: str = "config/proxies.txt") -> PerAgentProxyManager:
    """Initialize global proxy manager."""
    global _proxy_manager
    _proxy_manager = PerAgentProxyManager(proxies_file)
    return _proxy_manager


def get_proxy_manager() -> PerAgentProxyManager:
    """Get global proxy manager instance."""
    global _proxy_manager
    if _proxy_manager is None:
        _proxy_manager = PerAgentProxyManager()
    return _proxy_manager
