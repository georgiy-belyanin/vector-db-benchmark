import tarantool

from benchmark.dataset import Dataset
from engine.base_client.configure import BaseConfigurator
from engine.base_client.distances import Distance
from engine.clients.tarantool.config import (
    TARANTOOL_HOST,
    TARANTOOL_PASSWORD,
    TARANTOOL_PORT,
    TARANTOOL_SPACE_NAME,
    TARANTOOL_USER,
)


class TarantoolConfigurator(BaseConfigurator):
    SPARSE_VECTOR_SUPPORT = False
    DISTANCE_MAPPING = {
        Distance.L2: "l2",
        Distance.COSINE: "cosine",
        Distance.DOT: "dot",
    }

    def __init__(self, host, collection_params: dict, connection_params: dict):
        super().__init__(host, collection_params, connection_params)

        # Parse host if provided, otherwise use config defaults
        if host and ":" in host:
            host_parts = host.split(":")
            self.tarantool_host = host_parts[0]
            self.tarantool_port = int(host_parts[1])
        else:
            self.tarantool_host = TARANTOOL_HOST
            self.tarantool_port = TARANTOOL_PORT

        self.client = tarantool.Connection(
            host=self.tarantool_host,
            port=self.tarantool_port,
            user=connection_params.get("user", TARANTOOL_USER),
            password=connection_params.get("password", TARANTOOL_PASSWORD),
        )

    def clean(self):
        """Drop the space if it exists"""
        lua_code = f"""
        if box.space['{TARANTOOL_SPACE_NAME}'] then
            box.space['{TARANTOOL_SPACE_NAME}']:drop()
        end
        return true
        """
        self.client.eval(lua_code)

    def recreate(self, dataset: Dataset, collection_params):
        """Create space and indices for the dataset"""
        dimension = dataset.config.vector_size
        distance_type = self.DISTANCE_MAPPING.get(
            dataset.config.distance, "l2"
        )

        # Create space with proper format
        lua_code = f"""
        local space_name = '{TARANTOOL_SPACE_NAME}'
        local dimension = {dimension}
        local distance_type = '{distance_type}'
        
        -- Drop if exists
        if box.space[space_name] then
            box.space[space_name]:drop()
        end
        
        -- Create space
        local space = box.schema.create_space(space_name, {{
            if_not_exists = true
        }})
        
        -- Set format
        space:format({{
            {{ type = 'unsigned', name = 'id' }},
            {{ type = 'array', name = 'vector' }},
            {{ type = 'map', name = 'metadata', is_nullable = true }}
        }})
        
        -- Create primary index
        space:create_index('primary', {{
            if_not_exists = true,
            type = 'TREE',
            parts = {{'id'}}
        }})
        
        -- Create vector index
        local index_params = {{
            if_not_exists = true,
            type = 'VECTOR',
            unique = false,
            parts = {{'vector'}},
            dimension = dimension,
        }}
        
        -- Add distance if supported
        if distance_type then
            index_params.distance = distance_type
        end
        
        space:create_index('vector_index', index_params)
        
        return true
        """

        self.client.eval(lua_code)

        # Create payload indices if specified
        payload_index_params = collection_params.get("payload_index_params", {})
        for field_name, field_config in payload_index_params.items():
            self._create_payload_index(field_name, field_config)

    def _create_payload_index(self, field_name: str, field_config: dict):
        """Create index on metadata fields"""
        lua_code = f"""
        local space = box.space['{TARANTOOL_SPACE_NAME}']
        local field_name = '{field_name}'
        local index_name = 'idx_' .. field_name
        
        -- Create index on metadata field
        space:create_index(index_name, {{
            if_not_exists = true,
            type = 'TREE',
            parts = {{'metadata.' .. field_name}},
            unique = false
        }})
        
        return true
        """
        self.client.eval(lua_code)

    def delete_client(self):
        if self.client:
            self.client.close()
