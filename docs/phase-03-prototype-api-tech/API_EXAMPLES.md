# ZARVA — API EXAMPLES

**Project:** Zarva — Gold Shop Management & Accounting System  
**Document:** API Examples  
**Version:** 1.0  
**Status:** Phase 3 Submission — Ready for Team Review  
**Related Document:** API_CONTRACT.md  
**Last Updated:** November 2026

---

## 1. Purpose

This document provides practical request and response examples for the Zarva REST API.

All examples follow the endpoint definitions, field names, data formats, and business rules specified in `API_CONTRACT.md`.

These examples are intended to help frontend and backend developers integrate with the API consistently.

**Important conventions:**

- Base URL: `/api/v1/`
- Request and response format: JSON
- Authentication: JWT Bearer Token
- Money unit: Toman
- Weight unit: Gram
- Weight and monetary values use decimal strings.
- Purity is an integer representing parts per thousand.
- The backend is responsible for all financial calculations.
- Example IDs and tokens are illustrative.

---

## 2. Authentication

### 2.1 Login

**POST** `/api/v1/auth/login/`

Request:

```json
{
  "username": "shop_owner",
  "password": "example_password"
}
```

Response — 200 OK:

```json
{
  "data": {
    "access": "<access_token>",
    "refresh": "<refresh_token>",
    "user": {
      "id": 1,
      "username": "shop_owner",
      "full_name": "Shop Owner",
      "role": "OWNER"
    }
  }
}
```

The frontend should store the tokens according to the application's security policy and use the access token for protected requests.

### 2.2 Accessing a Protected Endpoint

Example:

**GET** `/api/v1/auth/me/`

Headers:

```http
Authorization: Bearer <access_token>
```

Response — 200 OK:

```json
{
  "data": {
    "id": 1,
    "username": "shop_owner",
    "full_name": "Shop Owner",
    "role": "OWNER"
  }
}
```

### 2.3 Refresh Token

**POST** `/api/v1/auth/refresh/`

Request:

```json
{
  "refresh": "<refresh_token>"
}
```

Response — 200 OK:

```json
{
  "data": {
    "access": "<new_access_token>"
  }
}
```

### 2.4 Logout

**POST** `/api/v1/auth/logout/`

Request:

```json
{
  "refresh": "<refresh_token>"
}
```

Response — 204 No Content.

The backend must revoke or blacklist the refresh token. The frontend must discard both tokens.

---

## 3. Parties

### 3.1 Create a Customer

**POST** `/api/v1/parties/`

Headers:

```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

Request:

```json
{
  "full_name": "Ali Ahmadi",
  "phone": "09120000000",
  "national_id": null,
  "notes": "Regular customer"
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 1,
    "full_name": "Ali Ahmadi",
    "phone": "09120000000",
    "national_id": null,
    "notes": "Regular customer"
  }
}
```

### 3.2 List Customers and Suppliers

**GET** `/api/v1/parties/?type=CUSTOMER&page=1&page_size=20`

Headers:

```http
Authorization: Bearer <access_token>
```

Response — 200 OK:

```json
{
  "data": [
    {
      "id": 1,
      "full_name": "Ali Ahmadi",
      "phone": "09120000000",
      "party_type": "CUSTOMER",
      "created_at": "2026-11-12T10:00:00Z"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 1,
    "total_pages": 1
  }
}
```

### 3.3 Retrieve a Party

**GET** `/api/v1/parties/1/`

Headers:

```http
Authorization: Bearer <access_token>
```

The response uses the standard single-resource format defined by the API contract.

### 3.4 Update a Party

**PATCH** `/api/v1/parties/1/`

Request:

```json
{
  "phone": "09121111111",
  "notes": "Updated customer information"
}
```

Only permitted editable fields may be updated.

---

## 4. Products and Inventory

### 4.1 Create a Product

**POST** `/api/v1/products/`

Request:

```json
{
  "name": "Gold Ring",
  "category": "NEW_GOLD",
  "purity": 750,
  "weight_grams": "5.250",
  "quantity": 1,
  "description": "18-karat gold ring"
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 1,
    "name": "Gold Ring",
    "category": "NEW_GOLD",
    "purity": 750,
    "weight_grams": "5.250",
    "quantity": 1
  }
}
```

### 4.2 List Products

**GET** `/api/v1/products/?category=NEW_GOLD&purity=750`

Response — 200 OK:

```json
{
  "data": [
    {
      "id": 1,
      "name": "Gold Ring",
      "category": "NEW_GOLD",
      "purity": 750,
      "weight_grams": "5.250",
      "quantity": 1,
      "available_quantity": 1,
      "is_active": true
    }
  ]
}
```

### 4.3 Retrieve Inventory Summary

**GET** `/api/v1/inventory/summary/`

Response — 200 OK:

```json
{
  "data": {
    "total_items": 120,
    "total_weight_grams": "850.500",
    "categories": [
      {
        "category": "NEW_GOLD",
        "quantity": 80,
        "weight_grams": "500.000"
      },
      {
        "category": "USED_GOLD",
        "quantity": 40,
        "weight_grams": "350.500"
      }
    ]
  }
}
```

### 4.4 Retrieve Inventory Movements

**GET** `/api/v1/inventory/movements/?product_id=1&movement_type=PURCHASE`

Each movement must reference its source transaction where applicable.

### 4.5 Create an Inventory Adjustment

**POST** `/api/v1/inventory/adjustments/`

Request:

```json
{
  "product_id": 1,
  "movement_type": "ADJUSTMENT",
  "quantity_change": -1,
  "weight_change_grams": "-5.250",
  "reason": "Physical inventory correction"
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 12,
    "product_id": 1,
    "movement_type": "ADJUSTMENT",
    "quantity_change": -1,
    "weight_change_grams": "-5.250"
  }
}
```

Inventory adjustments require appropriate permissions and a recorded reason.

---

## 5. Purchase Workflow

### 5.1 Create a Purchase Draft

**POST** `/api/v1/purchases/`

Request:

```json
{
  "party_id": 1,
  "invoice_date": "2026-11-12",
  "items": [
    {
      "description": "Used Gold Necklace",
      "category": "USED_GOLD",
      "purity": 750,
      "weight_grams": "10.500",
      "quantity": 1,
      "unit_price_toman": "8000000"
    }
  ],
  "notes": "Gold purchased from customer"
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 101,
    "invoice_number": "PUR-000101",
    "status": "DRAFT",
    "grand_total_toman": "84000000"
  }
}
```

A newly created draft must not affect inventory or account balances.

### 5.2 Retrieve a Purchase

**GET** `/api/v1/purchases/101/`

The response contains the purchase details and its current status.

### 5.3 Update a Purchase Draft

**PATCH** `/api/v1/purchases/101/`

Example request:

```json
{
  "notes": "Updated purchase note"
}
```

Only DRAFT purchases may be updated.

### 5.4 Finalize a Purchase

**POST** `/api/v1/purchases/101/finalize/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: purchase-finalize-101
Content-Type: application/json
```

Request:

```json
{
  "confirm": true
}
```

Response — 200 OK:

```json
{
  "data": {
    "id": 101,
    "status": "FINALIZED",
    "invoice_number": "PUR-000101",
    "finalized_at": "2026-11-12T10:30:00Z"
  }
}
```

Finalization must atomically update inventory, create relevant account entries, save calculation snapshots, and record the audit event.

---

## 6. Sales Workflow

### 6.1 Create a Sales Draft

**POST** `/api/v1/sales/`

Request:

```json
{
  "party_id": 1,
  "invoice_date": "2026-11-12",
  "items": [
    {
      "product_id": 1,
      "description": "Gold Ring",
      "purity": 750,
      "weight_grams": "5.250",
      "quantity": 1,
      "wage_percent": "7.00",
      "tax_percent": "10.00",
      "profit_percent": "7.00"
    }
  ],
  "pricing_snapshot": {
    "gold_price_per_gram_toman": "8500000",
    "reference_purity": 750
  },
  "notes": ""
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 201,
    "invoice_number": "SAL-000201",
    "status": "DRAFT",
    "grand_total_toman": "0"
  }
}
```

The backend is responsible for calculating invoice totals. Client-provided totals must never be trusted.

### 6.2 Sales Calculation Example

This example uses the initial configurable calculation model in `API_CONTRACT.md`.

Input values:

- Weight: 5.250 grams
- Gold price: 8,500,000 Toman per gram
- Wage: 7%
- Tax: 10%
- Profit: 7%

Step 1 — Base Amount:

```text
5.250 × 8,500,000 = 44,625,000 Toman
```

Step 2 — After Wage:

```text
44,625,000 × 1.07 = 47,748,750 Toman
```

Step 3 — After Tax:

```text
47,748,750 × 1.10 = 52,523,625 Toman
```

Step 4 — Final Amount:

```text
52,523,625 × 1.07 = 56,200,278.75 Toman
```

Therefore, the illustrative final amount before any configured rounding is:

```text
56,200,278.75 Toman
```

**Important:** This is a mathematical illustration of the initial configurable formula, not a legal tax calculation. The applicable tax base, purity conversion, and rounding rules must be confirmed with the shop owner/accountant.

### 6.3 Retrieve a Sale

**GET** `/api/v1/sales/201/`

### 6.4 Update a Sales Draft

**PATCH** `/api/v1/sales/201/`

Only DRAFT sales may be updated.

### 6.5 Finalize a Sale

**POST** `/api/v1/sales/201/finalize/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: sale-finalize-201
Content-Type: application/json
```

Request:

```json
{
  "confirm": true
}
```

Response — 200 OK:

```json
{
  "data": {
    "id": 201,
    "status": "FINALIZED",
    "invoice_number": "SAL-000201",
    "subtotal_toman": "44625000",
    "grand_total_toman": "56200278.75",
    "finalized_at": "2026-11-12T11:00:00Z"
  }
}
```

The total in this example follows the illustrative calculation above. Actual totals depend on the configured calculation policy and rounding rules.

Finalization must validate stock availability and atomically create inventory movements, account entries, pricing snapshots, and audit events.

---

## 7. Invoice Reversal

Finalized invoices cannot be silently edited or deleted.

### 7.1 Reverse a Purchase

**POST** `/api/v1/purchases/101/reverse/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: purchase-reverse-101
Content-Type: application/json
```

Request:

```json
{
  "reason": "Incorrect invoice"
}
```

The response contains the updated invoice status and reversal reference.

### 7.2 Reverse a Sale

**POST** `/api/v1/sales/201/reverse/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: sale-reverse-201
Content-Type: application/json
```

Request:

```json
{
  "reason": "Incorrect invoice"
}
```

Reversal creates compensating inventory and account ledger entries. The original invoice and its audit history remain available.

---

## 8. Payments

### 8.1 Create a Payment

**POST** `/api/v1/payments/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: payment-301
Content-Type: application/json
```

Request:

```json
{
  "party_id": 1,
  "invoice_id": 201,
  "direction": "RECEIVED",
  "amount_toman": "20000000",
  "payment_method": "CASH",
  "payment_date": "2026-11-12",
  "description": "Partial payment"
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 301,
    "party_id": 1,
    "invoice_id": 201,
    "direction": "RECEIVED",
    "amount_toman": "20000000",
    "payment_method": "CASH"
  }
}
```

The invoice total and paid amount must be stored and displayed separately.

### 8.2 List Payments

**GET** `/api/v1/payments/`

The response uses the standard collection format.

---

## 9. Party Balances and Ledger

### 9.1 Retrieve a Party Balance

**GET** `/api/v1/parties/1/balance/`

Response — 200 OK:

```json
{
  "data": {
    "party_id": 1,
    "money": {
      "receivable_from_party_toman": "5000000",
      "payable_to_party_toman": "0"
    },
    "gold": [
      {
        "purity": 750,
        "gold_owed_by_party_grams": "2.500",
        "gold_owed_to_party_grams": "0.000"
      }
    ]
  }
}
```

Money balances and gold balances are separate.

Gold balances with different purities must not be combined without an explicit conversion rule.

### 9.2 Retrieve a Party Ledger

**GET** `/api/v1/parties/1/ledger/`

The ledger returns chronological financial and gold transactions, source references, and running balances.

---

## 10. Reports

### 10.1 Dashboard Summary

**GET** `/api/v1/reports/dashboard/`

Response — 200 OK:

```json
{
  "data": {
    "today_sales_toman": "0",
    "today_purchases_toman": "0",
    "inventory_weight_grams": "0.000",
    "receivables_toman": "0",
    "payables_toman": "0"
  }
}
```

### 10.2 Sales Report

**GET** `/api/v1/reports/sales/?date_from=2026-11-01&date_to=2026-11-30`

### 10.3 Purchases Report

**GET** `/api/v1/reports/purchases/?date_from=2026-11-01&date_to=2026-11-30`

Reports must include only authorized shop data and finalized transactions unless otherwise specified.

---

## 11. Error Response Examples

All API errors follow the standard error response structure defined in `API_CONTRACT.md`.

### 11.1 Validation Error — 400 Bad Request

Example: missing required weight.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The submitted data is invalid.",
    "details": {
      "weight_grams": [
        "This field is required."
      ]
    }
  }
}
```

### 11.2 Authentication Error — 401 Unauthorized

Example: missing or invalid access token.

```json
{
  "error": {
    "code": "AUTHENTICATION_REQUIRED",
    "message": "Authentication is required.",
    "details": {}
  }
}
```

### 11.3 Permission Error — 403 Forbidden

Example: a user attempts an action they are not authorized to perform.

```json
{
  "error": {
    "code": "PERMISSION_DENIED",
    "message": "You do not have permission to perform this action.",
    "details": {}
  }
}
```

### 11.4 Not Found — 404 Not Found

Example: requesting a resource that does not exist or is not accessible within the user's authorized shop.

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "The requested resource was not found.",
    "details": {}
  }
}
```

### 11.5 Business Rule Conflict — 409 Conflict

Example: attempting to finalize an invoice that has already been finalized.

```json
{
  "error": {
    "code": "BUSINESS_RULE_CONFLICT",
    "message": "The invoice cannot be finalized in its current state.",
    "details": {
      "status": [
        "Only DRAFT invoices can be finalized."
      ]
    }
  }
}
```

### 11.6 Insufficient Stock — 422 Unprocessable Entity

Example: attempting to sell more stock than is available.

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "There is not enough available inventory to complete this sale.",
    "details": {
      "product_id": [
        "Available quantity is insufficient."
      ]
    }
  }
}
```

The specific error codes above are proposed examples. The backend implementation team must agree on and document the final error-code catalog.

---

## 12. Idempotency Example

Critical POST operations use the `Idempotency-Key` header.

Example:

```http
POST /api/v1/payments/
Authorization: Bearer <access_token>
Idempotency-Key: payment-301
Content-Type: application/json
```

Request body:

```json
{
  "party_id": 1,
  "invoice_id": 201,
  "direction": "RECEIVED",
  "amount_toman": "20000000",
  "payment_method": "CASH",
  "payment_date": "2026-11-12",
  "description": "Partial payment"
}
```

Expected behavior:

1. The first request creates the payment and returns HTTP 201.
2. Repeating the same request with the same key and same payload must not create another payment.
3. The server returns the original result for a repeated request.
4. Reusing the same key with a different payload returns HTTP 409 Conflict.

Example conflict response:

```json
{
  "error": {
    "code": "IDEMPOTENCY_KEY_CONFLICT",
    "message": "This idempotency key has already been used with a different request payload.",
    "details": {}
  }
}
```

---

## 13. Important Frontend Integration Rules

The frontend team must follow these rules:

1. Send the access token in the `Authorization` header for protected endpoints.
2. Use the API's exact field names and JSON structures.
3. Send weight and money values as decimal strings.
4. Never calculate or overwrite authoritative invoice totals on the client.
5. Treat backend responses as the source of truth.
6. Show validation errors returned by the backend next to the relevant form fields where possible.
7. Distinguish between DRAFT, FINALIZED, and REVERSED invoices.
8. Do not allow finalized invoices to be silently edited or deleted.
9. Use an idempotency key for critical POST operations.
10. Refresh displayed inventory and balances after successful finalized transactions.
11. Handle loading, success, validation, authentication, permission, and server-error states.
12. Do not assume that hiding a frontend button is sufficient authorization; the backend enforces permissions.

---

## 14. Backend Implementation Notes

The backend team should ensure that:

- Decimal-safe types are used for weights, money, prices, and percentages.
- Financial and inventory-changing operations use database transactions.
- Draft invoices do not affect inventory or balances.
- Finalized invoices preserve their original calculation snapshots.
- Reversals create compensating ledger entries.
- Inventory balances are derived from inventory movements.
- Gold and monetary balances are maintained separately.
- Customer-owned consignment gold is not treated as shop-owned inventory.
- Shop-level data isolation is enforced on every business endpoint.
- Idempotency records are scoped to the authorized shop and operation.
- Sensitive actions generate audit events.

---

## 15. Scope and Maintenance

These examples cover the MVP endpoints defined in `API_CONTRACT.md` version 1.1.

They do not introduce new API endpoints.

If an endpoint, field, response, status code, or business rule changes, both documents must be updated and reviewed by the frontend and backend teams.

Any example that is illustrative rather than a finalized business rule must remain clearly identified as such.

**End of Document**
