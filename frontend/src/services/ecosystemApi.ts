import { apiRequest } from './httpClient';

export type RoleType =
  | 'REQUESTER'
  | 'APPROVER'
  | 'ACCOUNTANT'
  | 'COMP_ADMIN'
  | 'SHOP_OWNER'
  | 'PLATFORM_ADMIN';

export interface DemoUser {
  user_id: string;
  company_id: string;
  role: RoleType;
  shop_id: string | null;
  kyb_status: string;
  auto_approve_limit: number | null;
  display_name: string;
  company_name: string;
}

export interface FlashSaleCampaign {
  campaignId: string;
  title: string;
  shopId: string;
  skuCode: string;
  productName: string;
  originalPrice: number;
  flashPrice: number;
  discountPct: number;
  totalQuota: number;
  remainingQty: number;
  soldQty: number;
  startsAt: number;
  endsAt: number;
  countdownSeconds: number;
  status: string;
}

export interface BundleItem {
  skuCode: string;
  shopId: string;
  name: string;
  qty: number;
  unitPrice: number;
  discountPct: number;
  lineSubtotal: number;
}

export interface CrossShopBundle {
  bundleId: string;
  name: string;
  shops: string[];
  benefit: string;
  estimatedSubtotal: number;
  items: BundleItem[];
}

export interface CopilotResponse {
  prompt: string;
  parsedIntent: {
    budget: number;
    headcount: number;
    focusArea: string;
  };
  recommendedItems: Array<{
    shopId: string;
    skuCode: string;
    name: string;
    unit: string;
    qty: number;
    moq: number;
    orderIncrement: number;
    basePrice: number;
    unitPrice: number;
    discountPct: number;
    lineSubtotal: number;
    vatAmount: number;
    lineTotalWithVat: number;
  }>;
  groupedByShop: Record<string, CopilotResponse['recommendedItems']>;
  subtotalBeforeVat: number;
  vatTotal: number;
  estimatedTotal: number;
  budgetRemaining: number;
  suggestedVouchers: Array<{
    scope: string;
    code: string;
    shopId: string | null;
    estimatedSavings: number;
  }>;
  oneClickCartPayload: Array<{
    shopId: string;
    skuCode: string;
    qty: number;
  }>;
  explanation: string;
}

export interface WalletBalanceResponse {
  companyId: string;
  balance: number;
  rewardPoints: number;
  membershipTier: string;
  tierDiscountPct: number;
  version: number;
  updatedAt: number;
  transactions: Array<{
    txn_id: string;
    order_id: string;
    txn_type: 'DEBIT' | 'REFUND';
    amount: number;
    balance_after: number;
    note: string;
    created_at: number;
  }>;
}

export interface TenderItem {
  tender_id: string;
  creator_company_id: string;
  creator_company_name: string;
  title: string;
  category: string;
  target_qty: number;
  max_budget: number;
  delivery_deadline: string;
  requirements: string;
  bids_count: number;
  status: string;
  awarded_shop_id: string | null;
  awarded_order_id: string | null;
  created_at: number;
}

export interface TenderBidItem {
  bid_id: string;
  tender_id: string;
  shop_id: string;
  shop_name: string;
  bid_unit_price: number;
  total_bid_amount: number;
  warranty_months: number;
  delivery_days: number;
  note: string;
  status: string;
}

export interface ChatConversation {
  conversationId: string;
  conversationSlug: string;
  companyId: string;
  shopId: string;
  lastMessage: string;
  lastSender: string;
  lastMessageAt: string;
  messageCount: number;
  unreadCount: number;
}

export interface ChatMessage {
  pk: string;
  sk: string;
  sender_id: 'BUYER' | 'SHOP';
  sender_name: string;
  message_text: string;
  sku_ref: string | null;
  attachment_url: string | null;
  is_read: boolean;
  created_at: string;
}

export interface SupportTicketItem {
  ticket_id: string;
  order_id: string;
  shop_id: string;
  company_id: string;
  type: string;
  description: string;
  evidence_image_url: string | null;
  requested_refund_amount: number;
  approved_refund_amount: number;
  shop_response: string | null;
  agree_to_refund: boolean | null;
  admin_note: string | null;
  status: string;
  created_at: number;
}

export interface VoucherItem {
  code: string;
  scope: 'PLATFORM' | 'SHOP';
  shop_id?: string;
  discount_type: 'PERCENT' | 'FIXED_AMOUNT';
  discount_value: number;
  min_order_value: number;
  max_discount_cap: number;
  usage_limit: number;
  used_count: number;
  status: string;
  description: string;
}

export interface SettlementItem {
  settlement_id: string;
  shop_id: string;
  order_id: string;
  gross_amount: number;
  commission_rate: number;
  commission_amount: number;
  dispute_deduction: number;
  net_payout: number;
  status: string;
  payout_reference?: string;
}

export const ecosystemApi = {
  // Meta & System
  getHealth: () =>
    apiRequest<{
      status: string;
      appEnv: string;
      dbMode: string;
      cacheMode: string;
      faultInject: string;
    }>('/health'),

  getDemoUsers: () =>
    apiRequest<{ activeUser: DemoUser; users: DemoUser[] }>('/api/v1/meta/demo-users'),

  // Flash Sales & Vouchers
  getActiveFlashSales: () =>
    apiRequest<{ cacheMode: string; serverTime: number; campaigns: FlashSaleCampaign[] }>(
      '/api/v1/flash-sales/active',
    ),

  claimFlashSale: (campaignId: string, skuCode: string, qty = 1) =>
    apiRequest<{
      claimed: boolean;
      remainingQty: number;
      latencyMs: number;
      cacheMode: string;
      flashPrice: number;
    }>(`/api/v1/flash-sales/${campaignId}/claim`, {
      method: 'POST',
      body: JSON.stringify({ skuCode, qty }),
    }),

  getVouchers: (shopId?: string) =>
    apiRequest<{ platformVouchers: VoucherItem[]; shopVouchers: VoucherItem[] }>(
      shopId ? `/api/v1/vouchers?shop_id=${encodeURIComponent(shopId)}` : '/api/v1/vouchers',
    ),

  createShopVoucher: (
    shopId: string,
    payload: {
      code: string;
      discountType: 'PERCENT' | 'FIXED_AMOUNT';
      discountValue: number;
      minOrderValue: number;
      maxDiscountCap?: number;
      usageLimit: number;
      description?: string;
    },
  ) =>
    apiRequest<{ voucher: VoucherItem; message: string }>(
      `/api/v1/shops/${encodeURIComponent(shopId)}/vouchers`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  // Wallet
  getWalletBalance: (companyId?: string) =>
    apiRequest<WalletBalanceResponse>(
      companyId ? `/api/v1/wallet/balance?company_id=${encodeURIComponent(companyId)}` : '/api/v1/wallet/balance',
    ),

  // AI Search, Copilot & Recommendations
  aiSearch: (query: string) =>
    apiRequest<{
      query: string;
      detectedCategories: string[];
      totalMatched: number;
      results: Array<{
        skuCode: string;
        shopId: string;
        categoryId: string;
        name: string;
        unit: string;
        moq: number;
        basePrice: number;
        stockQty: number;
        relevanceScore: number;
      }>;
      relatedBundles: CrossShopBundle[];
    }>('/api/v1/ai/search', {
      method: 'POST',
      body: JSON.stringify({ query, limit: 10 }),
    }),

  runCopilot: (prompt: string, budget?: number) =>
    apiRequest<CopilotResponse>('/api/v1/ai/procurement-copilot', {
      method: 'POST',
      body: JSON.stringify(budget ? { prompt, budget } : { prompt }),
    }),

  getFrequentlyBoughtTogether: () =>
    apiRequest<{ count: number; bundles: CrossShopBundle[] }>(
      '/api/v1/recommendations/frequently-bought-together',
    ),

  getRecommendationsForYou: () =>
    apiRequest<{
      companyId: string;
      behaviorEventsAnalyzed: number;
      recommendations: Array<{
        skuCode: string;
        shopId: string;
        categoryId: string;
        name: string;
        basePrice: number;
        moq: number;
        affinityScore: number;
        reason: string;
      }>;
    }>('/api/v1/recommendations/for-you'),

  // B2B Tenders
  listTenders: () => apiRequest<{ count: number; tenders: TenderItem[] }>('/api/v1/tenders'),

  getTenderDetail: (tenderId: string) =>
    apiRequest<{ tender: TenderItem; bids: TenderBidItem[] }>(
      `/api/v1/tenders/${encodeURIComponent(tenderId)}`,
    ),

  createTender: (payload: {
    title: string;
    category: string;
    targetQty: number;
    maxBudget: number;
    deliveryDeadline: string;
    requirements: string;
  }) =>
    apiRequest<{ tenderId: string; status: string; message: string; tender: TenderItem }>(
      '/api/v1/tenders',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  submitTenderBid: (
    tenderId: string,
    payload: {
      bidUnitPrice: number;
      totalBidAmount: number;
      warrantyMonths: number;
      deliveryDays: number;
      note: string;
    },
  ) =>
    apiRequest<{ bidId: string; status: string; message: string }>(
      `/api/v1/tenders/${encodeURIComponent(tenderId)}/bid`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  awardTender: (tenderId: string, shopId: string) =>
    apiRequest<{
      tenderId: string;
      status: string;
      awardedShopId: string;
      orderId: string;
      totalAmount: number;
      message: string;
    }>(`/api/v1/tenders/${encodeURIComponent(tenderId)}/award`, {
      method: 'POST',
      body: JSON.stringify({ shopId }),
    }),

  // In-App Chat
  getChatConversations: () =>
    apiRequest<{ count: number; conversations: ChatConversation[] }>('/api/v1/chat/conversations'),

  getChatMessages: (slugOrId: string, markRead = true) =>
    apiRequest<{ conversationId: string; messages: ChatMessage[] }>(
      `/api/v1/chat/conversations/${encodeURIComponent(slugOrId)}/messages?mark_read=${markRead}`,
    ),

  sendChatMessage: (payload: {
    shopId?: string;
    companyId?: string;
    messageText: string;
    skuRef?: string;
  }) =>
    apiRequest<{ message: ChatMessage }>('/api/v1/chat/messages', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Reviews & Support Tickets
  getProductReviews: (skuCode: string) =>
    apiRequest<{
      skuCode: string;
      reviewCount: number;
      averageRating: number;
      reviews: Array<{
        sku_code: string;
        company_id: string;
        order_id: string;
        rating: number;
        comment: string;
        created_at: number;
      }>;
    }>(`/api/v1/products/${encodeURIComponent(skuCode)}/reviews`),

  createProductReview: (orderId: string, payload: { skuCode: string; rating: number; comment: string }) =>
    apiRequest<{ message: string }>(`/api/v1/orders/${encodeURIComponent(orderId)}/reviews`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSupportTickets: () =>
    apiRequest<{ count: number; tickets: SupportTicketItem[] }>('/api/v1/support-tickets'),

  createSupportTicket: (
    orderId: string,
    payload: {
      shopId: string;
      type: 'DISPUTE_COMPLAINT' | 'DAMAGED_GOODS' | 'MISSING_ITEMS' | 'OTHER';
      description: string;
      evidenceImageUrl?: string;
      requestedRefundAmount: number;
    },
  ) =>
    apiRequest<{ ticketId: string; message: string }>(
      `/api/v1/orders/${encodeURIComponent(orderId)}/support-tickets`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  shopRespondTicket: (
    shopId: string,
    ticketId: string,
    payload: { shopResponse: string; agreeToRefund: boolean },
  ) =>
    apiRequest<{ ticket: SupportTicketItem; message: string }>(
      `/api/v1/shops/${encodeURIComponent(shopId)}/support-tickets/${encodeURIComponent(ticketId)}/respond`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    ),

  adminResolveTicket: (
    ticketId: string,
    payload: { decision: 'APPROVE_REFUND' | 'REJECT'; approvedRefundAmount: number; adminNote: string },
  ) =>
    apiRequest<{
      ticket: SupportTicketItem;
      walletRefund: { new_balance: number; txn_id: string } | null;
      message: string;
    }>(`/api/v1/admin/support-tickets/${encodeURIComponent(ticketId)}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Admin Operations
  adminListCompanies: () =>
    apiRequest<{
      count: number;
      companies: Array<{
        company_id: string;
        company_name: string;
        tax_code: string;
        kyb_status: string;
        credit_limit: number;
        used_credit: number;
        locked_credit: number;
        payment_terms: string;
      }>;
    }>('/api/v1/admin/companies'),

  adminUpdateCompanyCredit: (
    companyId: string,
    payload: { kybStatus?: string; creditLimit?: number; paymentTerms?: string },
  ) =>
    apiRequest<{ message: string }>(`/api/v1/admin/companies/${encodeURIComponent(companyId)}/credit`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  adminListShops: () =>
    apiRequest<{
      count: number;
      shops: Array<{
        shop_id: string;
        shop_name: string;
        tax_code: string;
        commission_rate: number;
        status: string;
        category: string;
      }>;
    }>('/api/v1/admin/shops'),

  adminUpdateShop: (shopId: string, payload: { status?: string; commissionRate?: number }) =>
    apiRequest<{ message: string }>(`/api/v1/admin/shops/${encodeURIComponent(shopId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  adminListSettlements: () =>
    apiRequest<{
      count: number;
      summary: {
        totalGross: number;
        totalCommission: number;
        totalDisputeDeduction: number;
        totalNetPayout: number;
      };
      settlements: SettlementItem[];
    }>('/api/v1/admin/settlements'),

  adminPayoutSettlement: (settlementId: string) =>
    apiRequest<{ payoutReference: string; message: string }>(
      `/api/v1/admin/settlements/${encodeURIComponent(settlementId)}/payout`,
      { method: 'POST' },
    ),

  // Admin Cloud Ops: Chaos, Athena SQL, Saga Trace (Person A contract)
  adminGetFaultInjection: () =>
    apiRequest<{ mode: string; availableModes: string[] }>('/api/v1/admin/demo/fault-injection'),

  adminSetFaultInjection: (mode: string) =>
    apiRequest<{ mode: string; message: string }>('/api/v1/admin/demo/fault-injection', {
      method: 'POST',
      body: JSON.stringify({ mode }),
    }),

  adminGetSampleAthenaQueries: () =>
    apiRequest<{ queries: Array<{ id: string; title: string; query: string }> }>(
      '/api/v1/admin/analytics/sample-queries',
    ),

  adminRunAthenaQuery: (query: string) =>
    apiRequest<{
      queryExecutionId: string;
      mode: string;
      executionTimeMs: number;
      dataScannedMb: number;
      rowCount: number;
      results: Array<Record<string, unknown>>;
    }>('/api/v1/admin/analytics/athena-query', {
      method: 'POST',
      body: JSON.stringify({ query }),
    }),

  getSagaTrace: (orderId: string) =>
    apiRequest<{
      orderId: string;
      status?: string;
      orderStatus?: string;
      steps: Array<Record<string, unknown>>;
    }>(`/api/v1/sagas/${encodeURIComponent(orderId)}/trace`),

  // === Phase B1.2: Real Auth, Financial Flows, Profile, Buyer Notifications & Dashboards ===
  authLogin: (email: string, password: string) =>
    apiRequest<AuthTokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  authRegisterBuyer: (payload: RegisterBuyerInput) =>
    apiRequest<AuthTokenResponse & { message: string }>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  authRegisterShop: (payload: Record<string, unknown>) =>
    apiRequest<AuthTokenResponse & { shop: Record<string, unknown>; message: string }>(
      '/api/v1/auth/register-shop',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  authMe: () => apiRequest<{ user: AuthUserProfile }>('/api/v1/auth/me'),

  authChangePassword: (currentPassword: string, newPassword: string) =>
    apiRequest<{ ok: boolean; message: string }>('/api/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ currentPassword, newPassword }),
    }),

  walletTopupInit: (amount: number) =>
    apiRequest<{
      topupId: string;
      companyId: string;
      amount: number;
      status: string;
      vietqr: VietQRPayload;
    }>('/api/v1/wallet/topup/init', {
      method: 'POST',
      body: JSON.stringify({ amount }),
    }),

  walletTopupConfirm: (topupId: string, gatewayRef?: string) =>
    apiRequest<{
      topupId: string;
      companyId: string;
      amount: number;
      newBalance: number;
      status: string;
      txnId?: string;
    }>('/api/v1/wallet/topup/confirm', {
      method: 'POST',
      body: JSON.stringify({ topupId, gatewayRef }),
    }),

  repayCreditInit: (amount: number) =>
    apiRequest<{
      repayId: string;
      companyId: string;
      amount: number;
      usedCredit: number;
      status: string;
      vietqr: VietQRPayload;
    }>('/api/v1/wallet/repay-credit/init', {
      method: 'POST',
      body: JSON.stringify({ amount }),
    }),

  repayCredit: (payload: {
    paymentMethod: 'WALLET' | 'VIETQR';
    amount?: number;
    repayId?: string;
    gatewayRef?: string;
  }) =>
    apiRequest<{
      companyId: string;
      paymentMethod: string;
      repaidAmount: number;
      creditLimit: number;
      usedCredit: number;
      lockedCredit: number;
      availableCredit: number;
      walletBalance: number;
      status: string;
    }>('/api/v1/wallet/repay-credit', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listOrders: (params?: {
    companyId?: string;
    status?: string;
    search?: string;
    page?: number;
    pageSize?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.companyId) qs.set('companyId', params.companyId);
    if (params?.status) qs.set('status', params.status);
    if (params?.search) qs.set('search', params.search);
    if (params?.page) qs.set('page', String(params.page));
    if (params?.pageSize) qs.set('pageSize', String(params.pageSize));
    const q = qs.toString();
    return apiRequest<{
      orders: Array<Record<string, unknown>>;
      items: Array<Record<string, unknown>>;
      count: number;
      pagination: PaginationMeta;
    }>(`/api/v1/orders${q ? `?${q}` : ''}`);
  },

  cancelOrder: (orderId: string, reason: string) =>
    apiRequest<{
      ok: boolean;
      orderId: string;
      orderStatus: string;
      reason: string;
      notifiedShops: string[];
    }>(`/api/v1/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  getOrderInvoices: (orderId: string) =>
    apiRequest<{
      orderId: string;
      orderStatus: string;
      buyer: Record<string, unknown>;
      invoices: Array<Record<string, unknown>>;
    }>(`/api/v1/orders/${encodeURIComponent(orderId)}/invoices`),

  listAddresses: () =>
    apiRequest<{ companyId: string; addresses: CompanyAddress[]; count: number }>(
      '/api/v1/profile/addresses',
    ),

  createAddress: (payload: {
    label: string;
    recipientName: string;
    phone: string;
    addressLine: string;
    isDefault: boolean;
  }) =>
    apiRequest<{ address: CompanyAddress }>('/api/v1/profile/addresses', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateAddress: (
    addressId: string,
    payload: {
      label: string;
      recipientName: string;
      phone: string;
      addressLine: string;
      isDefault: boolean;
    },
  ) =>
    apiRequest<{ address: CompanyAddress }>(
      `/api/v1/profile/addresses/${encodeURIComponent(addressId)}`,
      {
        method: 'PUT',
        body: JSON.stringify(payload),
      },
    ),

  deleteAddress: (addressId: string) =>
    apiRequest<{ ok: boolean; addressId: string }>(
      `/api/v1/profile/addresses/${encodeURIComponent(addressId)}`,
      { method: 'DELETE' },
    ),

  getInvoiceInfo: () => apiRequest<{ invoiceInfo: InvoiceProfile }>('/api/v1/profile/invoice-info'),

  updateInvoiceInfo: (payload: {
    companyName: string;
    taxCode: string;
    taxAddress: string;
    invoiceEmail: string;
  }) =>
    apiRequest<{ invoiceInfo: InvoiceProfile }>('/api/v1/profile/invoice-info', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  listBuyerNotifications: (page = 1, pageSize = 10) =>
    apiRequest<{
      companyId: string;
      unreadCount: number;
      notifications: BuyerNotification[];
      items: BuyerNotification[];
      pagination: PaginationMeta;
    }>(`/api/v1/notifications?page=${page}&pageSize=${pageSize}`),

  markBuyerNotificationRead: (notifId: string) =>
    apiRequest<{ ok: boolean; unreadCount: number }>(
      `/api/v1/notifications/${encodeURIComponent(notifId)}/read`,
      { method: 'PATCH' },
    ),

  markAllBuyerNotificationsRead: () =>
    apiRequest<{ ok: boolean; markedCount: number; unreadCount: number }>(
      '/api/v1/notifications/read-all',
      { method: 'PATCH' },
    ),

  adminDashboardSummary: () =>
    apiRequest<AdminDashboardSummary>('/api/v1/admin/dashboard/summary'),

  sellerDashboardSummary: () =>
    apiRequest<SellerDashboardSummary>('/api/v1/seller/dashboard/summary'),
};

export interface PaginationMeta {
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  hasPrev: boolean;
  hasNext: boolean;
}

export interface VietQRPayload {
  orderId: string;
  purpose?: string;
  bankId: string;
  bankName: string;
  accountNo: string;
  accountName: string;
  amount: number;
  memo: string;
  vietqrUrl: string;
  createdAt: number;
  expiresAt: number;
}

export interface AuthUserProfile {
  userId: string;
  email: string;
  fullName: string;
  role: string;
  companyId: string;
  companyName: string;
  kybStatus: string;
  autoApproveLimit: number | null;
  shopId: string | null;
  shopName: string | null;
  shopStatus: string | null;
  creditLimit: number;
  availableCredit: number;
  walletBalance: number;
  rewardPoints: number;
  membershipTier: string;
}

export interface AuthTokenResponse {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
  user: AuthUserProfile;
}

export interface RegisterBuyerInput {
  fullName: string;
  email: string;
  password: string;
  companyName: string;
  taxCode: string;
  address?: string;
  phone?: string;
}

export interface CompanyAddress {
  address_id: string;
  company_id: string;
  label: string;
  recipient_name: string;
  phone: string;
  address_line: string;
  is_default: boolean;
}

export interface InvoiceProfile {
  company_id: string;
  company_name: string;
  tax_code: string;
  tax_address: string;
  invoice_email: string;
}

export interface BuyerNotification {
  notification_id: string;
  company_id: string;
  notif_type: string;
  ref_id?: string | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: number;
}

export interface AdminDashboardSummary {
  totalGmv: number;
  totalCommission: number;
  totalOrders: number;
  confirmedOrders: number;
  pendingKybCount: number;
  pendingShopsCount: number;
  pendingProductsCount: number;
  openDisputesCount: number;
  pendingPayoutCount: number;
  pendingPayoutAmount: number;
}

export interface SellerDashboardSummary {
  shopId: string;
  shopName: string;
  shopStatus: string;
  pendingOrdersCount: number;
  inTransitOrdersCount: number;
  deliveredOrdersCount: number;
  totalRevenue: number;
  pendingSettlementAmount: number;
  paidOutAmount: number;
  totalProductsCount: number;
  pendingProductApprovalsCount: number;
  unreadNotificationsCount: number;
}
