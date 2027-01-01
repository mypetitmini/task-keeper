from sqlalchemy import event


def test_create_and_list(client):
    res = client.post("/tasks", json={"title": "테스트 할 일", "tags": ["개인", "긴급"]})
    assert res.status_code == 201
    body = res.json()
    assert body["title"] == "테스트 할 일"
    assert {t["name"] for t in body["tags"]} == {"개인", "긴급"}

    res = client.get("/tasks")
    assert res.status_code == 200
    tasks = res.json()
    assert len(tasks) == 1
    assert tasks[0]["tags"]


def test_list_tasks_query_count(client, db_session):
    for i in range(10):
        client.post("/tasks", json={"title": f"할 일 {i}", "tags": [f"태그 {i}"]})
    # 세션에 남은 객체를 비워야 태그 조회 쿼리가 실제로 실행됩니다.
    db_session.expire_all()

    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        res = client.get("/tasks")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert res.status_code == 200
    assert len(res.json()) == 10
    assert all(task["tags"] for task in res.json())
    # 할 일 목록 1번 + 태그 1번
    assert len(statements) == 2
