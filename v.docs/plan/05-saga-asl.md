# 05 — Saga: Amazon States Language và Idempotency

## 1. Nguyên tắc thiết kế ASL

| Nguyên tắc | Cách làm |
|---|---|
| Giữ ngữ cảnh khi lỗi | **Mọi** `Catch` đặt `ResultPath: "$.error"`. Nếu không, lỗi ghi đè input và mất `orderId`, `sagaId`, `reservationIds` |
| Giữ kết quả từng bước | Dùng `ResultSelector` + `ResultPath: "$.<tên>"` thay vì ghi đè toàn bộ |
| Phân loại lỗi | Lỗi hạ tầng tạm thời thì Retry có Full Jitter; lỗi nghiệp vụ thì `MaxAttempts: 0` rồi Catch ngay |
| `States.ALL` | Không bắt `States.DataLimitExceeded` và `States.Runtime`. `DataLimitExceeded` phải khai báo tường minh |
| Standard Workflow | Cần `.waitForTaskToken` và lịch sử 90 ngày |

## 2. Chính sách Retry mẫu

```json
"Retry": [
  {
    "ErrorEquals": ["OutOfStockError", "OptimisticLockConflict", "CreditLimitExceededError",
                    "PaymentDeclinedError", "SimulatedHoldError", "SimulatedPayError", "SimulatedShipError"],
    "MaxAttempts": 0
  },
  {
    "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException",
                    "Lambda.TooManyRequestsException", "States.Timeout"],
    "IntervalSeconds": 2,
    "MaxAttempts": 3,
    "BackoffRate": 2.0,
    "MaxDelaySeconds": 8,
    "JitterStrategy": "FULL"
  }
]
```

Lưu ý: `OptimisticLockConflict` được xử lý **bên trong Lambda T2** (đọc lại tồn kho rồi thử lại một vài lần). Nếu vẫn thất bại thì mới ném lỗi ra ngoài để vào Catch.

## 3. Định nghĩa State Machine `CheckoutSaga` (JSONPath, rút gọn)

Dùng placeholder `${...}` để thay bằng ARN thật khi triển khai (SAM `DefinitionSubstitutions`).

```json
{
  "Comment": "OfficeHub Checkout Saga (Orchestration)",
  "StartAt": "ValidateOrderInput",
  "States": {

    "ValidateOrderInput": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${ValidateOrderFn}", "Payload.$": "$" },
      "ResultSelector": { "validated.$": "$.Payload" },
      "ResultPath": "$.validate",
      "Retry": [
        { "ErrorEquals": ["ValidationError", "CompanySuspendedError"], "MaxAttempts": 0 },
        { "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "States.Timeout"],
          "IntervalSeconds": 2, "MaxAttempts": 3, "BackoffRate": 2.0, "MaxDelaySeconds": 8, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "FailValidation" } ],
      "Next": "CreatePendingOrder"
    },

    "CreatePendingOrder": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${CreatePendingOrderFn}", "Payload.$": "$" },
      "ResultSelector": { "status.$": "$.Payload.status" },
      "ResultPath": "$.pendingOrder",
      "Retry": [
        { "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "States.Timeout"],
          "IntervalSeconds": 2, "MaxAttempts": 3, "BackoffRate": 2.0, "MaxDelaySeconds": 8, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "FailCreateOrder" } ],
      "Next": "HoldInventoryItems"
    },

    "HoldInventoryItems": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${HoldInventoryFn}", "Payload.$": "$" },
      "ResultSelector": { "reservationIds.$": "$.Payload.reservationIds" },
      "ResultPath": "$.hold",
      "Retry": [
        { "ErrorEquals": ["OutOfStockError", "OptimisticLockConflict", "SimulatedHoldError"], "MaxAttempts": 0 },
        { "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "States.Timeout"],
          "IntervalSeconds": 2, "MaxAttempts": 3, "BackoffRate": 2.0, "MaxDelaySeconds": 8, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "CancelOrder" } ],
      "Next": "PaymentRouter"
    },

    "PaymentRouter": {
      "Type": "Choice",
      "Choices": [
        { "Variable": "$.paymentMethod", "StringEquals": "ONLINE", "Next": "WaitOnlinePayment" }
      ],
      "Default": "ProcessPaymentOrCredit"
    },

    "WaitOnlinePayment": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke.waitForTaskToken",
      "Parameters": {
        "FunctionName": "${InitiateOnlinePaymentFn}",
        "Payload": { "orderId.$": "$.orderId", "amount.$": "$.totalAmount", "taskToken.$": "$$.Task.Token" }
      },
      "TimeoutSeconds": 900,
      "ResultPath": "$.payment",
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "ReleaseInventoryHold" } ],
      "Next": "CreateShipmentOrders"
    },

    "ProcessPaymentOrCredit": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${ProcessPaymentFn}", "Payload.$": "$" },
      "ResultSelector": { "txnId.$": "$.Payload.txnId", "status.$": "$.Payload.status" },
      "ResultPath": "$.payment",
      "Retry": [
        { "ErrorEquals": ["CreditLimitExceededError", "PaymentDeclinedError", "SimulatedPayError"], "MaxAttempts": 0 },
        { "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "States.Timeout"],
          "IntervalSeconds": 2, "MaxAttempts": 3, "BackoffRate": 2.0, "MaxDelaySeconds": 8, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "ReleaseInventoryHold" } ],
      "Next": "CreateShipmentOrders"
    },

    "CreateShipmentOrders": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${CreateShipmentFn}", "Payload.$": "$" },
      "ResultSelector": { "shipmentIds.$": "$.Payload.shipmentIds" },
      "ResultPath": "$.shipments",
      "Retry": [
        { "ErrorEquals": ["ShippingUnavailableError", "SimulatedShipError"], "MaxAttempts": 0 },
        { "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "States.Timeout"],
          "IntervalSeconds": 2, "MaxAttempts": 3, "BackoffRate": 2.0, "MaxDelaySeconds": 8, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "RefundOrUnlockCredit" } ],
      "Next": "ConfirmOrderAndNotify"
    },

    "ConfirmOrderAndNotify": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${ConfirmOrderFn}", "Payload.$": "$" },
      "ResultPath": "$.confirm",
      "Retry": [
        { "ErrorEquals": ["States.ALL"], "IntervalSeconds": 2, "MaxAttempts": 5, "BackoffRate": 2.0, "MaxDelaySeconds": 30, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "NotifyViaDLQ" } ],
      "End": true
    },

    "NotifyViaDLQ": {
      "Type": "Task",
      "Resource": "arn:aws:states:::sqs:sendMessage",
      "Parameters": { "QueueUrl": "${NotifyDlqUrl}", "MessageBody.$": "States.JsonToString($)" },
      "End": true
    },

    "RefundOrUnlockCredit": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${RefundOrUnlockFn}", "Payload.$": "$" },
      "ResultPath": "$.c3",
      "Retry": [
        { "ErrorEquals": ["States.ALL"], "IntervalSeconds": 2, "MaxAttempts": 4, "BackoffRate": 2.0, "MaxDelaySeconds": 20, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.compError", "Next": "MarkManualRecovery" } ],
      "Next": "ReleaseInventoryHold"
    },

    "ReleaseInventoryHold": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${ReleaseHoldFn}", "Payload.$": "$" },
      "ResultPath": "$.c2",
      "Retry": [
        { "ErrorEquals": ["States.ALL"], "IntervalSeconds": 2, "MaxAttempts": 4, "BackoffRate": 2.0, "MaxDelaySeconds": 20, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.compError", "Next": "MarkManualRecovery" } ],
      "Next": "CancelOrder"
    },

    "CancelOrder": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": { "FunctionName": "${CancelOrderFn}", "Payload.$": "$" },
      "ResultPath": "$.c1",
      "Retry": [
        { "ErrorEquals": ["States.ALL"], "IntervalSeconds": 2, "MaxAttempts": 4, "BackoffRate": 2.0, "MaxDelaySeconds": 20, "JitterStrategy": "FULL" }
      ],
      "Catch": [ { "ErrorEquals": ["States.ALL"], "ResultPath": "$.compError", "Next": "MarkManualRecovery" } ],
      "Next": "SagaFailed"
    },

    "MarkManualRecovery": {
      "Type": "Task",
      "Resource": "arn:aws:states:::sqs:sendMessage",
      "Parameters": { "QueueUrl": "${RecoveryDlqUrl}", "MessageBody.$": "States.JsonToString($)" },
      "ResultPath": "$.dlq",
      "Next": "ManualRecoveryFail"
    },

    "SagaFailed":         { "Type": "Fail", "Error": "SagaCompensated",       "Cause": "Order cancelled after compensation" },
    "ManualRecoveryFail": { "Type": "Fail", "Error": "ManualRecoveryRequired", "Cause": "Compensation failed, sent to DLQ" },
    "FailValidation":     { "Type": "Fail", "Error": "ValidationFailed",       "Cause": "Input validation failed" },
    "FailCreateOrder":    { "Type": "Fail", "Error": "CreateOrderFailed",      "Cause": "Could not create pending order" }
  }
}
```

Ghi chú khi bảo vệ:
- `ReleaseInventoryHold` sau T3 lỗi **không** cần C3 vì chưa thu tiền/khóa nợ thành công. Sau T4 lỗi thì phải chạy C3 trước.
- Lambda `CancelOrder` đặt trạng thái cuối `CANCELLED_OUT_OF_STOCK` hoặc `CANCELLED_COMPENSATED` tùy `$.error`.
- Lambda `ConfirmOrderAndNotify` (T5): Phát sự kiện `order.confirmed` lên **Amazon EventBridge**, kích hoạt chuông reo tức thời cho 3 shop và gửi email thông báo.
- Bước C3 (`RefundOrUnlockCredit`): Hỗ trợ phân nhánh hoàn trả — nếu thanh toán qua Ví sàn thì hoàn tiền ngay lập tức vào `Customer_Wallets`; nếu Net-30 thì giảm `locked_credit`; nếu VietQR thì ghi nhận giao dịch bồi hoàn.
- Lambda `MarkManualRecovery` cập nhật trạng thái `MANUAL_RECOVERY_REQUIRED` trước khi đẩy message vào Amazon SQS DLQ.
- Mỗi Lambda ghi một dòng vào `Saga_Execution_Logs` (STARTED/SUCCEEDED/FAILED) để Saga Inspector hiển thị.

## 4. Idempotency với Powertools for AWS Lambda (Python)

```python
from aws_lambda_powertools.utilities.idempotency import (
    DynamoDBPersistenceLayer, idempotent_function, IdempotencyConfig
)

persistence = DynamoDBPersistenceLayer(table_name="Idempotency_Records")

config = IdempotencyConfig(
    event_key_jmespath="[companyId, orderId, stepName]",
    expires_after_seconds=3600,
)

@idempotent_function(
    data_keyword_argument="payload",
    persistence_store=persistence,
    config=config,
)
def hold_inventory(payload: dict):
    # trừ kho bằng TransactWriteItems, trả về dict serializable
    return {"reservationIds": [...]}

def handler(event, context):
    config.register_lambda_context(context)
    return hold_inventory(payload=event)
```

| Trạng thái bản ghi | Hành vi |
|---|---|
| Chưa có | Tạo `IN_PROGRESS`, chạy logic, lưu kết quả, đổi `COMPLETED` |
| `COMPLETED` | Trả ngay kết quả đã lưu, **không** chạy lại |
| `IN_PROGRESS` chưa hết hạn | Từ chối (`IdempotencyAlreadyInProgressError`) |
| `IN_PROGRESS` đã hết hạn | Cho phép chạy lại |

Idempotency cho webhook dùng khóa `gatewayRef` thay vì `[companyId, orderId, stepName]`.

## 5. Đọc phiếu giữ hàng đúng cách (TTL)

TTL xóa bất đồng bộ, có thể trễ tới 48 giờ. Vì vậy:

```python
now = int(time.time())  # Unix giây, KHÔNG phải mili-giây
valid = [h for h in holds if h["status"] == "HELD" and h["expires_at"] > now]
```

Job đối soát (EventBridge Scheduler mỗi 5–15 phút) quét GSI `status#expires_at`, với phiếu `HELD` đã quá hạn thì nhả `available_qty` và đặt `RELEASED`.

## 6. Mẫu log JSON

```json
{ "level": "ERROR", "sagaId": "S-9f3c", "orderId": "O-20261129-0001",
  "step": "CreateShipmentOrders", "error": "SimulatedShipError", "message": "Shipping failed, start compensation" }
```

Truy vết bằng CloudWatch Logs Insights:

```
fields @timestamp, step, level, error
| filter orderId = "O-20261129-0001"
| sort @timestamp asc
```
