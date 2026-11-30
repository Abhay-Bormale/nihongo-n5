import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.curriculum.concepts import ErrorCategory
from backend.app.db.models import Account, Learner, LearnerCategoryRating, LoginSession
from backend.app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["accounts"])
COOKIE = "nihongo_session"
SESSION_AGE = timedelta(days=7)
SECURE_COOKIE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class Registration(Credentials):
    display_name: str = Field(min_length=1, max_length=60)

    @field_validator("display_name", mode="before")
    @classmethod
    def strip_name(cls, value):
        return value.strip() if isinstance(value, str) else value


def password_digest(password: str, salt: str) -> str:
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=3, maxmem=64 * 1024**2)
    return digest.hex()


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def find_session(db: Session, token: str | None) -> LoginSession | None:
    if not token or len(token) != 43:
        return None
    return db.get(LoginSession, hashlib.sha256(token.encode()).hexdigest())


def current_account(
    token: str | None = Cookie(default=None, alias=COOKIE),
    db: Session = Depends(get_db),
) -> Account:
    session = find_session(db, token)
    if not session or session.expires_at <= utc_now():
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    account = db.get(Account, session.learner_id)
    if account is None:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return account


def current_learner_id(account: Account = Depends(current_account)) -> int:
    return account.learner_id


def account_details(account: Account) -> dict:
    return {"username": account.username, "display_name": account.display_name}


def start_session(db: Session, response: Response, account: Account, previous_token: str | None) -> dict:
    old_session = find_session(db, previous_token)
    if old_session:
        db.delete(old_session)
    db.query(LoginSession).filter(LoginSession.expires_at <= utc_now()).delete()
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        learner_id=account.learner_id,
        expires_at=utc_now() + SESSION_AGE,
    ))
    details = account_details(account)
    db.commit()
    response.set_cookie(COOKIE, token, max_age=int(SESSION_AGE.total_seconds()), httponly=True,
                        secure=SECURE_COOKIE, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return details


@router.post("/register", status_code=201)
def register(
    form: Registration,
    response: Response,
    token: str | None = Cookie(default=None, alias=COOKIE),
    db: Session = Depends(get_db),
):
    salt = secrets.token_hex(16)
    digest = password_digest(form.password, salt)
    learner = Learner()
    db.add(learner)
    db.flush()
    account = Account(learner_id=learner.id, username=form.username,
                      display_name=form.display_name, password_hash=f"{salt}:{digest}")
    db.add(account)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That username is already taken.") from None
    db.add_all(
        LearnerCategoryRating(learner_id=learner.id, category=category.value)
        for category in ErrorCategory
    )
    return start_session(db, response, account, token)


@router.post("/login")
def login(
    form: Credentials,
    response: Response,
    token: str | None = Cookie(default=None, alias=COOKIE),
    db: Session = Depends(get_db),
):
    account = db.query(Account).filter_by(username=form.username).one_or_none()
    salt, expected = account.password_hash.split(":") if account else ("00" * 16, "00" * 64)
    valid = secrets.compare_digest(password_digest(form.password, salt), expected)
    if not account or not valid:
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    return start_session(db, response, account, token)


@router.get("/me")
def me(response: Response, account: Account = Depends(current_account)):
    response.headers["Cache-Control"] = "no-store"
    return account_details(account)


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    token: str | None = Cookie(default=None, alias=COOKIE),
    db: Session = Depends(get_db),
):
    session = find_session(db, token)
    if session:
        db.delete(session)
        db.commit()
    response.delete_cookie(COOKIE, httponly=True, secure=SECURE_COOKIE, samesite="strict")
