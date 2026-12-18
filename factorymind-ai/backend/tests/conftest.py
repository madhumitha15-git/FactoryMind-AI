import os
import tempfile
from pathlib import Path

import fakeredis
import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.redis_client import redis_manager
from app.db import session as db_session_module
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.rag.retrieval.bm25_store import bm25_store
from app.rag.retrieval.embeddings import embedding_provider
from app.rag.retrieval.qdrant_store import qdrant_store

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent


@pytest.fixture(scope="session")
def test_db_engine():
    test_url = os.environ.get("TEST_DATABASE_URL")
    if test_url:
        engine = create_engine(test_url, pool_pre_ping=True)
    else:
        tmp_dir = tempfile.mkdtemp(prefix="fm_test_db_")
        db_file = Path(tmp_dir) / "test.db"
        engine = create_engine(
            f"sqlite:///{db_file.as_posix()}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def reset_test_dependencies(tmp_path, test_db_engine, monkeypatch):
    # Isolated data dir & ML models dir pointing to real trained artifacts
    test_data = tmp_path / "data"
    (test_data / "uploads" / "knowledge").mkdir(parents=True, exist_ok=True)
    (test_data / "vector_store").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "DATA_DIR", test_data)
    monkeypatch.setattr(settings, "ML_MODELS_DIR", PROJECT_ROOT / "ml" / "models")

    # Isolated Redis (fakeredis)
    fake_redis = fakeredis.FakeStrictRedis(decode_responses=True)
    redis_manager.set_client(fake_redis)

    # Isolated Qdrant in-memory + BM25 index file
    qdrant_store.set_client(QdrantClient(":memory:"))
    bm25_store.index_path = test_data / "vector_store" / "bm25_chunks.json"
    bm25_store._chunks = []
    bm25_store._bm25 = None
    bm25_store._loaded = True

    # Ensure deterministic fast embeddings in offline sandbox tests
    embedding_provider._use_fallback = True

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_db_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestingSessionLocal)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
