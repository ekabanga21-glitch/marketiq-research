from tests.test_phase1 import tdb  # noqa: F401


def pytest_sessionfinish(session, exitstatus):
    """Controller only (after all workers): drop throwaway pytest databases so leftover WiredTiger files do not exhaust mongod's file limit."""
    import os
    if os.environ.get("PYTEST_XDIST_WORKER"):
        return
    from pymongo import MongoClient
    from marketiq.core.config import DB_NAME, MONGO_URL
    c = MongoClient(MONGO_URL)
    for name in c.list_database_names():
        if name.startswith(("marketiq_pytest_", f"{DB_NAME}_pytest_")):
            c.drop_database(name)
    c.close()
