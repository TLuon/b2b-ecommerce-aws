"""RBAC roles, demo role switcher accounts, and FastAPI auth dependencies."""

from __future__ import annotations

import base64
import json
from enum import Enum
from typing import Callable

from fastapi import Depends, Header
from pydantic import BaseModel

from backend.common.config import get_settings
from backend.common.errors import CompanyNotVerifiedError, ForbiddenError, UnauthorizedError


class Role(str, Enum):
    REQUESTER = "REQUESTER"
    APPROVER = "APPROVER"
    ACCOUNTANT = "ACCOUNTANT"
    COMP_ADMIN = "COMP_ADMIN"
    SHOP_OWNER = "SHOP_OWNER"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


class CurrentUser(BaseModel):
    user_id: str
    company_id: str
    role: Role
    shop_id: str | None = None
    shop_status: str | None = None
    kyb_status: str = "VERIFIED"
    auto_approve_limit: int | None = None
    display_name: str = ""
    company_name: str = ""
    email: str = ""


# Exact 10 accounts from v.docs/plan/07-seed-data.md section 4
DEMO_USERS: dict[str, CurrentUser] = {
    "u-sv-req": CurrentUser(
        user_id="u-sv-req",
        company_id="COMP-001",
        role=Role.REQUESTER,
        kyb_status="VERIFIED",
        auto_approve_limit=5_000_000,
        display_name="Nguyễn Minh (Sao Việt - Requester)",
        company_name="Công ty TNHH Phần mềm Sao Việt",
    ),
    "u-sv-appr": CurrentUser(
        user_id="u-sv-appr",
        company_id="COMP-001",
        role=Role.APPROVER,
        kyb_status="VERIFIED",
        auto_approve_limit=None,
        display_name="Trần Lan (Sao Việt - Approver)",
        company_name="Công ty TNHH Phần mềm Sao Việt",
    ),
    "u-sv-acc": CurrentUser(
        user_id="u-sv-acc",
        company_id="COMP-001",
        role=Role.ACCOUNTANT,
        kyb_status="VERIFIED",
        auto_approve_limit=0,
        display_name="Lê Hằng (Sao Việt - Kế toán)",
        company_name="Công ty TNHH Phần mềm Sao Việt",
    ),
    "u-sv-admin": CurrentUser(
        user_id="u-sv-admin",
        company_id="COMP-001",
        role=Role.COMP_ADMIN,
        kyb_status="VERIFIED",
        auto_approve_limit=None,
        display_name="Phạm Hùng (Sao Việt - Admin DN)",
        company_name="Công ty TNHH Phần mềm Sao Việt",
    ),
    "u-bm-req": CurrentUser(
        user_id="u-bm-req",
        company_id="COMP-002",
        role=Role.REQUESTER,
        kyb_status="VERIFIED",
        auto_approve_limit=20_000_000,
        display_name="Đỗ Quang (Xây dựng Bình Minh - Requester)",
        company_name="Công ty CP Xây dựng Bình Minh",
    ),
    "u-tp-admin": CurrentUser(
        user_id="u-tp-admin",
        company_id="COMP-003",
        role=Role.COMP_ADMIN,
        kyb_status="PENDING_KYB",
        auto_approve_limit=0,
        display_name="Vũ Sơn (Tân Phát - Chưa duyệt KYB)",
        company_name="Công ty Thương mại Tân Phát",
    ),
    "u-ap-owner": CurrentUser(
        user_id="u-ap-owner",
        company_id="PLATFORM",
        role=Role.SHOP_OWNER,
        shop_id="SHOP-ANPHAT",
        kyb_status="VERIFIED",
        display_name="Chủ shop An Phát",
        company_name="An Phát Paper & Stationery",
    ),
    "u-ml-owner": CurrentUser(
        user_id="u-ml-owner",
        company_id="PLATFORM",
        role=Role.SHOP_OWNER,
        shop_id="SHOP-MINHLONG",
        kyb_status="VERIFIED",
        display_name="Chủ shop Minh Long",
        company_name="Minh Long Printing Supplies",
    ),
    "u-hg-owner": CurrentUser(
        user_id="u-hg-owner",
        company_id="PLATFORM",
        role=Role.SHOP_OWNER,
        shop_id="SHOP-HOANGGIA",
        kyb_status="VERIFIED",
        display_name="Chủ shop Hoàng Gia",
        company_name="Hoàng Gia Office & Safety",
    ),
    "u-platform": CurrentUser(
        user_id="u-platform",
        company_id="PLATFORM",
        role=Role.PLATFORM_ADMIN,
        kyb_status="VERIFIED",
        display_name="Quản trị Sàn OfficeHub",
        company_name="Sàn OfficeHub B2B",
    ),
}


def _decode_jwt_payload_unverified(token: str) -> dict:
    """Decode JWT payload segment (signature already verified by API Gateway JWT Authorizer in AWS)."""
    parts = token.split(".")
    if len(parts) != 3:
        raise UnauthorizedError("Malformed Bearer token")
    padded = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("utf-8"))
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise UnauthorizedError("Unable to decode JWT claims") from exc


def _resolve_from_hs256_claims(claims: dict) -> CurrentUser:
    """Build live CurrentUser from verified HS256 JWT claims + unified DB."""
    from backend.database.client import get_db

    user_id = str(claims.get("sub") or "")
    company_id = str(claims.get("company_id") or "")
    role_raw = str(claims.get("role") or "REQUESTER")
    try:
        role = Role(role_raw)
    except ValueError as exc:
        raise ForbiddenError(f"Unsupported role '{role_raw}'") from exc

    shop_id = claims.get("shop_id")
    email = str(claims.get("email") or "")
    display_name = str(claims.get("name") or email or user_id)
    auto_approve_limit = claims.get("auto_approve_limit")
    kyb_status = "VERIFIED"
    company_name = ""
    shop_status: str | None = None

    try:
        db = get_db()
        if company_id and user_id:
            user_rec = db.get_item("B2B_Users", f"COMP#{company_id}", f"USER#{user_id}")
            if user_rec:
                display_name = str(user_rec.get("full_name") or display_name)
                email = str(user_rec.get("email") or email)
                shop_id = user_rec.get("shop_id", shop_id)
                auto_approve_limit = user_rec.get("auto_approve_limit", auto_approve_limit)
                if user_rec.get("role"):
                    role = Role(str(user_rec["role"]))
        if company_id and company_id != "PLATFORM":
            comp_rec = db.get_item("B2B_Companies", f"COMP#{company_id}", "PROFILE")
            if comp_rec:
                kyb_status = str(comp_rec.get("kyb_status") or kyb_status)
                company_name = str(comp_rec.get("company_name") or comp_rec.get("name") or "")
        elif company_id == "PLATFORM":
            company_name = "Sàn OfficeHub B2B"
        if shop_id:
            shop_rec = db.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
            if shop_rec:
                shop_status = str(shop_rec.get("status") or "ACTIVE")
                if not company_name or company_id == "PLATFORM":
                    company_name = str(shop_rec.get("shop_name") or shop_rec.get("name") or company_name)
    except Exception:
        pass

    return CurrentUser(
        user_id=user_id,
        company_id=company_id,
        role=role,
        shop_id=shop_id,
        shop_status=shop_status,
        kyb_status=kyb_status,
        auto_approve_limit=auto_approve_limit,
        display_name=display_name,
        company_name=company_name,
        email=email,
    )


def resolve_user_from_headers(
    authorization: str | None = None,
    x_demo_user: str | None = None,
) -> CurrentUser:
    """Resolve CurrentUser: prioritizes Authorization Bearer JWT, falls back to X-Demo-User in DEMO_MODE."""
    settings = get_settings()

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        from backend.common.security import decode_access_token

        try:
            claims = decode_access_token(token)
            return _resolve_from_hs256_claims(claims)
        except UnauthorizedError:
            if settings.demo_mode:
                raise
            # In AWS mode, fall back to API Gateway pre-verified Cognito JWT claims
            claims = _decode_jwt_payload_unverified(token)
            groups = claims.get("cognito:groups") or []
            role_raw = groups[0] if isinstance(groups, list) and groups else claims.get("custom:role", "REQUESTER")
            try:
                role = Role(role_raw)
            except ValueError as exc:
                raise ForbiddenError(f"Unsupported role '{role_raw}'") from exc
            return CurrentUser(
                user_id=str(claims.get("sub") or claims.get("username") or ""),
                company_id=str(claims.get("custom:company_id") or ""),
                role=role,
                shop_id=claims.get("custom:shop_id"),
                kyb_status=str(claims.get("custom:kyb_status") or "VERIFIED"),
                display_name=str(claims.get("name") or claims.get("email") or ""),
                email=str(claims.get("email") or ""),
            )

    if settings.demo_mode:
        user_key = (x_demo_user or "u-sv-req").strip()
        if user_key not in DEMO_USERS:
            raise UnauthorizedError(
                f"Unknown demo user '{user_key}'",
                details={"validDemoUsers": list(DEMO_USERS.keys())},
            )
        user = DEMO_USERS[user_key].model_copy(deep=True)
        # Sync live KYB status from B2B_Companies so Admin KYB approvals take effect immediately
        if user.company_id and user.company_id != "PLATFORM":
            try:
                from backend.database.client import get_db

                company_rec = get_db().get_item("B2B_Companies", f"COMP#{user.company_id}", "PROFILE")
                if company_rec and company_rec.get("kyb_status"):
                    user.kyb_status = str(company_rec["kyb_status"])
            except Exception:
                pass
        return user

    raise UnauthorizedError("Missing Authorization Bearer token")


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_demo_user: str | None = Header(default=None, alias="X-Demo-User"),
) -> CurrentUser:
    """FastAPI dependency returning the authenticated / active demo user."""
    return resolve_user_from_headers(authorization=authorization, x_demo_user=x_demo_user)


def require_roles(*allowed_roles: Role) -> Callable[..., CurrentUser]:
    """FastAPI dependency factory enforcing RBAC roles."""

    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            raise ForbiddenError(
                f"Role '{user.role.value}' is not permitted for this action",
                details={"requiredRoles": [r.value for r in allowed_roles]},
            )
        return user

    return _checker


def require_verified_kyb(user: CurrentUser) -> None:
    """Enforce FR-02 / TC-03: block unverified companies from checkout and tendering."""
    if user.kyb_status != "VERIFIED":
        raise CompanyNotVerifiedError(
            f"Company '{user.company_id}' has KYB status '{user.kyb_status}'",
            details={"companyId": user.company_id, "kybStatus": user.kyb_status},
        )
