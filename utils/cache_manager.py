"""Caching utilities for query results and schema information."""
import json
import time
import hashlib
import pickle
import logging
from typing import Any, Optional, Dict, Union
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

@dataclass
class CacheEntry:
    """Cache entry with metadata."""
    value: Any
    created_at: float
    ttl: int
    hits: int = 0
    
    def is_expired(self) -> bool:
        """Check if cache entry is expired."""
        if self.ttl <= 0:  # Never expires
            return False
        return time.time() - self.created_at > self.ttl
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'value': self.value,
            'created_at': self.created_at,
            'ttl': self.ttl,
            'hits': self.hits
        }

class CacheManager(ABC):
    """Abstract cache manager interface."""
    
    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        pass
    
    @abstractmethod
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        """Set value in cache."""
        pass
    
    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """Clear all cache entries."""
        pass
    
    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        pass
    
    def close(self) -> None:
        """Close cache connections (optional)."""
        pass

class MemoryCache(CacheManager):
    """In-memory cache implementation."""
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 3600):
        """Initialize memory cache.
        
        Args:
            max_size: Maximum number of cache entries
            default_ttl: Default TTL in seconds
        """
        self.cache: Dict[str, CacheEntry] = {}
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.stats = {
            'hits': 0,
            'misses': 0,
            'sets': 0,
            'deletes': 0,
            'evictions': 0
        }
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from memory cache."""
        if key not in self.cache:
            self.stats['misses'] += 1
            return None
        
        entry = self.cache[key]
        
        # Check if expired
        if entry.is_expired():
            del self.cache[key]
            self.stats['misses'] += 1
            return None
        
        # Update stats
        entry.hits += 1
        self.stats['hits'] += 1
        
        return entry.value
    
    def set(self, key: str, value: Any, ttl: int = None) -> None:
        """Set value in memory cache."""
        if ttl is None:
            ttl = self.default_ttl
        
        # Check if we need to evict entries
        if len(self.cache) >= self.max_size and key not in self.cache:
            self._evict_lru()
        
        # Store entry
        self.cache[key] = CacheEntry(
            value=value,
            created_at=time.time(),
            ttl=ttl,
            hits=0
        )
        
        self.stats['sets'] += 1
    
    def delete(self, key: str) -> bool:
        """Delete key from memory cache."""
        if key in self.cache:
            del self.cache[key]
            self.stats['deletes'] += 1
            return True
        return False
    
    def clear(self) -> None:
        """Clear all cache entries."""
        count = len(self.cache)
        self.cache.clear()
        self.stats['deletes'] += count
    
    def exists(self, key: str) -> bool:
        """Check if key exists and is not expired."""
        if key not in self.cache:
            return False
        
        entry = self.cache[key]
        if entry.is_expired():
            del self.cache[key]
            return False
        
        return True
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        # Clean up expired entries first
        self._cleanup_expired()
        
        return {
            **self.stats,
            'size': len(self.cache),
            'max_size': self.max_size,
            'hit_rate': self.stats['hits'] / (self.stats['hits'] + self.stats['misses']) if (self.stats['hits'] + self.stats['misses']) > 0 else 0.0
        }
    
    def _evict_lru(self) -> None:
        """Evict least recently used entry."""
        if not self.cache:
            return
        
        # Find entry with oldest access time (least hits)
        lru_key = min(self.cache.keys(), 
                     key=lambda k: (self.cache[k].hits, self.cache[k].created_at))
        
        del self.cache[lru_key]
        self.stats['evictions'] += 1
    
    def _cleanup_expired(self) -> None:
        """Remove expired entries."""
        expired_keys = [
            key for key, entry in self.cache.items()
            if entry.is_expired()
        ]
        
        for key in expired_keys:
            del self.cache[key]

class RedisCache(CacheManager):
    """Redis-based cache implementation."""
    
    def __init__(self, 
                 redis_url: str = "redis://localhost:6379/0",
                 key_prefix: str = "dbagent:",
                 default_ttl: int = 3600):
        """Initialize Redis cache.
        
        Args:
            redis_url: Redis connection URL
            key_prefix: Prefix for all cache keys
            default_ttl: Default TTL in seconds
        """
        self.redis_url = redis_url
        self.key_prefix = key_prefix
        self.default_ttl = default_ttl
        self._redis = None
        
        try:
            import redis
            self._redis = redis.from_url(redis_url, decode_responses=False)
            # Test connection
            self._redis.ping()
            logger.info("Redis cache initialized successfully")
        except ImportError:
            raise ImportError("redis package is required. Install with: pip install redis")
        except Exception as e:
            logger.error(f"Failed to initialize Redis cache: {e}")
            raise
    
    def _make_key(self, key: str) -> str:
        """Create prefixed cache key."""
        return f"{self.key_prefix}{key}"
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from Redis cache."""
        try:
            redis_key = self._make_key(key)
            data = self._redis.get(redis_key)
            
            if data is None:
                return None
            
            # Deserialize data
            entry_data = pickle.loads(data)
            entry = CacheEntry(**entry_data)
            
            # Check if expired (though Redis should handle TTL)
            if entry.is_expired():
                self._redis.delete(redis_key)
                return None
            
            # Update hit count
            entry.hits += 1
            self._redis.setex(
                redis_key,
                entry.ttl if entry.ttl > 0 else 86400,  # Default to 1 day if no TTL
                pickle.dumps(asdict(entry))
            )
            
            return entry.value
            
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = None) -> None:
        """Set value in Redis cache."""
        try:
            if ttl is None:
                ttl = self.default_ttl
            
            entry = CacheEntry(
                value=value,
                created_at=time.time(),
                ttl=ttl,
                hits=0
            )
            
            redis_key = self._make_key(key)
            data = pickle.dumps(asdict(entry))
            
            if ttl > 0:
                self._redis.setex(redis_key, ttl, data)
            else:
                self._redis.set(redis_key, data)
                
        except Exception as e:
            logger.error(f"Redis set error: {e}")
    
    def delete(self, key: str) -> bool:
        """Delete key from Redis cache."""
        try:
            redis_key = self._make_key(key)
            result = self._redis.delete(redis_key)
            return result > 0
        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False
    
    def clear(self) -> None:
        """Clear all cache entries with our prefix."""
        try:
            pattern = f"{self.key_prefix}*"
            keys = self._redis.keys(pattern)
            if keys:
                self._redis.delete(*keys)
        except Exception as e:
            logger.error(f"Redis clear error: {e}")
    
    def exists(self, key: str) -> bool:
        """Check if key exists in Redis cache."""
        try:
            redis_key = self._make_key(key)
            return self._redis.exists(redis_key) > 0
        except Exception as e:
            logger.error(f"Redis exists error: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get Redis cache statistics."""
        try:
            info = self._redis.info()
            pattern = f"{self.key_prefix}*"
            key_count = len(self._redis.keys(pattern))
            
            return {
                'key_count': key_count,
                'memory_used': info.get('used_memory_human', 'unknown'),
                'connected_clients': info.get('connected_clients', 0),
                'keyspace_hits': info.get('keyspace_hits', 0),
                'keyspace_misses': info.get('keyspace_misses', 0),
                'hit_rate': info.get('keyspace_hits', 0) / (info.get('keyspace_hits', 0) + info.get('keyspace_misses', 0)) if (info.get('keyspace_hits', 0) + info.get('keyspace_misses', 0)) > 0 else 0.0
            }
        except Exception as e:
            logger.error(f"Redis stats error: {e}")
            return {'error': str(e)}
    
    def close(self) -> None:
        """Close Redis connection."""
        if self._redis:
            self._redis.close()

class DiskCache(CacheManager):
    """Disk-based cache implementation for persistent caching."""
    
    def __init__(self, 
                 cache_dir: str = "./cache",
                 max_size: int = 100,
                 default_ttl: int = 3600):
        """Initialize disk cache.
        
        Args:
            cache_dir: Directory to store cache files
            max_size: Maximum number of cache files
            default_ttl: Default TTL in seconds
        """
        import os
        
        self.cache_dir = cache_dir
        self.max_size = max_size
        self.default_ttl = default_ttl
        
        # Create cache directory
        os.makedirs(cache_dir, exist_ok=True)
        logger.info(f"Disk cache initialized at {cache_dir}")
    
    def _get_cache_path(self, key: str) -> str:
        """Get file path for cache key."""
        import os
        key_hash = hashlib.md5(key.encode()).hexdigest()
        return os.path.join(self.cache_dir, f"{key_hash}.cache")
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from disk cache."""
        import os
        
        cache_path = self._get_cache_path(key)
        
        if not os.path.exists(cache_path):
            return None
        
        try:
            with open(cache_path, 'rb') as f:
                entry_data = pickle.load(f)
                entry = CacheEntry(**entry_data)
            
            # Check if expired
            if entry.is_expired():
                os.remove(cache_path)
                return None
            
            # Update access time by touching file
            os.utime(cache_path, None)
            
            return entry.value
            
        except Exception as e:
            logger.error(f"Disk cache get error: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = None) -> None:
        """Set value in disk cache."""
        import os
        
        if ttl is None:
            ttl = self.default_ttl
        
        # Check cache size and cleanup if needed
        self._cleanup_if_needed()
        
        entry = CacheEntry(
            value=value,
            created_at=time.time(),
            ttl=ttl,
            hits=0
        )
        
        cache_path = self._get_cache_path(key)
        
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump(asdict(entry), f)
        except Exception as e:
            logger.error(f"Disk cache set error: {e}")
    
    def delete(self, key: str) -> bool:
        """Delete key from disk cache."""
        import os
        
        cache_path = self._get_cache_path(key)
        
        if os.path.exists(cache_path):
            try:
                os.remove(cache_path)
                return True
            except Exception as e:
                logger.error(f"Disk cache delete error: {e}")
        
        return False
    
    def clear(self) -> None:
        """Clear all cache files."""
        import os
        import glob
        
        pattern = os.path.join(self.cache_dir, "*.cache")
        
        for cache_file in glob.glob(pattern):
            try:
                os.remove(cache_file)
            except Exception as e:
                logger.error(f"Error removing cache file {cache_file}: {e}")
    
    def exists(self, key: str) -> bool:
        """Check if key exists in disk cache."""
        import os
        
        cache_path = self._get_cache_path(key)
        return os.path.exists(cache_path)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get disk cache statistics."""
        import os
        import glob
        
        pattern = os.path.join(self.cache_dir, "*.cache")
        cache_files = glob.glob(pattern)
        
        total_size = sum(os.path.getsize(f) for f in cache_files)
        
        return {
            'file_count': len(cache_files),
            'total_size_bytes': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'cache_dir': self.cache_dir,
            'max_size': self.max_size
        }
    
    def _cleanup_if_needed(self) -> None:
        """Clean up old cache files if max size exceeded."""
        import os
        import glob
        
        pattern = os.path.join(self.cache_dir, "*.cache")
        cache_files = glob.glob(pattern)
        
        if len(cache_files) >= self.max_size:
            # Sort by access time (oldest first)
            cache_files.sort(key=lambda f: os.path.getatime(f))
            
            # Remove oldest files
            files_to_remove = len(cache_files) - self.max_size + 1
            for cache_file in cache_files[:files_to_remove]:
                try:
                    os.remove(cache_file)
                    logger.debug(f"Removed old cache file: {cache_file}")
                except Exception as e:
                    logger.error(f"Error removing cache file {cache_file}: {e}")

def create_cache_manager(cache_type: str = "memory", **kwargs) -> CacheManager:
    """Factory function to create cache manager.
    
    Args:
        cache_type: Type of cache (memory, redis, disk)
        **kwargs: Cache-specific configuration
        
    Returns:
        CacheManager instance
    """
    cache_type = cache_type.lower()
    
    if cache_type == "memory":
        return MemoryCache(**kwargs)
    elif cache_type == "redis":
        return RedisCache(**kwargs)
    elif cache_type == "disk":
        return DiskCache(**kwargs)
    else:
        raise ValueError(f"Unknown cache type: {cache_type}")