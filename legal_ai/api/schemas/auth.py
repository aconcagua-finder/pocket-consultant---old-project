from dataclasses import dataclass

@dataclass
class LoginRequest:
    email: str
    password: str

@dataclass
class TokenPair:
    access: str
    refresh: str