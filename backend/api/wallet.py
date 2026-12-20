"""OfficeHub Customer Wallet API, Instant Refunds, Loyalty Points, and Contract C2 (FR-40..43, TC-14)."""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, require_roles, require_verified_kyb
from backend.common.contracts import (
    WalletDebitRequest,
    WalletOperationResult,
    WalletRefundRequest,
)
from backend.common.errors import (
    InsufficientWalletBalanceError,
    OptimisticLockConflictError,
    ValidationError,
    WalletConflictError,
)
from backend.database.client import BaseDatabaseClient, get_db, run_idempotent

router = APIRouter(prefix="/api/v1", tags=["Wallet"])


class WalletPayPayload(BaseModel):
    order_id: str = Field(alias="orderId", min_length=1)
    amount: int = Field(gt=0)
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    expected_version: int | None = Field(default=None, alias="expectedVersion")
    note: str = "Thanh toán đơn hàng bằng Ví OfficeHub"

    model_config = {"populate_by_name": True}


def compute_membership_tier(reward_points: int) -> tuple[str, float]:
    """Resolve membership tier and automatic discount percentage from accumulated points."""
    if reward_points >= 5_000:
        return "PLATINUM", 2.5
    if reward_points >= 1_000:
        return "GOLD", 1.5
    if reward_points >= 300:
        return "SILVER", 0.5
    return "STANDARD", 0.0


def get_or_init_wallet(
    company_id: str,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Fetch company wallet or initialize a zero-balance STANDARD wallet if absent."""
    client = db or get_db()
    wallet = client.get_item("Customer_Wallets", f"COMP#{company_id}", "WALLET")
    if wallet is not None:
        return wallet
    now = int(time.time())
    new_wallet = {
        "pk": f"COMP#{company_id}",
        "sk": "WALLET",
        "company_id": company_id,
        "balance": 0,
        "reward_points": 0,
        "membership_tier": "STANDARD",
        "tier_discount_pct": 0.0,
        "version": 1,
        "updated_at": now,
    }
    try:
        return client.put_item("Customer_Wallets", new_wallet, if_not_exists=True)
    except OptimisticLockConflictError:
        existing = client.get_item("Customer_Wallets", f"COMP#{company_id}", "WALLET")
        assert existing is not None
        return existing


def get_wallet_detail(
    company_id: str,
    *,
    limit: int = 50,
    page: int | None = None,
    page_size: int = 10,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Return wallet balance, tier info, Net-30 credit summary, version, and ledger transactions."""
    from backend.common.pagination import paginate_list

    client = db or get_db()
    wallet = get_or_init_wallet(company_id, db=client)
    txns = client.query(
        "Wallet_Transactions",
        f"COMP#{company_id}",
        sk_prefix="WTXN#",
        limit=limit if page is None else 500,
        ascending=False,
    )
    comp = client.get_item("B2B_Companies", f"COMP#{company_id}", "PROFILE") or {}
    credit_limit = int(comp.get("credit_limit", 0))
    locked_credit = int(comp.get("locked_credit", 0))
    used_credit = int(comp.get("used_credit", 0))
    available_credit = max(0, credit_limit - locked_credit - used_credit)

    result: dict[str, Any] = {
        "companyId": wallet["company_id"],
        "balance": int(wallet["balance"]),
        "rewardPoints": int(wallet["reward_points"]),
        "membershipTier": wallet["membership_tier"],
        "tierDiscountPct": float(wallet.get("tier_discount_pct", 0.0)),
        "version": int(wallet["version"]),
        "updatedAt": int(wallet.get("updated_at", 0)),
        "creditSummary": {
            "creditLimit": credit_limit,
            "lockedCredit": locked_credit,
            "usedCredit": used_credit,
            "availableCredit": available_credit,
        },
        "transactions": txns,
    }
    if page is not None:
        paged = paginate_list(txns, page=page, page_size=page_size)
        result["transactions"] = paged["items"]
        result["pagination"] = paged["pagination"]
    return result


def debit_wallet(
    request: WalletDebitRequest,
    *,
    expected_version: int | None = None,
    db: BaseDatabaseClient | None = None,
) -> WalletOperationResult:
    """Contract C2 (Saga T3 & POST /wallet/pay): idempotent Optimistic-Locked wallet debit."""
    client = db or get_db()
    idem_key = f"WALLET_DEBIT#{request.idempotency_key}"

    def _execute() -> dict[str, Any]:
        wallet = get_or_init_wallet(request.company_id, db=client)
        current_balance = int(wallet["balance"])
        if current_balance < request.amount:
            raise InsufficientWalletBalanceError(
                f"Số dư ví ({current_balance:,}đ) không đủ để thanh toán {request.amount:,}đ",
                details={"balance": current_balance, "required": request.amount},
            )

        target_version = expected_version if expected_version is not None else int(wallet["version"])
        new_balance = current_balance - int(request.amount)
        now = int(time.time())

        try:
            client.update_item_with_version(
                "Customer_Wallets",
                f"COMP#{request.company_id}",
                "WALLET",
                {"balance": new_balance, "updated_at": now},
                expected_version=target_version,
            )
        except OptimisticLockConflictError as exc:
            raise WalletConflictError(
                f"Xung đột phiên bản ví công ty '{request.company_id}' khi trừ tiền",
                details={"companyId": request.company_id, "expectedVersion": target_version},
            ) from exc

        txn_id = f"WTXN-{uuid.uuid4().hex[:10].upper()}"
        now_ms = int(time.time() * 1000)
        client.put_item(
            "Wallet_Transactions",
            {
                "pk": f"COMP#{request.company_id}",
                "sk": f"WTXN#{now_ms:013d}#{txn_id}",
                "txn_id": txn_id,
                "company_id": request.company_id,
                "order_id": request.order_id,
                "txn_type": "DEBIT",
                "amount": -int(request.amount),
                "balance_after": new_balance,
                "note": request.note,
                "idempotency_key": request.idempotency_key,
                "created_at": now,
                "created_at_ms": now_ms,
            },
        )
        return WalletOperationResult(
            txn_id=txn_id,
            company_id=request.company_id,
            order_id=request.order_id,
            amount=int(request.amount),
            new_balance=new_balance,
            status="SUCCEEDED",
        ).model_dump()

    result_dict = run_idempotent(idem_key, _execute, ttl_seconds=3600, db=client)
    return WalletOperationResult(**result_dict)


def refund_wallet(
    request: WalletRefundRequest,
    *,
    db: BaseDatabaseClient | None = None,
) -> WalletOperationResult:
    """Contract C2 (Saga C3 & Admin dispute refund): idempotent instant refund with lock retry."""
    client = db or get_db()
    idem_key = f"WALLET_REFUND#{request.idempotency_key}"

    def _execute() -> dict[str, Any]:
        last_exc: Exception | None = None
        new_balance = 0
        now = int(time.time())

        for _attempt in range(3):
            wallet = get_or_init_wallet(request.company_id, db=client)
            current_balance = int(wallet["balance"])
            target_version = int(wallet["version"])
            new_balance = current_balance + int(request.amount)
            now = int(time.time())
            try:
                client.update_item_with_version(
                    "Customer_Wallets",
                    f"COMP#{request.company_id}",
                    "WALLET",
                    {"balance": new_balance, "updated_at": now},
                    expected_version=target_version,
                )
                last_exc = None
                break
            except OptimisticLockConflictError as exc:
                last_exc = exc

        if last_exc is not None:
            raise WalletConflictError(
                f"Không thể hoàn tiền ví công ty '{request.company_id}' sau 3 lần thử do xung đột đồng thời"
            ) from last_exc

        txn_id = f"WTXN-{uuid.uuid4().hex[:10].upper()}"
        now_ms = int(time.time() * 1000)
        client.put_item(
            "Wallet_Transactions",
            {
                "pk": f"COMP#{request.company_id}",
                "sk": f"WTXN#{now_ms:013d}#{txn_id}",
                "txn_id": txn_id,
                "company_id": request.company_id,
                "order_id": request.order_id,
                "txn_type": "REFUND",
                "amount": int(request.amount),
                "balance_after": new_balance,
                "note": request.reason,
                "idempotency_key": request.idempotency_key,
                "created_at": now,
                "created_at_ms": now_ms,
            },
        )
        return WalletOperationResult(
            txn_id=txn_id,
            company_id=request.company_id,
            order_id=request.order_id,
            amount=int(request.amount),
            new_balance=new_balance,
            status="SUCCEEDED",
        ).model_dump()

    result_dict = run_idempotent(idem_key, _execute, ttl_seconds=86400, db=client)
    return WalletOperationResult(**result_dict)


def credit_loyalty_points(
    company_id: str,
    order_id: str,
    total_amount: int,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Contract C2/C3 (EventBridge order.confirmed): earn points (1 pt / 100k VND) & upgrade tier."""
    client = db or get_db()
    idem_key = f"LOYALTY#{order_id}"

    def _execute() -> dict[str, Any]:
        points_earned = max(0, int(total_amount) // 100_000)
        last_exc: Exception | None = None
        new_points = 0
        new_tier = "STANDARD"
        new_discount = 0.0

        for _attempt in range(3):
            wallet = get_or_init_wallet(company_id, db=client)
            target_version = int(wallet["version"])
            new_points = int(wallet["reward_points"]) + points_earned
            new_tier, new_discount = compute_membership_tier(new_points)
            now = int(time.time())
            try:
                client.update_item_with_version(
                    "Customer_Wallets",
                    f"COMP#{company_id}",
                    "WALLET",
                    {
                        "reward_points": new_points,
                        "membership_tier": new_tier,
                        "tier_discount_pct": new_discount,
                        "updated_at": now,
                    },
                    expected_version=target_version,
                )
                last_exc = None
                break
            except OptimisticLockConflictError as exc:
                last_exc = exc

        if last_exc is not None:
            raise WalletConflictError(
                f"Không thể cập nhật điểm thưởng ví công ty '{company_id}' sau 3 lần thử"
            ) from last_exc

        return {
            "companyId": company_id,
            "orderId": order_id,
            "pointsEarned": points_earned,
            "totalPoints": new_points,
            "membershipTier": new_tier,
            "tierDiscountPct": new_discount,
            "status": "SUCCEEDED",
        }

    return run_idempotent(idem_key, _execute, ttl_seconds=86400, db=client)


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.get("/wallet/balance")
def api_get_wallet_balance(
    company_id: str | None = Query(default=None),
    page: int | None = Query(default=None, ge=1),
    pageSize: int = Query(default=10, ge=1, le=100),
    user: CurrentUser = Depends(
        require_roles(
            Role.REQUESTER,
            Role.APPROVER,
            Role.ACCOUNTANT,
            Role.COMP_ADMIN,
            Role.PLATFORM_ADMIN,
        )
    ),
) -> dict[str, Any]:
    if user.role == Role.PLATFORM_ADMIN:
        if not company_id or not company_id.strip():
            raise ValidationError("Query parameter 'company_id' is required for PLATFORM_ADMIN")
        target_company = company_id.strip()
    else:
        target_company = user.company_id
    return get_wallet_detail(target_company, page=page, page_size=pageSize)


@router.post("/wallet/pay")
def api_wallet_pay(
    payload: WalletPayPayload,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    require_verified_kyb(user)
    idem_key = (idempotency_key_header or payload.idempotency_key or "").strip()
    if not idem_key:
        raise ValidationError("Idempotency-Key header or idempotencyKey field is required for wallet payment")

    res = debit_wallet(
        WalletDebitRequest(
            company_id=user.company_id,
            order_id=payload.order_id,
            amount=payload.amount,
            idempotency_key=idem_key,
            note=payload.note,
        ),
        expected_version=payload.expected_version,
    )
    return {
        "txnId": res.txn_id,
        "companyId": res.company_id,
        "orderId": res.order_id,
        "amount": res.amount,
        "newBalance": res.new_balance,
        "status": res.status,
    }


# ----------------------------------------------------------------------
# Phase B2 (Cycle B1.2): Wallet Top-up (VietQR) & Net-30 Credit Repayment
# ----------------------------------------------------------------------


class WalletTopupInitPayload(BaseModel):
    amount: int = Field(ge=10_000)


class WalletTopupConfirmPayload(BaseModel):
    topupId: str = Field(min_length=3)
    gatewayRef: str | None = None


class CreditRepayInitPayload(BaseModel):
    amount: int = Field(gt=0)


class CreditRepayPayload(BaseModel):
    paymentMethod: str = Field(default="WALLET")
    amount: int | None = Field(default=None, gt=0)
    repayId: str | None = None
    gatewayRef: str | None = None


@router.post("/wallet/topup/init", status_code=201)
def api_wallet_topup_init(
    payload: WalletTopupInitPayload,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    from backend.common.vietqr import generate_vietqr_payload

    client = get_db()
    now = int(time.time())
    short_code = uuid.uuid4().hex[:6].upper()
    topup_id = f"TOPUP-{short_code}"
    clean_comp = user.company_id.replace("-", "")
    memo = f"TOPUP-{clean_comp}-{short_code}"

    vietqr = generate_vietqr_payload(
        topup_id,
        payload.amount,
        expires_in_seconds=900,
        memo_override=memo,
        purpose="WALLET_TOPUP",
    )
    client.put_item(
        "Wallet_Topups",
        {
            "pk": f"COMP#{user.company_id}",
            "sk": f"TOPUP#{topup_id}",
            "topup_id": topup_id,
            "company_id": user.company_id,
            "user_id": user.user_id,
            "purpose": "WALLET_TOPUP",
            "amount": int(payload.amount),
            "memo": memo,
            "status": "PENDING",
            "vietqr_url": vietqr["vietqrUrl"],
            "created_at": now,
            "expires_at": vietqr["expiresAt"],
        },
    )
    return {
        "topupId": topup_id,
        "companyId": user.company_id,
        "amount": int(payload.amount),
        "status": "PENDING",
        "vietqr": vietqr,
    }


@router.post("/wallet/topup/confirm")
def api_wallet_topup_confirm(
    payload: WalletTopupConfirmPayload,
    user: CurrentUser = Depends(
        require_roles(
            Role.REQUESTER,
            Role.APPROVER,
            Role.ACCOUNTANT,
            Role.COMP_ADMIN,
            Role.PLATFORM_ADMIN,
        )
    ),
) -> dict[str, Any]:
    client = get_db()
    topup = client.get_item("Wallet_Topups", f"COMP#{user.company_id}", f"TOPUP#{payload.topupId}")
    if topup is None:
        raise ValidationError(
            f"Không tìm thấy phiên nạp tiền '{payload.topupId}' hoặc đã hết hạn.",
            details={"topupId": payload.topupId},
        )

    if topup.get("status") == "CONFIRMED":
        wallet = get_or_init_wallet(user.company_id, db=client)
        return {
            "topupId": payload.topupId,
            "companyId": user.company_id,
            "amount": int(topup["amount"]),
            "newBalance": int(wallet["balance"]),
            "status": "CONFIRMED",
            "txnId": topup.get("wallet_txn_id"),
            "idempotentReplay": True,
        }

    amount = int(topup["amount"])
    now = int(time.time())
    wallet = get_or_init_wallet(user.company_id, db=client)
    new_balance = int(wallet["balance"]) + amount
    client.update_item_with_version(
        "Customer_Wallets",
        f"COMP#{user.company_id}",
        "WALLET",
        {"balance": new_balance, "updated_at": now},
        expected_version=int(wallet["version"]),
    )

    txn_id = f"WTXN-{uuid.uuid4().hex[:10].upper()}"
    ts_ms = int(time.time() * 1000)
    client.put_item(
        "Wallet_Transactions",
        {
            "pk": f"COMP#{user.company_id}",
            "sk": f"WTXN#{ts_ms}#{txn_id}",
            "txn_id": txn_id,
            "company_id": user.company_id,
            "order_id": payload.topupId,
            "txn_type": "TOPUP",
            "amount": amount,
            "balance_after": new_balance,
            "note": f"Nạp tiền Ví B2B qua VietQR ({topup.get('memo', payload.topupId)})",
            "gateway_ref": payload.gatewayRef or f"VCB-{uuid.uuid4().hex[:8].upper()}",
            "created_at": now,
        },
    )

    topup["status"] = "CONFIRMED"
    topup["wallet_txn_id"] = txn_id
    topup["confirmed_at"] = now
    topup.pop("expires_at", None)
    client.put_item("Wallet_Topups", topup)

    return {
        "topupId": payload.topupId,
        "companyId": user.company_id,
        "amount": amount,
        "newBalance": new_balance,
        "status": "CONFIRMED",
        "txnId": txn_id,
    }


@router.post("/wallet/repay-credit/init", status_code=201)
def api_repay_credit_init(
    payload: CreditRepayInitPayload,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    from backend.common.vietqr import generate_vietqr_payload

    client = get_db()
    comp = client.get_item("B2B_Companies", f"COMP#{user.company_id}", "PROFILE")
    if not comp:
        raise ValidationError("Không tìm thấy hồ sơ doanh nghiệp.")
    used_credit = int(comp.get("used_credit", 0))
    if used_credit <= 0:
        raise ValidationError("Doanh nghiệp hiện không có công nợ Net-30 cần thanh toán.")
    if payload.amount > used_credit:
        raise ValidationError(
            f"Số tiền trả ({payload.amount:,}đ) vượt quá công nợ đang dùng ({used_credit:,}đ).",
            details={"usedCredit": used_credit, "requestedAmount": payload.amount},
        )

    now = int(time.time())
    short_code = uuid.uuid4().hex[:6].upper()
    repay_id = f"REPAY-{short_code}"
    clean_comp = user.company_id.replace("-", "")
    memo = f"REPAY-{clean_comp}-{short_code}"

    vietqr = generate_vietqr_payload(
        repay_id,
        payload.amount,
        expires_in_seconds=900,
        memo_override=memo,
        purpose="CREDIT_REPAY",
    )
    client.put_item(
        "Wallet_Topups",
        {
            "pk": f"COMP#{user.company_id}",
            "sk": f"REPAY#{repay_id}",
            "repay_id": repay_id,
            "company_id": user.company_id,
            "user_id": user.user_id,
            "purpose": "CREDIT_REPAY",
            "amount": int(payload.amount),
            "memo": memo,
            "status": "PENDING",
            "vietqr_url": vietqr["vietqrUrl"],
            "created_at": now,
            "expires_at": vietqr["expiresAt"],
        },
    )
    return {
        "repayId": repay_id,
        "companyId": user.company_id,
        "amount": int(payload.amount),
        "usedCredit": used_credit,
        "status": "PENDING",
        "vietqr": vietqr,
    }


@router.post("/wallet/repay-credit")
def api_repay_credit(
    payload: CreditRepayPayload,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    client = get_db()
    method = payload.paymentMethod.strip().upper()
    if method not in ("WALLET", "VIETQR"):
        raise ValidationError("paymentMethod phải là 'WALLET' hoặc 'VIETQR'.")

    comp = client.get_item("B2B_Companies", f"COMP#{user.company_id}", "PROFILE")
    if not comp:
        raise ValidationError("Không tìm thấy hồ sơ doanh nghiệp.")
    used_credit = int(comp.get("used_credit", 0))
    now = int(time.time())

    if method == "VIETQR":
        if not payload.repayId:
            raise ValidationError("repayId là bắt buộc khi thanh toán công nợ qua VietQR.")
        repay_rec = client.get_item("Wallet_Topups", f"COMP#{user.company_id}", f"REPAY#{payload.repayId}")
        if not repay_rec:
            raise ValidationError(f"Không tìm thấy phiên trả công nợ '{payload.repayId}' hoặc đã hết hạn.")
        if repay_rec.get("status") == "CONFIRMED":
            wallet = get_or_init_wallet(user.company_id, db=client)
            credit_limit = int(comp.get("credit_limit", 0))
            locked_credit = int(comp.get("locked_credit", 0))
            return {
                "companyId": user.company_id,
                "paymentMethod": "VIETQR",
                "repayId": payload.repayId,
                "repaidAmount": int(repay_rec["amount"]),
                "creditLimit": credit_limit,
                "usedCredit": used_credit,
                "lockedCredit": locked_credit,
                "availableCredit": max(0, credit_limit - locked_credit - used_credit),
                "walletBalance": int(wallet["balance"]),
                "status": "SUCCEEDED",
                "idempotentReplay": True,
            }
        repay_amount = int(repay_rec["amount"])
        if repay_amount > used_credit:
            raise ValidationError(
                f"Số tiền trả ({repay_amount:,}đ) vượt quá công nợ hiện tại ({used_credit:,}đ)."
            )
        repay_rec["status"] = "CONFIRMED"
        repay_rec["confirmed_at"] = now
        repay_rec["gateway_ref"] = payload.gatewayRef or f"VCB-{uuid.uuid4().hex[:8].upper()}"
        repay_rec.pop("expires_at", None)
        client.put_item("Wallet_Topups", repay_rec)
    else:
        if payload.amount is None:
            raise ValidationError("amount là bắt buộc khi thanh toán công nợ bằng Ví.")
        repay_amount = int(payload.amount)
        if used_credit <= 0 or repay_amount > used_credit:
            raise ValidationError(
                f"Số tiền trả ({repay_amount:,}đ) vượt quá công nợ hiện tại ({used_credit:,}đ)."
            )
        debit_wallet(
            WalletDebitRequest(
                company_id=user.company_id,
                order_id=f"REPAY-{uuid.uuid4().hex[:8].upper()}",
                amount=repay_amount,
                idempotency_key=f"REPAY-{user.company_id}-{now}-{uuid.uuid4().hex[:6]}",
                note="Thanh toán công nợ Net-30 bằng Ví B2B",
            ),
            db=client,
        )

    new_used_credit = max(0, used_credit - repay_amount)
    updated_comp = client.update_item_with_version(
        "B2B_Companies",
        f"COMP#{user.company_id}",
        "PROFILE",
        {"used_credit": new_used_credit, "updated_at": now},
        expected_version=int(comp.get("version", 1)),
    )
    wallet = get_or_init_wallet(user.company_id, db=client)
    credit_limit = int(updated_comp.get("credit_limit", 0))
    locked_credit = int(updated_comp.get("locked_credit", 0))
    return {
        "companyId": user.company_id,
        "paymentMethod": method,
        "repayId": payload.repayId,
        "repaidAmount": repay_amount,
        "creditLimit": credit_limit,
        "usedCredit": new_used_credit,
        "lockedCredit": locked_credit,
        "availableCredit": max(0, credit_limit - locked_credit - new_used_credit),
        "walletBalance": int(wallet["balance"]),
        "status": "SUCCEEDED",
    }
