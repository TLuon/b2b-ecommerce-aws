"""Real Authentication & Registration REST API (Phase B1.2 - B1).

Endpoints:
- POST /api/v1/auth/login
- POST /api/v1/auth/register        (New B2B Buyer Company + Admin User + Wallet 0đ + Address/VAT)
- POST /api/v1/auth/register-shop   (New Shop PENDING_APPROVAL + Shop Owner User)
- GET  /api/v1/auth/me              (Live profile, KYB/Shop status, wallet & credit snapshot)
- POST /api/v1/auth/change-password
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, get_current_user
from backend.common.config import get_settings
from backend.common.errors import AppError, UnauthorizedError, ValidationError
from backend.common.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from backend.database.client import get_db

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=1)


class RegisterBuyerRequest(BaseModel):
    fullName: str = Field(min_length=2)
    email: str = Field(min_length=3)
    password: str = Field(min_length=6)
    companyName: str = Field(min_length=2)
    taxCode: str = Field(min_length=5)
    address: str = ""
    phone: str = ""
    licenseUrl: str | None = None


class RegisterShopRequest(BaseModel):
    shopName: str = Field(min_length=2)
    ownerName: str = Field(min_length=2)
    email: str = Field(min_length=3)
    password: str = Field(min_length=6)
    taxCode: str = Field(min_length=5)
    category: str = "Văn phòng phẩm"
    address: str = ""
    description: str = ""
    logoUrl: str | None = None
    bannerUrl: str | None = None
    licenseUrl: str | None = None
    bankName: str = ""
    bankAccountNo: str = ""
    bankAccountName: str = ""


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(min_length=1)
    newPassword: str = Field(min_length=6)


def _find_user_by_email(email: str) -> dict[str, Any] | None:
    target = email.strip().lower()
    db = get_db()
    for user in db.scan("B2B_Users"):
        if str(user.get("email", "")).strip().lower() == target:
            return user
    return None


def _build_user_profile(user_rec: dict[str, Any]) -> dict[str, Any]:
    db = get_db()
    company_id = str(user_rec.get("company_id") or "")
    shop_id = user_rec.get("shop_id")
    kyb_status = "VERIFIED"
    company_name = "Sàn OfficeHub B2B" if company_id == "PLATFORM" else ""
    credit_limit = 0
    locked_credit = 0
    used_credit = 0
    wallet_balance = 0
    reward_points = 0
    membership_tier = "SILVER"
    shop_status: str | None = None
    shop_name: str | None = None

    if company_id and company_id != "PLATFORM":
        comp = db.get_item("B2B_Companies", f"COMP#{company_id}", "PROFILE")
        if comp:
            kyb_status = str(comp.get("kyb_status") or "PENDING_KYB")
            company_name = str(comp.get("company_name") or comp.get("name") or "")
            credit_limit = int(comp.get("credit_limit", 0))
            locked_credit = int(comp.get("locked_credit", 0))
            used_credit = int(comp.get("used_credit", 0))
        wallet = db.get_item("Customer_Wallets", f"COMP#{company_id}", "WALLET")
        if wallet:
            wallet_balance = int(wallet.get("balance", 0))
            reward_points = int(wallet.get("reward_points", 0))
            membership_tier = str(wallet.get("membership_tier") or "SILVER")

    if shop_id:
        shop = db.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
        if shop:
            shop_status = str(shop.get("status") or "ACTIVE")
            shop_name = str(shop.get("shop_name") or shop.get("name") or shop_id)

    available_credit = max(0, credit_limit - locked_credit - used_credit)
    return {
        "userId": user_rec["user_id"],
        "email": user_rec.get("email", ""),
        "fullName": user_rec.get("full_name", ""),
        "role": user_rec.get("role", "REQUESTER"),
        "companyId": company_id,
        "companyName": company_name,
        "kybStatus": kyb_status,
        "autoApproveLimit": user_rec.get("auto_approve_limit"),
        "shopId": shop_id,
        "shopName": shop_name,
        "shopStatus": shop_status,
        "creditLimit": credit_limit,
        "availableCredit": available_credit,
        "walletBalance": wallet_balance,
        "rewardPoints": reward_points,
        "membershipTier": membership_tier,
    }


def _issue_token_for_user(user_rec: dict[str, Any]) -> tuple[str, int]:
    settings = get_settings()
    token = create_access_token(
        {
            "sub": user_rec["user_id"],
            "role": user_rec["role"],
            "company_id": user_rec["company_id"],
            "shop_id": user_rec.get("shop_id"),
            "email": user_rec.get("email", ""),
            "name": user_rec.get("full_name", ""),
        }
    )
    return token, int(settings.jwt_expire_minutes * 60)


@router.post("/login")
def api_login(payload: LoginRequest) -> dict[str, Any]:
    email = payload.email.strip().lower()
    user_rec = _find_user_by_email(email)
    if not user_rec or not verify_password(payload.password, str(user_rec.get("password_hash", ""))):
        raise UnauthorizedError("Email hoặc mật khẩu không chính xác.")

    token, expires_in = _issue_token_for_user(user_rec)
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "user": _build_user_profile(user_rec),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def api_register_buyer(payload: RegisterBuyerRequest) -> dict[str, Any]:
    email = payload.email.strip().lower()
    tax_code = payload.taxCode.strip()
    if "@" not in email:
        raise ValidationError("Địa chỉ email không hợp lệ.")
    if _find_user_by_email(email) is not None:
        raise AppError(
            error_code="EMAIL_ALREADY_EXISTS",
            message=f"Email '{email}' đã được đăng ký.",
            status_code=409,
        )

    db = get_db()
    for comp in db.scan("B2B_Companies"):
        if str(comp.get("tax_code", "")).strip() == tax_code:
            raise AppError(
                error_code="TAX_CODE_ALREADY_EXISTS",
                message=f"Mã số thuế '{tax_code}' đã tồn tại trên hệ thống.",
                status_code=409,
            )

    now = int(time.time())
    short_id = uuid.uuid4().hex[:6].upper()
    company_id = f"COMP-{short_id}"
    user_id = f"u-{short_id.lower()}"
    addr_id = f"ADDR-{short_id}"

    db.put_item(
        "B2B_Companies",
        {
            "pk": f"COMP#{company_id}",
            "sk": "PROFILE",
            "company_id": company_id,
            "name": payload.companyName.strip(),
            "company_name": payload.companyName.strip(),
            "tax_code": tax_code,
            "kyb_status": "PENDING_KYB",
            "credit_limit": 0,
            "locked_credit": 0,
            "used_credit": 0,
            "version": 1,
            "address": payload.address.strip(),
            "license_url": payload.licenseUrl,
            "created_at": now,
        },
    )

    user_rec = {
        "pk": f"COMP#{company_id}",
        "sk": f"USER#{user_id}",
        "user_id": user_id,
        "company_id": company_id,
        "email": email,
        "password_hash": hash_password(payload.password),
        "cognito_sub": f"sub-{user_id}",
        "full_name": payload.fullName.strip(),
        "role": "COMP_ADMIN",
        "auto_approve_limit": None,
        "shop_id": None,
        "created_at": now,
    }
    db.put_item("B2B_Users", user_rec)

    db.put_item(
        "Customer_Wallets",
        {
            "pk": f"COMP#{company_id}",
            "sk": "WALLET",
            "company_id": company_id,
            "balance": 0,
            "reward_points": 0,
            "membership_tier": "SILVER",
            "version": 1,
            "updated_at": now,
        },
    )

    db.put_item(
        "Company_Addresses",
        {
            "pk": f"COMP#{company_id}",
            "sk": f"ADDR#{addr_id}",
            "address_id": addr_id,
            "company_id": company_id,
            "label": "Địa chỉ mặc định",
            "recipient_name": payload.fullName.strip(),
            "phone": payload.phone.strip(),
            "address_line": payload.address.strip() or "Chưa cập nhật địa chỉ",
            "is_default": True,
            "created_at": now,
        },
    )
    db.put_item(
        "Company_Addresses",
        {
            "pk": f"COMP#{company_id}",
            "sk": "INVOICE_INFO",
            "company_id": company_id,
            "company_name": payload.companyName.strip(),
            "tax_code": tax_code,
            "tax_address": payload.address.strip(),
            "invoice_email": email,
            "updated_at": now,
        },
    )

    token, expires_in = _issue_token_for_user(user_rec)
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "user": _build_user_profile(user_rec),
        "message": "Đăng ký doanh nghiệp thành công. Hồ sơ đang chờ Admin duyệt KYB để mở khóa Net-30 & Đấu thầu RFQ.",
    }


@router.post("/register-shop", status_code=status.HTTP_201_CREATED)
def api_register_shop(payload: RegisterShopRequest) -> dict[str, Any]:
    email = payload.email.strip().lower()
    tax_code = payload.taxCode.strip()
    if "@" not in email:
        raise ValidationError("Địa chỉ email không hợp lệ.")
    if _find_user_by_email(email) is not None:
        raise AppError(
            error_code="EMAIL_ALREADY_EXISTS",
            message=f"Email '{email}' đã được đăng ký.",
            status_code=409,
        )

    db = get_db()
    for shop in db.scan("Shops"):
        if str(shop.get("tax_code", "")).strip() == tax_code:
            raise AppError(
                error_code="SHOP_TAX_CODE_EXISTS",
                message=f"Mã số thuế Shop '{tax_code}' đã tồn tại.",
                status_code=409,
            )

    now = int(time.time())
    short_id = uuid.uuid4().hex[:6].upper()
    shop_id = f"SHOP-{short_id}"
    user_id = f"u-shop-{short_id.lower()}"

    shop_rec = {
        "pk": f"SHOP#{shop_id}",
        "sk": "PROFILE",
        "shop_id": shop_id,
        "name": payload.shopName.strip(),
        "shop_name": payload.shopName.strip(),
        "tax_code": tax_code,
        "commission_rate": 0.05,
        "status": "PENDING_APPROVAL",
        "warehouses": ["WH-HCM"],
        "category": payload.category.strip(),
        "address": payload.address.strip(),
        "description": payload.description.strip(),
        "logo_url": payload.logoUrl,
        "banner_url": payload.bannerUrl,
        "license_url": payload.licenseUrl,
        "bank_name": payload.bankName.strip(),
        "bank_account_no": payload.bankAccountNo.strip(),
        "bank_account_name": payload.bankAccountName.strip(),
        "created_at": now,
    }
    db.put_item("Shops", shop_rec)

    user_rec = {
        "pk": "COMP#PLATFORM",
        "sk": f"USER#{user_id}",
        "user_id": user_id,
        "company_id": "PLATFORM",
        "email": email,
        "password_hash": hash_password(payload.password),
        "cognito_sub": f"sub-{user_id}",
        "full_name": payload.ownerName.strip(),
        "role": "SHOP_OWNER",
        "auto_approve_limit": None,
        "shop_id": shop_id,
        "created_at": now,
    }
    db.put_item("B2B_Users", user_rec)

    token, expires_in = _issue_token_for_user(user_rec)
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "shop": shop_rec,
        "user": _build_user_profile(user_rec),
        "message": "Hồ sơ mở Shop đã được gửi và đang chờ Admin Sàn kiểm duyệt.",
    }


@router.get("/me")
def api_auth_me(active_user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
    db = get_db()
    user_rec = db.get_item("B2B_Users", f"COMP#{active_user.company_id}", f"USER#{active_user.user_id}")
    if user_rec is None:
        user_rec = {
            "user_id": active_user.user_id,
            "company_id": active_user.company_id,
            "email": active_user.email,
            "full_name": active_user.display_name,
            "role": active_user.role.value,
            "auto_approve_limit": active_user.auto_approve_limit,
            "shop_id": active_user.shop_id,
        }
    return {"user": _build_user_profile(user_rec)}


@router.post("/change-password")
def api_change_password(
    payload: ChangePasswordRequest,
    active_user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    user_rec = db.get_item("B2B_Users", f"COMP#{active_user.company_id}", f"USER#{active_user.user_id}")
    if user_rec is None:
        raise UnauthorizedError("Không tìm thấy tài khoản người dùng.")

    if not verify_password(payload.currentPassword, str(user_rec.get("password_hash", ""))):
        raise UnauthorizedError("Mật khẩu hiện tại không chính xác.")

    user_rec["password_hash"] = hash_password(payload.newPassword)
    user_rec["updated_at"] = int(time.time())
    db.put_item("B2B_Users", user_rec)
    return {"ok": True, "message": "Đổi mật khẩu thành công."}
