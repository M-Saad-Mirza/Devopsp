from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Login(Input):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=128)
    # Password whitespace is significant; do not silently alter credentials.
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)


class PasswordChange(Input):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class UserCreate(Input):
    username: str = Field(min_length=3, max_length=80, pattern=r'^[A-Za-z0-9][A-Za-z0-9_.@-]*$')
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    role: Literal['admin', 'pm', 'employee']
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)


class UserUpdate(Input):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    is_active: bool | None = None
    role: Literal['admin', 'pm', 'employee'] | None = None
    password: str | None = Field(default=None, min_length=10, max_length=128)
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)


class ProjectCreate(Input):
    code: str = Field(min_length=2, max_length=50, pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]*$')
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default='', max_length=5000)


class ProjectUpdate(Input):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: Literal['active', 'archived'] | None = None


class MemberCreate(Input):
    user_id: int = Field(gt=0)


class RequestReview(Input):
    decision: Literal['approve', 'reject']
    note: str = Field(default='', max_length=1000)


class MeetingItem(Input):
    kind: Literal['decision', 'task', 'risk']
    text: str = Field(min_length=1, max_length=4000)
    owner: str = Field(default='', max_length=120)
    due_date: str = Field(default='', max_length=50)


class MeetingUpdate(Input):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    transcript: str | None = Field(default=None, max_length=3000000)
    items: list[MeetingItem] | None = Field(default=None, max_length=500)


class ChatCreate(Input):
    title: str = Field(default='New conversation', min_length=1, max_length=200)


class MessageCreate(Input):
    content: str = Field(min_length=1, max_length=6000)


class SummaryGenerate(Input):
    title: str = Field(min_length=2, max_length=200)


class SummaryCreate(SummaryGenerate):
    content: str = Field(min_length=1, max_length=100000)


class SummaryUpdate(Input):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=100000)
    status: Literal['draft', 'published'] | None = None
