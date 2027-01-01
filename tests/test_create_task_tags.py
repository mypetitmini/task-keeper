from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Tag
from app.services import task_service


def test_duplicate_new_tags(client):
    res = client.post("/tasks", json={"title": "t", "tags": ["new", "new"]})

    assert res.status_code == 201
    assert [t["name"] for t in res.json()["tags"]] == ["new"]


def test_duplicate_existing_tags(client):
    client.post("/tasks", json={"title": "t", "tags": ["old"]})

    res = client.post("/tasks", json={"title": "t", "tags": ["old", "old"]})

    assert res.status_code == 201
    assert [t["name"] for t in res.json()["tags"]] == ["old"]


def test_concurrent_requests_share_new_tag(tmp_path):
    # 메모리 DB는 연결 하나를 공유하므로, 동시성 확인에는 파일 DB를 씁니다.
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    workers, rounds = 8, 30

    def create(name, barrier):
        with Session() as db:
            barrier.wait()
            return task_service.create_task(db, "t", [name]).tags[0].id

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for i in range(rounds):
                barrier = Barrier(workers)
                futures = [
                    pool.submit(create, f"tag-{i}", barrier) for _ in range(workers)
                ]
                assert len({f.result() for f in futures}) == 1

        with Session() as db:
            assert db.query(Tag).count() == rounds
    finally:
        engine.dispose()
