from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, inspect, text
from sqlmodel import Session, SQLModel, create_engine

from app.settings import ApiSettings


def make_engine(settings: ApiSettings) -> Engine:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{settings.db_path}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    ensure_columns(engine)
    with engine.begin() as con:  # background AI passes die with the process: don't leave them "running"
        con.execute(text("UPDATE inspection SET video_ai = 'error', video_ai_note = :note WHERE video_ai = 'running'"),
                    {"note": "el servidor se reinició mientras la IA trabajaba: vuelve a subir el vídeo"})
    return engine


def ensure_columns(engine: Engine) -> None:
    """create_all never alters existing tables: add columns introduced later (nullable) to old DB files."""
    insp = inspect(engine)
    with engine.begin() as con:
        for table in SQLModel.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have and col.nullable:
                    con.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" '
                                     f"{col.type.compile(engine.dialect)}"))


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as s:
        yield s
