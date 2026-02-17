from typing import List, Tuple

import tarantool

from dataset_reader.base_reader import Query
from engine.base_client.search import BaseSearcher
from engine.clients.tarantool.config import (
    TARANTOOL_HOST,
    TARANTOOL_PASSWORD,
    TARANTOOL_PORT,
    TARANTOOL_SPACE_NAME,
    TARANTOOL_USER,
)
from engine.clients.tarantool.parser import TarantoolConditionParser


class TarantoolSearcher(BaseSearcher):
    search_params = {}
    client: tarantool.Connection = None
    parser = TarantoolConditionParser()

    @classmethod
    def init_client(cls, host, distance, connection_params: dict, search_params: dict):
        # Parse host if provided
        if host and ":" in host:
            host_parts = host.split(":")
            tarantool_host = host_parts[0]
            tarantool_port = int(host_parts[1])
        else:
            tarantool_host = TARANTOOL_HOST
            tarantool_port = TARANTOOL_PORT

        cls.client = tarantool.Connection(
            host=tarantool_host,
            port=tarantool_port,
            user=connection_params.get("user", TARANTOOL_USER),
            password=connection_params.get("password", TARANTOOL_PASSWORD),
        )
        cls.search_params = search_params

    @classmethod
    def search_one(cls, query: Query, top: int) -> List[Tuple[int, float]]:
        """
        Search for nearest neighbors using Tarantool's vector index.
        
        Tarantool's vector index select returns tuples in format:
        (id, vector, metadata)
        
        We need to return list of (id, score) tuples.
        """
        # Convert query vector to list if needed
        query_vector = query.vector
        if hasattr(query_vector, "tolist"):
            query_vector = query_vector.tolist()

        # Build filter condition if present
        filter_code = cls.parser.parse(query.meta_conditions)

        # Build Lua code for search
        if filter_code:
            assert false
        else:
            # Search without filtering - simpler and faster
            lua_code = f"""
            local space = box.space['{TARANTOOL_SPACE_NAME}']
            local vector = {{...}}
            local top = {top}
            
            -- Get nearest neighbors from vector index
            local results = space.index.vector_index:select({{vector}})
            
            -- Calculate distances and format output
            local output = {{}}
            for i = 1, math.min(top, #results) do
                local tuple = results[i]
                -- Calculate distance (L2)
                local dist = 0
                for j = 1, #vector do
                    local diff = tuple[2][j] - vector[j]
                    dist = dist + diff * diff
                end
                dist = math.sqrt(dist)
                
                table.insert(output, {{tuple[1], dist}})
            end
            
            return output
            """
            results = cls.client.eval(lua_code, query_vector)

        # Parse results
        # Tarantool eval returns a list with one element containing the result
        if results and len(results) > 0:
            result_list = results[0]
            # Convert to list of tuples
            return [(int(item[0]), float(item[1])) for item in result_list]
        
        return []

    @classmethod
    def delete_client(cls):
        if cls.client is not None:
            cls.client.close()
            cls.client = None
