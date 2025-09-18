from cachetools import TTLCache

# Holds up to 10 000 keys, each expires after 10 seconds
skip_cache = TTLCache(maxsize=10_000, ttl=10)
