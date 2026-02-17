import time
from typing import List

import tarantool

from dataset_reader.base_reader import Record
from engine.base_client.upload import BaseUploader
from engine.clients.tarantool.config import (
    TARANTOOL_HOST,
    TARANTOOL_PASSWORD,
    TARANTOOL_PORT,
    TARANTOOL_SPACE_NAME,
    TARANTOOL_USER,
)


class TarantoolUploader(BaseUploader):
    client = None
    upload_params = {}

    @classmethod
    def init_client(cls, host, distance, connection_params, upload_params):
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
        cls.upload_params = upload_params

    @classmethod
    def upload_batch(cls, batch: List[Record]):
        """Upload a batch of records to Tarantool"""
        space = cls.client.space(TARANTOOL_SPACE_NAME)

        # Prepare batch insert
        for record in batch:
            # Convert vector to list if it's a numpy array
            vector = record.vector
            if hasattr(vector, "tolist"):
                vector = vector.tolist()

            # Prepare tuple: (id, vector, metadata)
            metadata = record.metadata if record.metadata else {}

            # Insert record
            space.insert((record.id, vector, metadata))

    @classmethod
    def post_upload(cls, _distance):
        """Wait for index building to complete"""
        # Tarantool builds indices synchronously, so no need to wait
        # But we can add a small delay to ensure everything is settled
        time.sleep(1)
        return {}

    @classmethod
    def delete_client(cls):
        if cls.client is not None:
            cls.client.close()
            cls.client = None
