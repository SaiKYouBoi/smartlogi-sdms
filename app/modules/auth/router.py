from fastapi import APIRouter

from app.core.schemas import ErrorResponse
from app.modules.auth.dependencies import AuthServiceDep, CurrentUserDep
from app.modules.auth.schemas import LoginRequest, MeRead, RegisterRequest, TokenRead, UserRead


router = APIRouter(prefix="/auth", tags=["Authentication"], responses={
    code: {"model": ErrorResponse} for code in (401, 409, 422, 500)
})


@router.post("/register", response_model=UserRead, status_code=201)
def register(data: RegisterRequest, service: AuthServiceDep) -> UserRead:
    return service.register(data)


@router.post("/login", response_model=TokenRead)
def login(data: LoginRequest, service: AuthServiceDep) -> TokenRead:
    return service.login(data)


@router.get("/me", response_model=MeRead)
def me(user: CurrentUserDep, service: AuthServiceDep) -> MeRead:
    return service.me(user)