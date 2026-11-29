import logging

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from inbox_api.db import get_engine
from inbox_api.http.problems import problem

router = APIRouter()
log = logging.getLogger(__name__)


class Health(BaseModel):
    status: str
    database: str


@router.get(
    "/healthz",
    response_model=Health,
    responses={503: {"description": "The database cannot be reached"}},
)
def healthz(request: Request, response: Response) -> Health | Response:
    """Healthy only if the database answers: an API without its database is down."""
    response.headers["Cache-Control"] = "no-store"
    try:
        with get_engine().connect() as connection:
            connection.execute(text("select 1"))
    except SQLAlchemyError:
        log.exception("health check: database unreachable")
        return problem(
            request,
            503,
            "database-unreachable",
            "The database cannot be reached",
        )
    return Health(status="ok", database="ok")
