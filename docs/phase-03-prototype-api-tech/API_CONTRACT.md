# ZARVA — API CONTRACT

**Project:** Zarva — Gold Shop Management & Accounting System  
**Document:** API Contract  
**Version:** 1.1  
**Status:** Phase 3 Submission — Ready for Team Review  
**Last Updated:** November 2026

---

## 1. Purpose

This document defines the REST API contract between the Zarva frontend and backend.

It specifies:
- API endpoints and HTTP methods
- Request and response formats
- Authentication and authorization requirements
- Data formats and units
- Business rules and validation
- Error handling

The API is designed for a modular monolithic backend using Django REST Framework and PostgreSQL.

## 2. General API Conventions

### 2.1 Base URL

```text
/api/v1/
```

### 2.2 Data Format

- Request and response bodies use JSON.
- Character encoding is UTF-8.
- Field names use `snake_case`.
- Dates use ISO 8601 format.
- Date-time values are stored and returned in UTC.

### 2.3 Units and Precision

| Field | Unit | Format |
|---|---|---|
| Weight | Gram | Decimal string, up to 3 decimal places |
| Money | Toman | Decimal string |
| Gold price | Toman per gram | Decimal string |
| Purity | Parts per thousand | Integer |
| Quantity | Piece | Positive integer |

Examples:

```json
{
  "weight_grams": "12.350",
  "amount_toman": "125000000",
  "gold_price_per_gram_toman": "8500000",
  "purity": 750,
  "quantity": 2
}
```

**Important:** Monetary and weight values must use decimal-safe types in the backend. Floating-point arithmetic must not be used for financial calculations.

All monetary amounts in this API are denominated in Toman.

### 2.4 Standard Success Response

Single resource:

```json
{
  "data": {
    "id": 1
  }
}
```

Collection:

```json
{
  "data": [],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 0,
    "total_pages": 0
  }
}
```

### 2.5 Standard Error Response

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The submitted data is invalid.",
    "details": {
      "weight_grams": ["This field is required."]
    }
  }
}
```

### 2.6 HTTP Status Codes

| Status | Meaning |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 204 | Successful request with no response body |
| 400 | Invalid request |
| 401 | Authentication required |
| 403 | Permission denied |
| 404 | Resource not found |
| 409 | Business rule conflict or duplicate request |
| 422 | Semantically invalid operation |
| 500 | Internal server error |

### 2.7 Pagination

List endpoints support:

```text
?page=1&page_size=20
```

Default page size: 20.  
Maximum page size: 100.

---

## 3. Authentication and Authorization

All protected endpoints require an authenticated user.

The authentication implementation will use Django REST Framework-compatible JWT authentication.

The client sends the access token in the following header:

```text
Authorization: Bearer <access_token>
```

### 3.1 Login

**POST** `/api/v1/auth/login/`

Request:

```json
{
  "username": "example",
  "password": "password"
}
```

Response — 200:

```json
{
  "data": {
    "access": "<access_token>",
    "refresh": "<refresh_token>",
    "user": {
      "id": 1,
      "username": "example",
      "full_name": "Shop Owner",
      "role": "OWNER"
    }
  }
}
```

### 3.2 Refresh Token

**POST** `/api/v1/auth/refresh/`

Request:

```json
{
  "refresh": "<refresh_token>"
}
```

Response — 200:

```json
{
  "data": {
    "access": "<new_access_token>"
  }
}
```

### 3.3 Logout

**POST** `/api/v1/auth/logout/`

Request:

```json
{
  "refresh": "<refresh_token>"
}
```

Response: 204.

The refresh token must be revoked or blacklisted. The client must discard both tokens.

### 3.4 Current User

**GET** `/api/v1/auth/me/`

Response:

```json
{
  "data": {
    "id": 1,
    "username": "example",
    "full_name": "Shop Owner",
    "role": "OWNER"
  }
}
```

### 3.5 Authorization Rules

- Authentication is required for all business endpoints.
- Permissions must be enforced by the backend.
- Users can only access data belonging to their authorized shop.
- Shop context must be determined from authenticated user membership, not trusted from arbitrary client input.
- Owner and authorized staff permissions must be enforced server-side.

---

## 4. Parties (Customers and Suppliers)

A party represents a customer, supplier, or another business contact.

### 4.1 List Parties

**GET** `/api/v1/parties/`

Optional query parameters:

```text
?search=ali&type=CUSTOMER&page=1&page_size=20
```

Response:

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

### 4.2 Create Party

**POST** `/api/v1/parties/`

Request:

```json
{
  "full_name": "Ali Ahmadi",
  "phone": "09120000000",
  "national_id": null,
  "notes": "Regular customer"
}
```

Response — 201:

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

### 4.3 Retrieve and Update Party

**GET** `/api/v1/parties/{id}/`

**PATCH** `/api/v1/parties/{id}/`

Only permitted editable fields may be updated.

---

## 5. Products and Inventory

Products represent physical gold items or other inventory items managed by the shop.

### 5.1 List Products

**GET** `/api/v1/products/`

Optional filters:

```text
?category=NEW_GOLD&purity=750&search=ring
```

Response:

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

### 5.2 Create Product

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

Response — 201:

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

### 5.3 Product Detail

**GET** `/api/v1/products/{id}/`

### 5.4 Inventory Summary

**GET** `/api/v1/inventory/summary/`

Response:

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

### 5.5 Inventory Movements

**GET** `/api/v1/inventory/movements/`

Optional filters:

```text
?product_id=1&movement_type=PURCHASE
```

Each movement must reference its source transaction where applicable.

Movement types:

- OPENING_BALANCE
- PURCHASE
- SALE
- RETURN
- EXCHANGE
- ADJUSTMENT

### 5.6 Inventory Adjustment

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

Response — 201:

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

Adjustments require appropriate permission and a recorded reason. Inventory balances must be derived from movements, not overwritten directly.

---

## 6. Purchases

Purchases represent gold bought by the shop from customers or suppliers.

### 6.1 List Purchases

**GET** `/api/v1/purchases/`

Optional filters:

```text
?status=FINALIZED&party_id=1&date_from=2026-11-01&date_to=2026-11-30
```

### 6.2 Create Purchase Draft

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

Response — 201:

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

### 6.3 Retrieve Purchase

**GET** `/api/v1/purchases/{id}/`

### 6.4 Update Purchase Draft

**PATCH** `/api/v1/purchases/{id}/`

Only DRAFT purchases may be updated.

### 6.5 Finalize Purchase

**POST** `/api/v1/purchases/{id}/finalize/`

Request:

```json
{
  "confirm": true
}
```

Response — 200:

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

Finalization must atomically:
- Validate the invoice.
- Update inventory movements.
- Create the relevant financial or gold account entries.
- Store the calculation snapshot.
- Record the audit event.

A draft must not affect inventory or account balances.

---

## 7. Sales

Sales represent gold items sold by the shop.

### 7.1 List Sales

**GET** `/api/v1/sales/`

Optional filters:

```text
?status=FINALIZED&party_id=1&date_from=2026-11-01&date_to=2026-11-30
```

### 7.2 Create Sales Draft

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

Response — 201:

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

The backend calculates totals. Client-provided totals must never be trusted.

### 7.3 Sales Calculation

The initial configurable calculation model is:

```text
Base Amount = Weight × Gold Price per Gram

After Wage = Base Amount × (1 + Wage% / 100)

After Tax = After Wage × (1 + Tax% / 100)

Final Amount = After Tax × (1 + Profit% / 100)
```

Equivalent formula:

```text
Final Amount =
Base Amount
× (1 + Wage% / 100)
× (1 + Tax% / 100)
× (1 + Profit% / 100)
```

This is an initial business calculation model, not a claim about legally required tax calculation.

The backend must:
- Use decimal-safe arithmetic.
- Store the rate and percentages used for each invoice.
- Store calculated line totals and invoice totals.
- Support configurable calculation policies.
- Keep historical invoice calculations unchanged when settings or daily rates change.

Purity conversion must be handled explicitly when the item's purity differs from the reference purity. The applicable conversion and tax rules must be confirmed with the shop owner/accountant before production use.

### 7.4 Retrieve Sale

**GET** `/api/v1/sales/{id}/`

### 7.5 Update Sales Draft

**PATCH** `/api/v1/sales/{id}/`

Only DRAFT sales may be updated.

### 7.6 Finalize Sale

**POST** `/api/v1/sales/{id}/finalize/`

Request:

```json
{
  "confirm": true
}
```

Response — 200:

```json
{
  "data": {
    "id": 201,
    "status": "FINALIZED",
    "invoice_number": "SAL-000201",
    "subtotal_toman": "44625000",
    "grand_total_toman": "58200000",
    "finalized_at": "2026-11-12T11:00:00Z"
  }
}
```

Finalization must atomically:
- Validate stock availability.
- Calculate and persist final totals.
- Create inventory movements.
- Create account entries.
- Save pricing and calculation snapshots.
- Record the audit event.

---

## 8. Invoice Lifecycle and Reversals

Supported invoice statuses:

- DRAFT
- FINALIZED
- REVERSED

Allowed transitions:

```text
DRAFT → FINALIZED → REVERSED
```

Rules:

1. Draft invoices may be edited or cancelled.
2. Draft invoices do not affect inventory or account balances.
3. Finalized invoices cannot be silently edited or deleted.
4. Reversal requires a reason and appropriate permission.
5. Reversal creates compensating inventory and account ledger entries.
6. The original invoice and its audit history remain available.
7. Finalization and reversal must be atomic database transactions.

### 8.1 Reverse Purchase

**POST** `/api/v1/purchases/{id}/reverse/`

Request:

```json
{
  "reason": "Incorrect invoice"
}
```

### 8.2 Reverse Sale

**POST** `/api/v1/sales/{id}/reverse/`

Request:

```json
{
  "reason": "Incorrect invoice"
}
```

Both endpoints return the updated invoice status and reversal reference.

---

## 9. Payments

Payments record money received or paid by the shop.

### 9.1 Create Payment

**POST** `/api/v1/payments/`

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

Supported directions:

- RECEIVED
- PAID

Supported payment methods:

- CASH
- CARD
- BANK_TRANSFER
- OTHER

Response — 201:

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

### 9.2 List Payments

**GET** `/api/v1/payments/`

### 9.3 Payment Rules

- Payments must reference a valid party.
- Invoice-linked payments must reference an invoice belonging to the same party and shop.
- Payment records must be auditable.
- Corrections must use reversal or adjustment records, not silent deletion.
- Invoice total and paid amount must remain separate.

---

## 10. Party Accounts and Balances

Party balances are derived from financial and gold ledger entries.

### 10.1 Retrieve Party Balance

**GET** `/api/v1/parties/{id}/balance/`

Response:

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

Definitions are from the shop's perspective:

- `receivable_from_party_toman`: money the party owes the shop.
- `payable_to_party_toman`: money the shop owes the party.
- `gold_owed_by_party_grams`: gold the party owes the shop.
- `gold_owed_to_party_grams`: gold the shop owes the party.

Gold balances must preserve purity/category distinctions. Different purities must not be combined without an explicit conversion rule.

### 10.2 Party Ledger

**GET** `/api/v1/parties/{id}/ledger/`

Returns chronological financial and gold transactions, with source references and running balances.

---

## 11. Reports

### 11.1 Dashboard Summary

**GET** `/api/v1/reports/dashboard/`

Response:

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

### 11.2 Sales Report

**GET** `/api/v1/reports/sales/`

Optional filters:

```text
?date_from=2026-11-01&date_to=2026-11-30
```

### 11.3 Purchases Report

**GET** `/api/v1/reports/purchases/`

Optional filters:

```text
?date_from=2026-11-01&date_to=2026-11-30
```

Reports must include only authorized shop data and finalized transactions unless otherwise specified.

---

## 12. Idempotency and Duplicate Prevention

Critical POST operations must support:

```text
Idempotency-Key: <unique-client-generated-key>
```

This applies at least to:
- Purchase finalization
- Sale finalization
- Payment creation
- Invoice reversal

Rules:

1. Repeating a request with the same key and same payload must not create duplicate records.
2. The server should return the original result for a repeated request.
3. Reusing the same key with a different payload must return HTTP 409.
4. Idempotency records must be scoped to the authenticated shop and operation.

---

## 13. Audit Logging and Data Integrity

The backend must maintain an audit trail for important business actions, including:

- Login and logout events where applicable.
- Invoice creation and finalization.
- Invoice reversal.
- Payment creation and correction.
- Inventory adjustment.
- Permission-sensitive actions.

Each audit event should include:
- User
- Shop
- Action
- Affected resource
- Timestamp
- Relevant before/after information when appropriate
- Reason for sensitive corrections

All financial and inventory-changing operations must use database transactions.

---

## 14. Multi-Shop Data Isolation

The system is designed to support multiple shops in the future.

Rules:

- Every business record belongs to a shop.
- Every authenticated user accesses only shops they are authorized to use.
- The backend determines the active shop from verified membership/context.
- Client-provided shop IDs must never bypass authorization.
- Cross-shop access must be tested and denied.

---

## 15. MVP API Scope

The first usable release must prioritize:

1. Authentication and current-user information.
2. Party management.
3. Product and inventory management.
4. Purchase draft creation and finalization.
5. Sales draft creation and finalization.
6. Configurable sales calculations.
7. Payment recording.
8. Party financial and gold balances.
9. Basic dashboard and reports.
10. Inventory movement history.

Advanced features such as multi-branch transfers, QR-based item tracking, advanced accounting reports, and automated daily closing are outside the initial API scope unless explicitly prioritized in the approved MVP.

---

## 16. Core Business Rules

1. Weight is stored in grams with up to three decimal places.
2. Money is stored and exchanged in Toman.
3. Financial calculations use decimal-safe arithmetic.
4. Historical invoices preserve their original rates, percentages, and calculation results.
5. Draft invoices do not affect inventory or balances.
6. Finalized invoices are immutable.
7. Reversals preserve the original record and create compensating entries.
8. Inventory is maintained through a movement ledger.
9. Customer-owned consignment gold must be tracked separately from shop-owned inventory.
10. Monetary balances and physical gold balances are separate ledgers.
11. Backend validation and authorization are mandatory.
12. Finalization and reversal must be atomic.

---

## 17. Open Business Decisions

The following decisions must be confirmed with the shop owner/accountant before production use:

1. Exact gold pricing and purity conversion rules for each product category.
2. Applicable tax calculation base and legal tax policy.
3. Whether profit is calculated before or after tax in each transaction type.
4. Rules for used, broken, melted, and bullion gold.
5. Treatment of customer-owned consignment items.
6. Whether purchase transactions require additional fees or deductions.
7. Exact permissions for owner and staff roles.

These decisions must be represented as configurable business policies where appropriate, rather than hidden assumptions in the code.

---

## 18. API Contract Maintenance

- Changes to endpoint paths, request fields, response fields, or business behavior must be documented.
- Frontend and backend teams must agree on contract changes before implementation.
- Breaking changes require a versioning decision.
- API examples must be kept consistent with this document.
- The API contract is the shared integration reference for all team members.

**End of Document**