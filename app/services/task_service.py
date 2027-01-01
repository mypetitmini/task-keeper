from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.models import Tag, Task


def list_tasks(db: Session) -> list[Task]:
    # 버그: 태그를 즉시 로딩하지 않습니다.
    # 응답을 직렬화할 때 각 할 일의 task.tags에 접근하면 태그 조회 쿼리가
    # 할 일 개수만큼 추가로 실행됩니다(N+1). 할 일이 늘수록 GET /tasks 가 느려집니다.
    #
    # 수정 방향:
    #   from sqlalchemy.orm import selectinload
    #   tasks = db.query(Task).options(selectinload(Task.tags)).all()
    tasks = db.query(Task).all()
    return tasks


def get_task(db: Session, task_id: int) -> Task | None:
    return db.query(Task).filter(Task.id == task_id).first()


def _get_or_create_tags(db: Session, tag_names: list[str]) -> list[Tag]:
    names = list(dict.fromkeys(tag_names))  # 입력 순서를 유지하며 중복 제거
    if not names:
        return []

    # 조회 후 생성하면 동시 요청끼리 충돌하므로, 먼저 삽입하고 이미 있는 이름은 무시합니다.
    db.execute(
        insert(Tag)
        .values([{"name": name} for name in names])
        .on_conflict_do_nothing(index_elements=[Tag.name])
    )
    tags = {tag.name: tag for tag in db.query(Tag).filter(Tag.name.in_(names))}
    return [tags[name] for name in names]


def create_task(db: Session, title: str, tag_names: list[str]) -> Task:
    task = Task(title=title, tags=_get_or_create_tags(db, tag_names))
    db.add(task)
    db.commit()
    db.refresh(task)
    return task
