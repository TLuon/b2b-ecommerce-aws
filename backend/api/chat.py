"""In-App Real-time Chat API between Buyer Companies and Shops (FR-55..56, TC-15)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, get_current_user, require_roles
from backend.common.errors import ForbiddenError, NotFoundError, ValidationError
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["In-App Chat"])

_BUYER_ROLES = {Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN}


class SendChatMessageRequest(BaseModel):
    shop_id: str | None = Field(default=None, alias="shopId")
    company_id: str | None = Field(default=None, alias="companyId")
    message_text: str = Field(alias="messageText", min_length=1, max_length=2000)
    sku_ref: str | None = Field(default=None, alias="skuRef")
    attachment_url: str | None = Field(default=None, alias="attachmentUrl")

    model_config = {"populate_by_name": True}


def _now_iso_ms() -> str:
    dt = datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def _parse_conversation_id(raw_id: str) -> tuple[str, str, str]:
    """Accept both 'CONV#COMP-001#SHOP-ANPHAT' (URL-encoded) and 'COMP-001__SHOP-ANPHAT'."""
    decoded = unquote(raw_id).strip()
    if decoded.startswith("CONV#"):
        parts = decoded.split("#")
        if len(parts) == 3 and parts[1] and parts[2]:
            return decoded, parts[1], parts[2]
    elif "__" in decoded:
        parts = decoded.split("__", 1)
        if len(parts) == 2 and parts[0] and parts[1]:
            return f"CONV#{parts[0]}#{parts[1]}", parts[0], parts[1]
    raise ValidationError(
        "Invalid conversationId format; expected 'CONV#{companyId}#{shopId}' or '{companyId}__{shopId}'",
        details={"conversationId": raw_id},
    )


def _assert_conversation_access(user: CurrentUser, company_id: str, shop_id: str) -> None:
    if user.role == Role.PLATFORM_ADMIN:
        return
    if user.role == Role.SHOP_OWNER:
        if user.shop_id != shop_id:
            raise ForbiddenError("Shop owner cannot access conversations of another shop")
        return
    if user.role in _BUYER_ROLES:
        if user.company_id != company_id:
            raise ForbiddenError("Buyer cannot access conversations of another company")
        return
    raise ForbiddenError("Unauthorized role for chat conversation")


def list_conversations(
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> list[dict[str, Any]]:
    """Return grouped chat conversations with unread counts scoped to caller's role."""
    client = db or get_db()
    if user.role == Role.SHOP_OWNER:
        messages = client.scan("Chat_Messages", filters={"shop_id": user.shop_id})
        opponent_sender = "BUYER"
    elif user.role in _BUYER_ROLES:
        messages = client.scan("Chat_Messages", filters={"company_id": user.company_id})
        opponent_sender = "SHOP"
    else:
        messages = client.scan("Chat_Messages")
        opponent_sender = None

    grouped: dict[str, list[dict[str, Any]]] = {}
    for msg in messages:
        conv_id = msg.get("conversation_id") or msg["pk"]
        grouped.setdefault(conv_id, []).append(msg)

    summaries: list[dict[str, Any]] = []
    for conv_id, msgs in grouped.items():
        msgs.sort(key=lambda m: m.get("sk", ""))
        last_msg = msgs[-1]
        if opponent_sender is not None:
            unread = sum(1 for m in msgs if m.get("sender_id") == opponent_sender and not m.get("is_read", False))
        else:
            unread = sum(1 for m in msgs if not m.get("is_read", False))

        comp_id = last_msg["company_id"]
        shop_id = last_msg["shop_id"]
        summaries.append(
            {
                "conversationId": conv_id,
                "conversationSlug": f"{comp_id}__{shop_id}",
                "companyId": comp_id,
                "shopId": shop_id,
                "lastMessage": last_msg["message_text"],
                "lastSender": last_msg["sender_id"],
                "lastMessageAt": last_msg["created_at"],
                "messageCount": len(msgs),
                "unreadCount": unread,
            }
        )

    summaries.sort(key=lambda s: s["lastMessageAt"], reverse=True)
    return summaries


def mark_conversation_read(
    conversation_id: str,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> int:
    """Mark all unread messages from the opposite party as read (participants only)."""
    if user.role not in _BUYER_ROLES and user.role != Role.SHOP_OWNER:
        raise ForbiddenError("Only Buyer or Shop participants can mark conversation messages as read")

    conv_pk, company_id, shop_id = _parse_conversation_id(conversation_id)
    _assert_conversation_access(user, company_id, shop_id)

    client = db or get_db()
    opponent_sender = "BUYER" if user.role == Role.SHOP_OWNER else "SHOP"
    messages = client.query("Chat_Messages", conv_pk, sk_prefix="MSG#", ascending=True)
    updated_count = 0
    for msg in messages:
        if msg.get("sender_id") == opponent_sender and not msg.get("is_read", False):
            msg["is_read"] = True
            client.put_item("Chat_Messages", msg)
            updated_count += 1
    return updated_count


def get_conversation_messages(
    conversation_id: str,
    user: CurrentUser,
    *,
    mark_read: bool = False,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Fetch chronological message history for an authorized conversation."""
    conv_pk, company_id, shop_id = _parse_conversation_id(conversation_id)
    _assert_conversation_access(user, company_id, shop_id)

    client = db or get_db()
    if mark_read and user.role != Role.PLATFORM_ADMIN:
        mark_conversation_read(conv_pk, user, db=client)

    messages = client.query("Chat_Messages", conv_pk, sk_prefix="MSG#", ascending=True)
    return {
        "conversationId": conv_pk,
        "conversationSlug": f"{company_id}__{shop_id}",
        "companyId": company_id,
        "shopId": shop_id,
        "messages": messages,
    }


def send_chat_message(
    payload: SendChatMessageRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Persist a new Buyer <-> Shop message with millisecond UTC sort key."""
    text = payload.message_text.strip()
    if not text:
        raise ValidationError("messageText cannot be blank")

    client = db or get_db()
    if user.role in _BUYER_ROLES:
        company_id = user.company_id
        shop_id = (payload.shop_id or "").strip()
        if not shop_id:
            raise ValidationError("shopId is required when buyer sends a chat message")
        sender_id = "BUYER"
        sender_name = user.company_name or user.display_name or company_id
    elif user.role == Role.SHOP_OWNER and user.shop_id:
        shop_id = user.shop_id
        company_id = (payload.company_id or "").strip()
        if not company_id:
            raise ValidationError("companyId is required when shop sends a chat message")
        sender_id = "SHOP"
        sender_name = user.company_name or user.display_name or shop_id
    else:
        raise ForbiddenError("Only Buyer or Shop Owner accounts can send chat messages")

    shop = client.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
    if shop is None:
        raise NotFoundError(f"Shop '{shop_id}' not found", details={"shopId": shop_id})
    company = client.get_item("B2B_Companies", f"COMP#{company_id}", "PROFILE")
    if company is None:
        raise NotFoundError(f"Company '{company_id}' not found", details={"companyId": company_id})

    conv_id = f"CONV#{company_id}#{shop_id}"
    ts_iso = _now_iso_ms()
    msg_uid = uuid.uuid4().hex[:4]
    item: dict[str, Any] = {
        "pk": conv_id,
        "sk": f"MSG#{ts_iso}#{msg_uid}",
        "conversation_id": conv_id,
        "company_id": company_id,
        "shop_id": shop_id,
        "sender_id": sender_id,
        "sender_name": sender_name,
        "message_text": text,
        "attachment_url": payload.attachment_url,
        "sku_ref": payload.sku_ref,
        "is_read": False,
        "created_at": ts_iso,
    }
    client.put_item("Chat_Messages", item)
    return item


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.get("/chat/conversations")
def api_list_conversations(user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
    items = list_conversations(user)
    return {"count": len(items), "conversations": items}


@router.get("/chat/conversations/{conversation_id}/messages")
def api_get_messages(
    conversation_id: str,
    mark_read: bool = Query(default=False),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    return get_conversation_messages(conversation_id, user, mark_read=mark_read)


@router.patch("/chat/conversations/{conversation_id}/read")
def api_mark_read(
    conversation_id: str,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    marked = mark_conversation_read(conversation_id, user)
    return {"conversationId": conversation_id, "markedReadCount": marked}


@router.post("/chat/messages", status_code=201)
def api_send_message(
    payload: SendChatMessageRequest,
    user: CurrentUser = Depends(
        require_roles(
            Role.REQUESTER,
            Role.APPROVER,
            Role.ACCOUNTANT,
            Role.COMP_ADMIN,
            Role.SHOP_OWNER,
        )
    ),
) -> dict[str, Any]:
    msg = send_chat_message(payload, user)
    return {"message": msg}
