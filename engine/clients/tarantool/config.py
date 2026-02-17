import os

TARANTOOL_HOST = os.getenv("TARANTOOL_HOST", "localhost")
TARANTOOL_PORT = int(os.getenv("TARANTOOL_PORT", "3301"))
TARANTOOL_USER = os.getenv("TARANTOOL_USER", "guest")
TARANTOOL_PASSWORD = os.getenv("TARANTOOL_PASSWORD", "")
TARANTOOL_SPACE_NAME = os.getenv("TARANTOOL_SPACE_NAME", "benchmark_vectors")
