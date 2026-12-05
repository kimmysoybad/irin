import os

import pytest
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from irin.tasks import TaskStore

TEST_DB = "irin_test"


@pytest.fixture
def store():
    """A TaskStore on a throwaway database, dropped before and after each test."""
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    client = MongoClient(uri, serverSelectionTimeoutMS=2000)
    try:
        client.admin.command("ping")
    except PyMongoError:
        pytest.skip(f"MongoDB not reachable at {uri}")
    client.drop_database(TEST_DB)
    yield TaskStore(client[TEST_DB])
    client.drop_database(TEST_DB)
