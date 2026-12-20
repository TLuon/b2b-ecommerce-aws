import React, { useEffect, useState } from 'react';
import { MessageCircle, Send, X } from 'lucide-react';
import {
  ChatConversation,
  ChatMessage,
  ecosystemApi,
} from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';

const SHOPS = ['SHOP-ANPHAT', 'SHOP-MINHLONG', 'SHOP-HOANGGIA'];

export const ChatDrawer: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const [open, setOpen] = useState(false);
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [selectedSlug, setSelectedSlug] = useState<string>('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [newShopId, setNewShopId] = useState('SHOP-ANPHAT');
  const [text, setText] = useState('');
  const [skuRef, setSkuRef] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadConversations = async () => {
    try {
      const data = await ecosystemApi.getChatConversations();
      setConversations(data.conversations);
      if (!selectedSlug && data.conversations.length > 0) {
        setSelectedSlug(data.conversations[0].conversationSlug);
      }
    } catch {
      // Ignore if unauthenticated during bootstrap
    }
  };

  const loadMessages = async (slug: string) => {
    if (!slug) return;
    try {
      const data = await ecosystemApi.getChatMessages(slug, activeUser?.role !== 'PLATFORM_ADMIN');
      setMessages(data.messages);
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được tin nhắn');
    }
  };

  useEffect(() => {
    if (activeUser) {
      loadConversations();
    }
  }, [activeUser?.user_id]);

  useEffect(() => {
    const onOpenChat = (event: Event) => {
      const detail = (event as CustomEvent<{ shopId?: string }>).detail;
      if (detail?.shopId) {
        setNewShopId(detail.shopId);
      }
      setOpen(true);
    };
    window.addEventListener('officehub:open-chat', onOpenChat);
    return () => window.removeEventListener('officehub:open-chat', onOpenChat);
  }, []);

  useEffect(() => {
    if (open && selectedSlug) {
      loadMessages(selectedSlug);
    }
  }, [open, selectedSlug]);

  const totalUnread = conversations.reduce((sum, c) => sum + c.unreadCount, 0);
  const isShop = activeUser?.role === 'SHOP_OWNER';

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    setError(null);
    try {
      const activeConv = conversations.find((c) => c.conversationSlug === selectedSlug);
      const payload = isShop
        ? {
            companyId: activeConv?.companyId || 'COMP-001',
            messageText: text.trim(),
            skuRef: skuRef.trim() || undefined,
          }
        : {
            shopId: activeConv?.shopId || newShopId,
            messageText: text.trim(),
            skuRef: skuRef.trim() || undefined,
          };
      await ecosystemApi.sendChatMessage(payload);
      setText('');
      const targetSlug = isShop
        ? `${activeConv?.companyId || 'COMP-001'}__${activeUser?.shop_id}`
        : `${activeUser?.company_id}__${activeConv?.shopId || newShopId}`;
      setSelectedSlug(targetSlug);
      await loadMessages(targetSlug);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gửi tin nhắn thất bại');
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full bg-orange-600 px-4 py-3 text-sm font-semibold text-white shadow-lg hover:bg-orange-700"
      >
        <MessageCircle className="h-5 w-5" />
        <span>Chat Khách – Shop</span>
        {totalUnread > 0 && (
          <span className="rounded-full bg-white px-2 py-0.5 text-xs font-bold text-orange-600">
            {totalUnread}
          </span>
        )}
      </button>

      {open && (
        <div className="fixed bottom-20 right-5 z-40 flex h-[480px] w-[390px] max-w-[95vw] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between bg-slate-900 px-4 py-3 text-white">
            <div>
              <h3 className="text-sm font-bold">In-App Chat Khách – Cửa Hàng</h3>
              <p className="text-[11px] text-slate-300">
                Đang đăng nhập: {activeUser?.display_name || 'Guest'}
              </p>
            </div>
            <button type="button" onClick={() => setOpen(false)} className="rounded p-1 hover:bg-slate-700">
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Conversation selector */}
          <div className="flex items-center gap-2 border-b border-slate-200 bg-slate-50 px-3 py-2">
            <select
              value={selectedSlug}
              onChange={(e) => setSelectedSlug(e.target.value)}
              className="flex-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            >
              <option value="">-- Chọn cuộc hội thoại --</option>
              {conversations.map((c) => (
                <option key={c.conversationSlug} value={c.conversationSlug}>
                  {c.companyId} ↔ {c.shopId} {c.unreadCount > 0 ? `(${c.unreadCount} mới)` : ''}
                </option>
              ))}
            </select>
            {!isShop && activeUser?.role !== 'PLATFORM_ADMIN' && (
              <select
                value={newShopId}
                onChange={(e) => {
                  setNewShopId(e.target.value);
                  setSelectedSlug(`${activeUser?.company_id || 'COMP-001'}__${e.target.value}`);
                }}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
              >
                {SHOPS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Message list */}
          <div className="flex-1 space-y-2 overflow-y-auto p-3 text-xs">
            {messages.length === 0 ? (
              <p className="py-8 text-center text-slate-400">
                Chưa có tin nhắn. Hãy gửi câu hỏi tư vấn cho cửa hàng!
              </p>
            ) : (
              messages.map((m) => {
                const mine =
                  (isShop && m.sender_id === 'SHOP') ||
                  (!isShop && m.sender_id === 'BUYER');
                return (
                  <div key={m.sk} className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}>
                    <span className="mb-0.5 text-[10px] text-slate-400">{m.sender_name}</span>
                    <div
                      className={`max-w-[85%] rounded-xl px-3 py-2 ${
                        mine ? 'bg-orange-600 text-white' : 'bg-slate-100 text-slate-800'
                      }`}
                    >
                      <p>{m.message_text}</p>
                      {m.sku_ref && (
                        <span
                          className={`mt-1 inline-block rounded px-1.5 py-0.5 text-[10px] font-mono ${
                            mine ? 'bg-orange-700 text-orange-100' : 'bg-white text-slate-600'
                          }`}
                        >
                          SKU: {m.sku_ref}
                        </span>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {error && <p className="bg-rose-50 px-3 py-1 text-[11px] text-rose-700">{error}</p>}

          {activeUser?.role !== 'PLATFORM_ADMIN' && (
            <form onSubmit={handleSend} className="border-t border-slate-200 p-2.5 space-y-1.5">
              <div className="flex gap-1.5">
                <input
                  type="text"
                  value={skuRef}
                  onChange={(e) => setSkuRef(e.target.value)}
                  placeholder="Mã SKU (tùy chọn)"
                  className="w-28 rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <input
                  type="text"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Nhập tin nhắn tư vấn..."
                  className="flex-1 rounded border border-slate-300 px-2.5 py-1 text-xs"
                />
                <button
                  type="submit"
                  className="rounded bg-orange-600 px-2.5 py-1 text-white hover:bg-orange-700"
                >
                  <Send className="h-3.5 w-3.5" />
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </>
  );
};
