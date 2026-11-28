from pydantic import BaseModel, EmailStr, Field

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    name: str = Field(min_length=1, max_length=120)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class GoogleIn(BaseModel):
    credential: str

class ChatIn(BaseModel):
    message: str = Field(default="", max_length=12000)
    image_data_url: str | None = None

class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str
    is_admin: bool
    class Config:
        from_attributes = True
