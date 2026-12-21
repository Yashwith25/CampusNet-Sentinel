from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import AuthActor, AuthenticationError, decode_access_token
from app.core.config import get_settings
from app.core.db import make_engine, make_session_factory


def get_db():
    engine = make_engine(get_settings().database_url)
    SessionLocal = make_session_factory(engine)
    with SessionLocal() as db:
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
            engine.dispose()


def get_current_actor(authorization: str | None = Header(default=None)) -> AuthActor:
    if authorization is None or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="authentication required")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return decode_access_token(token)
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def require_admin(actor: AuthActor = Depends(get_current_actor)) -> AuthActor:
    if actor.role != "it_admin":
        raise HTTPException(status_code=403, detail="IT administrator role required")
    return actor
