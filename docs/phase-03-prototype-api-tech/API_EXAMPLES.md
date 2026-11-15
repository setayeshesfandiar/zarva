# API Examples — Zarva

**Version:** 1.1  
**Related API Contract:** `API_CONTRACT.md` — Version 1.2  
**Status:** Ready for Team Review  
**Last Updated:** November 2026

---

## 1. Purpose

This document provides practical request and response examples for the Zarva API.

All examples must follow the rules defined in `API_CONTRACT.md` version 1.2.

This document is intended for:

- Frontend implementation
- Backend implementation
- Frontend/backend integration
- API testing
- Team review

**Important:** Examples marked as `PROPOSED` are not confirmed API endpoints. They must not be implemented as final contracts until the team approves them.

---

## 2. Base URL and General Rules

### 2.1 Base URL

```text
/api/v1/
```

### 2.2 Authentication

Authenticated endpoints require a JWT access token:

```http
Authorization: Bearer <access_token>
```

### 2.3 Content Type

Requests containing JSON bodies must use:

```http
Content-Type: application/json
```

### 2.4 Standard Success Response

Single-resource responses:

```json
{
  "data": {
    "id": 101,
    "name": "Example"
  }
}
```

Collection responses:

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
    "message": "The request contains invalid data.",
    "details": {
      "field": "weight_grams",
      "reason": "Must be greater than zero."
    }
  }
}
```

### 2.6 Data Types and Precision

The following rules apply throughout the API:

| Data | Format |
|---|---|
| Money | Decimal string in Toman |
| Weight | Decimal string in grams |
| Purity | Integer parts per thousand |
| Quantity | Positive integer |
| IDs | Integer |
| Dates | ISO 8601 |
| Percentages | Decimal number or decimal string, according to the contract |

Examples:

```json
{
  "amount_toman": "12500000.00",
  "weight_grams": "5.250",
  "purity": 750,
  "quantity": 1
}
```

**Important:**

- Monetary calculations must use decimal arithmetic.
- Floating-point arithmetic must not be used for money or weight calculations.
- The backend is responsible for validating decimal precision and business rules.
- Frontend values must not be treated as authoritative financial calculations.

---

# 3. Authentication

## 3.1 Login

**POST** `/api/v1/auth/login/`

Request:

```json
{
  "username": "admin",
  "password": "example-password"
}
```

Response — `200 OK`:

```json
{
  "data": {
    "access": "jwt-access-token",
    "refresh": "jwt-refresh-token",
    "user": {
      "id": 1,
      "username": "admin",
      "full_name": "Shop Administrator",
      "shop_id": 10,
      "role": "OWNER"
    }
  }
}
```

## 3.2 Refresh Token

**POST** `/api/v1/auth/refresh/`

Request:

```json
{
  "refresh": "jwt-refresh-token"
}
```

Response — `200 OK`:

```json
{
  "data": {
    "access": "new-jwt-access-token"
  }
}
```

## 3.3 Logout

**POST** `/api/v1/auth/logout/`

Request:

```json
{
  "refresh": "jwt-refresh-token"
}
```

Response:

```http
204 No Content
```

## 3.4 Current User

**GET** `/api/v1/auth/me/`

Response — `200 OK`:

```json
{
  "data": {
    "id": 1,
    "username": "admin",
    "full_name": "Shop Administrator",
    "shop_id": 10,
    "role": "OWNER"
  }
}
```

---

# 4. Parties

Parties represent customers, suppliers, or other business contacts.

The API uses the `roles` array. The old `party_type` field must not be used.

## 4.1 Create Party

**POST** `/api/v1/parties/`

Request:

```json
{
  "full_name": "Ali Ahmadi",
  "mobile": "09120000000",
  "national_id": "0012345678",
  "roles": [
    "CUSTOMER"
  ],
  "notes": "Regular customer"
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 101,
    "full_name": "Ali Ahmadi",
    "mobile": "09120000000",
    "national_id": "0012345678",
    "roles": [
      "CUSTOMER"
    ],
    "notes": "Regular customer",
    "created_at": "2026-11-15T10:30:00Z"
  }
}
```

## 4.2 List Parties

**GET** `/api/v1/parties/`

Example with filters:

```http
GET /api/v1/parties/?search=ali&role=CUSTOMER&page=1&page_size=20
```

Response — `200 OK`:

```json
{
  "data": [
    {
      "id": 101,
      "full_name": "Ali Ahmadi",
      "mobile": "09120000000",
      "roles": [
        "CUSTOMER"
      ]
    },
    {
      "id": 102,
      "full_name": "Ali Rezaei",
      "mobile": "09121111111",
      "roles": [
        "CUSTOMER",
        "SUPPLIER"
      ]
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 2,
    "total_pages": 1
  }
}
```

## 4.3 Retrieve Party

**GET** `/api/v1/parties/{id}/`

Example:

```http
GET /api/v1/parties/101/
```

Response — `200 OK`:

```json
{
  "data": {
    "id": 101,
    "full_name": "Ali Ahmadi",
    "mobile": "09120000000",
    "national_id": "0012345678",
    "roles": [
      "CUSTOMER"
    ],
    "notes": "Regular customer"
  }
}
```

## 4.4 Update Party

**PATCH** `/api/v1/parties/{id}/`

Request:

```json
{
  "mobile": "09129999999",
  "notes": "Updated customer information"
}
```

Response — `200 OK`:

```json
{
  "data": {
    "id": 101,
    "full_name": "Ali Ahmadi",
    "mobile": "09129999999",
    "roles": [
      "CUSTOMER"
    ],
    "notes": "Updated customer information"
  }
}
```

---

# 5. Products

Products describe items registered in the shop catalog.

Creating a product does not automatically increase inventory.

## 5.1 Create Product

**POST** `/api/v1/products/`

Request:

```json
{
  "name": "Gold Ring",
  "sku": "RING-001",
  "category": "RING",
  "purity": 750,
  "description": "18-karat gold ring"
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 201,
    "name": "Gold Ring",
    "sku": "RING-001",
    "category": "RING",
    "purity": 750,
    "description": "18-karat gold ring",
    "created_at": "2026-11-15T11:00:00Z"
  }
}
```

**Contract note:** The contract's create response does not currently specify `ownership_type`, although product listing includes it. The team must decide whether the field should be returned on creation and whether a default value applies.

## 5.2 List Products

**GET** `/api/v1/products/`

Response — `200 OK`:

```json
{
  "data": [
    {
      "id": 201,
      "name": "Gold Ring",
      "sku": "RING-001",
      "category": "RING",
      "purity": 750,
      "ownership_type": "SHOP_OWNED"
    },
    {
      "id": 202,
      "name": "Consigned Necklace",
      "sku": "NECK-001",
      "category": "NECKLACE",
      "purity": 750,
      "ownership_type": "CONSIGNED"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 2,
    "total_pages": 1
  }
}
```

## 5.3 Retrieve Product

**GET** `/api/v1/products/{id}/`

Example:

```http
GET /api/v1/products/201/
```

Response — `200 OK`:

```json
{
  "data": {
    "id": 201,
    "name": "Gold Ring",
    "sku": "RING-001",
    "category": "RING",
    "purity": 750,
    "ownership_type": "SHOP_OWNED"
  }
}
```

---

# 6. Inventory

Inventory tracks physical gold separately from money balances.

Shop-owned gold and customer-owned consignment gold must remain distinguishable.

## 6.1 Inventory Summary

**GET** `/api/v1/inventory/summary/`

Response — `200 OK`:

```json
{
  "data": {
    "shop_owned": {
      "total_weight_grams": "125.500",
      "items_count": 24
    },
    "consigned": {
      "total_weight_grams": "35.250",
      "items_count": 8
    },
    "total_weight_grams": "160.750"
  }
}
```

The total is the physical quantity represented by both categories. It must not be interpreted as entirely shop-owned stock.

## 6.2 Inventory Movements

**GET** `/api/v1/inventory/movements/`

Example:

```http
GET /api/v1/inventory/movements/?page=1&page_size=20
```

Response — `200 OK`:

```json
{
  "data": [
    {
      "id": 501,
      "product_id": 201,
      "movement_type": "PURCHASE",
      "weight_grams": "10.500",
      "purity": 750,
      "ownership_type": "SHOP_OWNED",
      "reference_type": "PURCHASE",
      "reference_id": 301,
      "created_at": "2026-11-15T12:00:00Z"
    },
    {
      "id": 502,
      "product_id": 202,
      "movement_type": "SALE",
      "weight_grams": "2.000",
      "purity": 750,
      "ownership_type": "CONSIGNED",
      "reference_type": "SALE",
      "reference_id": 401,
      "created_at": "2026-11-15T13:00:00Z"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 2,
    "total_pages": 1
  }
}
```

Supported movement types:

- `OPENING_BALANCE`
- `PURCHASE`
- `SALE`
- `RETURN`
- `EXCHANGE`
- `ADJUSTMENT`
- `REVERSAL`

## 6.3 Inventory Adjustment

**POST** `/api/v1/inventory/adjustments/`

Request:

```json
{
  "product_id": 201,
  "weight_grams": "0.500",
  "purity": 750,
  "direction": "IN",
  "ownership_type": "SHOP_OWNED",
  "reason": "Physical inventory correction",
  "notes": "Verified during stock count"
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 601,
    "product_id": 201,
    "movement_type": "ADJUSTMENT",
    "weight_grams": "0.500",
    "purity": 750,
    "direction": "IN",
    "ownership_type": "SHOP_OWNED",
    "reason": "Physical inventory correction",
    "created_at": "2026-11-15T14:00:00Z"
  }
}
```

The backend assigns `movement_type` as `ADJUSTMENT`. The frontend must not send it as an editable request field.

**Important:** An opening inventory migration endpoint has not yet been defined in the contract. The `OPENING_BALANCE` movement type alone does not define how opening stock is submitted.

---

# 7. Purchases

Purchases represent gold acquired by the shop.

A purchase is initially created as a draft. Inventory and account balances must not change until finalization.

## 7.1 Create Purchase Draft

**POST** `/api/v1/purchases/`

Request:

```json
{
  "supplier_id": 101,
  "purchase_date": "2026-11-15",
  "notes": "Gold purchase from supplier",
  "items": [
    {
      "product_id": 201,
      "weight_grams": "10.500",
      "purity": 750,
      "gold_price_per_gram_toman": "8000000.00",
      "reference_purity": 750,
      "ownership_type": "SHOP_OWNED",
      "quantity": 1
    }
  ]
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 301,
    "invoice_number": "PUR-2026-0001",
    "supplier_id": 101,
    "status": "DRAFT",
    "purchase_date": "2026-11-15",
    "items": [
      {
        "product_id": 201,
        "weight_grams": "10.500",
        "purity": 750,
        "gold_price_per_gram_toman": "8000000.00",
        "reference_purity": 750,
        "ownership_type": "SHOP_OWNED",
        "quantity": 1
      }
    ]
  }
}
```

The example uses a simplified reference-purity calculation. The final payable amount depends on the approved purity conversion and purchase pricing policy.

## 7.2 Retrieve Purchase

**GET** `/api/v1/purchases/{id}/`

Example:

```http
GET /api/v1/purchases/301/
```

## 7.3 Update Purchase Draft

**PATCH** `/api/v1/purchases/{id}/`

Request:

```json
{
  "notes": "Updated purchase notes"
}
```

Only fields permitted by the backend for a draft purchase may be updated.

## 7.4 Finalize Purchase

**POST** `/api/v1/purchases/{id}/finalize/`

Headers:

```http
Idempotency-Key: purchase-finalize-301-001
```

Request:

```json
{}
```

Response — `200 OK`:

```json
{
  "data": {
    "id": 301,
    "invoice_number": "PUR-2026-0001",
    "status": "FINALIZED",
    "supplier_id": 101,
    "grand_total_toman": "84000000.00",
    "finalized_at": "2026-11-15T12:30:00Z"
  }
}
```

The amount above is illustrative: 10.500 grams multiplied by 8,000,000 Toman per gram. Final purchase valuation must follow the approved purity and pricing policy.

After successful finalization:

- Inventory movements are created.
- Related account entries are recorded.
- The invoice becomes immutable.
- An audit record is created.
- Repeated requests with the same idempotency key must not create duplicate financial effects.

---

# 8. Sales

Sales represent gold sold by the shop.

A sale must be created as a draft and finalized before it affects inventory and account balances.

## 8.1 Create Sale Draft

**POST** `/api/v1/sales/`

Request:

```json
{
  "customer_id": 101,
  "sale_date": "2026-11-15",
  "notes": "Gold ring sale",
  "items": [
    {
      "product_id": 201,
      "weight_grams": "5.250",
      "purity": 750,
      "quantity": 1,
      "wage_percent": "7.00",
      "pricing_snapshot": {
        "gold_price_per_gram_toman": "8500000.00",
        "reference_purity": 750
      }
    }
  ]
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 401,
    "invoice_number": "SAL-2026-0001",
    "customer_id": 101,
    "status": "DRAFT",
    "sale_date": "2026-11-15",
    "items": [
      {
        "product_id": 201,
        "weight_grams": "5.250",
        "purity": 750,
        "quantity": 1,
        "wage_percent": "7.00",
        "pricing_snapshot": {
          "gold_price_per_gram_toman": "8500000.00",
          "reference_purity": 750
        }
      }
    ]
  }
}
```

**Important pricing rule:**

The frontend sends the wage percentage and the pricing snapshot inputs defined by the contract.

The frontend must not send `profit_percent` or `tax_percent` as client-controlled sale fields.

Profit and tax rates must come from the approved backend-side shop pricing policy. The backend must preserve the actual applied rates in the finalized invoice snapshot.

## 8.2 Retrieve Sale

**GET** `/api/v1/sales/{id}/`

Example:

```http
GET /api/v1/sales/401/
```

## 8.3 Update Sale Draft

**PATCH** `/api/v1/sales/{id}/`

Request:

```json
{
  "notes": "Updated sale notes"
}
```

Only draft sales may be updated.

## 8.4 Finalize Sale

**POST** `/api/v1/sales/{id}/finalize/`

Headers:

```http
Idempotency-Key: sale-finalize-401-001
```

Request:

```json
{}
```

Response — `200 OK`:

```json
{
  "data": {
    "id": 401,
    "invoice_number": "SAL-2026-0001",
    "customer_id": 101,
    "status": "FINALIZED",
    "base_amount_toman": "44625000.00",
    "wage_amount_toman": "3123750.00",
    "profit_amount_toman": "3123750.00",
    "wage_tax_toman": "93712.50",
    "grand_total_toman": "50966212.50",
    "pricing_snapshot": {
      "gold_price_per_gram_toman": "8500000.00",
      "reference_purity": 750,
      "items": [
        {
          "product_id": 201,
          "weight_grams": "5.250",
          "purity": 750,
          "quantity": 1,
          "wage_percent": "7.00",
          "wage_amount_toman": "3123750.00",
          "profit_percent": "7.00",
          "profit_amount_toman": "3123750.00",
          "tax_percent": "3.00",
          "wage_tax_toman": "93712.50",
          "line_total_toman": "50966212.50"
        }
      ],
      "pricing_policy_version": "1.0"
    },
    "finalized_at": "2026-11-15T13:30:00Z"
  }
}
```

### Sale Calculation Example

For this example:

- Weight: 5.250 grams
- Gold price: 8,500,000 Toman per gram
- Wage: 7%
- Profit: 7%
- Tax on wage: 3%

The calculation is:

```text
Base = Weight × GoldPrice

Base = 5.250 × 8,500,000
Base = 44,625,000
```

```text
Wage = Base × 7%
Wage = 3,123,750
```

```text
Profit = Base × 7%
Profit = 3,123,750
```

```text
Tax = Wage × 3%
Tax = 93,712.50
```

```text
Final = Base + Wage + Profit + Tax

Final = 50,966,212.50 Toman
```

**Important:** This is the project's current initial business calculation model. Profit and tax rates must remain configurable. The final tax calculation and legal compliance must be confirmed with the shop's accountant and applicable regulations.

### Pricing Snapshot Requirements

The finalized invoice must preserve the actual values used at finalization, including:

- Gold price per gram
- Reference purity
- Item purity
- Weight
- Quantity
- Wage percentage and amount
- Profit percentage and amount
- Tax percentage and amount
- Pricing policy/version
- Line total
- Invoice total

The finalized invoice must not change if the daily gold price or shop pricing settings change later.

---

# 9. Invoice Lifecycle

Purchase and sale invoices follow this lifecycle:

```text
DRAFT → FINALIZED → REVERSED
```

Rules:

1. Draft invoices may be edited within backend permissions.
2. Draft invoices do not affect inventory or balances.
3. Finalized invoices are immutable.
4. Finalized invoices cannot be deleted as ordinary records.
5. Reversal creates compensating financial and inventory entries.
6. Reversal must be recorded in the audit log.

## 9.1 Reverse Purchase

**POST** `/api/v1/purchases/{id}/reverse/`

Headers:

```http
Idempotency-Key: purchase-reverse-301-001
```

Request:

```json
{
  "reason": "Purchase entered incorrectly"
}
```

Response — illustrative:

```json
{
  "data": {
    "id": 301,
    "status": "REVERSED",
    "reversal_reason": "Purchase entered incorrectly",
    "reversed_at": "2026-11-15T15:00:00Z"
  }
}
```

## 9.2 Reverse Sale

**POST** `/api/v1/sales/{id}/reverse/`

Headers:

```http
Idempotency-Key: sale-reverse-401-001
```

Request:

```json
{
  "reason": "Sale entered incorrectly"
}
```

Response — illustrative:

```json
{
  "data": {
    "id": 401,
    "status": "REVERSED",
    "reversal_reason": "Sale entered incorrectly",
    "reversed_at": "2026-11-15T15:10:00Z"
  }
}
```

The exact reversal response schema must follow the final backend implementation and approved contract.

## 9.3 Sales Return

**PROPOSED — NOT CONFIRMED**

Suggested endpoint:

```http
POST /api/v1/sales/{id}/returns/
```

This endpoint requires a separate business rule definition covering:

- Full versus partial returns
- Returned weight and quantity
- Refund calculation
- Inventory ownership
- Tax and wage adjustments
- Customer balance effects
- Audit records

Do not treat this suggested endpoint as approved until the contract is updated.

---

# 10. Payments

Payments support money and physical gold.

Money balances and physical gold balances must be tracked separately.

## 10.1 Create Money Payment

**POST** `/api/v1/payments/`

Headers:

```http
Idempotency-Key: payment-money-001
```

Request:

```json
{
  "payment_type": "MONEY",
  "party_id": 101,
  "direction": "RECEIVED",
  "amount_toman": "10000000.00",
  "payment_method": "CASH",
  "payment_date": "2026-11-15",
  "reference": "CASH-001",
  "notes": "Customer partial payment"
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 701,
    "payment_type": "MONEY",
    "party_id": 101,
    "direction": "RECEIVED",
    "amount_toman": "10000000.00",
    "payment_method": "CASH",
    "payment_date": "2026-11-15",
    "reference": "CASH-001",
    "created_at": "2026-11-15T16:00:00Z"
  }
}
```

Supported payment methods:

- `CASH`
- `CARD`
- `BANK_TRANSFER`
- `OTHER`

Supported directions:

- `RECEIVED`
- `PAID`

## 10.2 Create Gold Payment

**POST** `/api/v1/payments/`

Headers:

```http
Idempotency-Key: payment-gold-001
```

Request:

```json
{
  "payment_type": "GOLD",
  "party_id": 101,
  "direction": "RECEIVED",
  "weight_grams": "2.500",
  "purity": 750,
  "payment_date": "2026-11-15",
  "notes": "Gold received from customer"
}
```

Response — `201 Created`:

```json
{
  "data": {
    "id": 702,
    "payment_type": "GOLD",
    "party_id": 101,
    "direction": "RECEIVED",
    "weight_grams": "2.500",
    "purity": 750,
    "payment_date": "2026-11-15",
    "created_at": "2026-11-15T16:15:00Z"
  }
}
```

Gold payments must not be silently converted into money payments. Any valuation policy must be explicitly defined.

## 10.3 List Payments

**GET** `/api/v1/payments/`

Example:

```http
GET /api/v1/payments/?page=1&page_size=20
```

Response — `200 OK`:

```json
{
  "data": [
    {
      "id": 701,
      "payment_type": "MONEY",
      "party_id": 101,
      "direction": "RECEIVED",
      "amount_toman": "10000000.00",
      "payment_method": "CASH",
      "payment_date": "2026-11-15"
    },
    {
      "id": 702,
      "payment_type": "GOLD",
      "party_id": 101,
      "direction": "RECEIVED",
      "weight_grams": "2.500",
      "purity": 750,
      "payment_date": "2026-11-15"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 2,
    "total_pages": 1
  }
}
```

## 10.4 Reverse Payment

**PROPOSED — NOT CONFIRMED**

Suggested endpoint:

```http
POST /api/v1/payments/{id}/reverse/
```

Suggested headers:

```http
Idempotency-Key: payment-reverse-701-001
```

This operation must create a compensating entry rather than deleting the original payment.

The endpoint and its exact request/response schema require contract approval.

---

# 11. Party Accounts

Party accounts provide separate money and gold balances.

## 11.1 Retrieve Party Balance

**GET** `/api/v1/parties/{id}/balance/`

Example:

```http
GET /api/v1/parties/101/balance/
```

Response — `200 OK`:

```json
{
  "data": {
    "party_id": 101,
    "money_balance_toman": "15000000.00",
    "gold_balances": [
      {
        "purity": 750,
        "weight_grams": "3.250"
      }
    ],
    "updated_at": "2026-11-15T16:30:00Z"
  }
}
```

## 11.2 Retrieve Party Ledger

**GET** `/api/v1/parties/{id}/ledger/`

Example:

```http
GET /api/v1/parties/101/ledger/?page=1&page_size=20
```

Response — `200 OK`:

```json
{
  "data": [
    {
      "id": 801,
      "entry_type": "SALE",
      "reference_id": 401,
      "money_debit_toman": "50966212.50",
      "money_credit_toman": "0.00",
      "gold_debit_grams": "0.000",
      "gold_credit_grams": "0.000",
      "created_at": "2026-11-15T13:30:00Z"
    },
    {
      "id": 802,
      "entry_type": "PAYMENT",
      "reference_id": 701,
      "money_debit_toman": "0.00",
      "money_credit_toman": "10000000.00",
      "gold_debit_grams": "0.000",
      "gold_credit_grams": "0.000",
      "created_at": "2026-11-15T16:00:00Z"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 2,
    "total_pages": 1
  }
}
```

The debit/credit direction shown here is illustrative. The final accounting convention must be consistent across all ledger entries and balance calculations.

## 11.3 Opening Party Balances

**PROPOSED — NOT CONFIRMED**

Suggested endpoint:

```http
POST /api/v1/parties/{id}/opening-balances/
```

Suggested headers:

```http
Idempotency-Key: opening-balance-party-101-001
```

Suggested request:

```json
{
  "money_balance_toman": "5000000.00",
  "gold_balances": [
    {
      "purity": 750,
      "weight_grams": "2.500"
    }
  ],
  "effective_date": "2026-11-01",
  "notes": "Opening balance migrated from paper records"
}
```

This endpoint requires approval and a precise definition of balance direction and accounting entries.

---

# 12. Reports

## 12.1 Dashboard

**GET** `/api/v1/reports/dashboard/`

Response — `200 OK`:

```json
{
  "data": {
    "today": {
      "sales_total_toman": "50966212.50",
      "purchases_total_toman": "84000000.00",
      "payments_received_toman": "10000000.00"
    },
    "inventory": {
      "shop_owned_weight_grams": "125.500",
      "consigned_weight_grams": "35.250"
    },
    "customers_count": 120,
    "products_count": 85
  }
}
```

All values are illustrative.

## 12.2 Sales Report

**GET** `/api/v1/reports/sales/`

Example:

```http
GET /api/v1/reports/sales/?date_from=2026-11-01&date_to=2026-11-15
```

Response — `200 OK`:

```json
{
  "data": {
    "date_from": "2026-11-01",
    "date_to": "2026-11-15",
    "invoices_count": 12,
    "total_sales_toman": "250000000.00"
  }
}
```

## 12.3 Purchases Report

**GET** `/api/v1/reports/purchases/`

Example:

```http
GET /api/v1/reports/purchases/?date_from=2026-11-01&date_to=2026-11-15
```

Response — `200 OK`:

```json
{
  "data": {
    "date_from": "2026-11-01",
    "date_to": "2026-11-15",
    "invoices_count": 5,
    "total_purchases_toman": "180000000.00"
  }
}
```

## 12.4 Inventory Report

**PROPOSED — NOT CONFIRMED**

Suggested endpoint:

```http
GET /api/v1/reports/inventory/
```

Suggested response:

```json
{
  "data": {
    "shop_owned_weight_grams": "125.500",
    "consigned_weight_grams": "35.250",
    "total_weight_grams": "160.750"
  }
}
```

This report endpoint must be approved before implementation. The confirmed inventory summary endpoint is:

```http
GET /api/v1/inventory/summary/
```

---

# 13. QR Codes

QR functionality supports generating and retrieving product-related QR information.

## 13.1 Retrieve Product QR

**GET** `/api/v1/products/{id}/qr/`

Example:

```http
GET /api/v1/products/201/qr/
```

Response — illustrative:

```json
{
  "data": {
    "product_id": 201,
    "qr_code_id": "QR-201-001",
    "qr_value": "https://example.com/qr/QR-201-001"
  }
}
```

## 13.2 Generate Product QR

**POST** `/api/v1/products/{id}/qr/`

Request:

```json
{}
```

Response — illustrative:

```json
{
  "data": {
    "product_id": 201,
    "qr_code_id": "QR-201-001",
    "qr_value": "https://example.com/qr/QR-201-001",
    "created_at": "2026-11-15T17:00:00Z"
  }
}
```

## 13.3 Retrieve QR Information

**GET** `/api/v1/qr/{qr_code_id}/`

Example:

```http
GET /api/v1/qr/QR-201-001/
```

Response — illustrative:

```json
{
  "data": {
    "qr_code_id": "QR-201-001",
    "product_id": 201,
    "product_name": "Gold Ring",
    "sku": "RING-001",
    "purity": 750
  }
}
```

The final QR response must not expose confidential shop or customer information.

---

# 14. Daily Closing

Daily closing records the shop's end-of-day status.

## 14.1 Retrieve Daily Closing

**GET** `/api/v1/daily-closing/`

Example:

```http
GET /api/v1/daily-closing/?date=2026-11-15
```

Response — illustrative:

```json
{
  "data": {
    "id": 901,
    "closing_date": "2026-11-15",
    "sales_total_toman": "50966212.50",
    "purchases_total_toman": "84000000.00",
    "payments_received_toman": "10000000.00",
    "shop_owned_weight_grams": "125.500",
    "consigned_weight_grams": "35.250",
    "status": "COMPLETED"
  }
}
```

The contract must clarify whether a GET request without a date returns the latest closing or another default result.

## 14.2 Create Daily Closing

**POST** `/api/v1/daily-closing/`

Headers:

```http
Idempotency-Key: daily-closing-2026-11-15-001
```

Request:

```json
{
  "closing_date": "2026-11-15",
  "notes": "End-of-day closing"
}
```

Response — illustrative:

```json
{
  "data": {
    "id": 901,
    "closing_date": "2026-11-15",
    "status": "COMPLETED",
    "created_at": "2026-11-15T20:00:00Z"
  }
}
```

Daily closing must use a consistent snapshot of the relevant financial and inventory data.

The backend must define whether a closing can be repeated, edited, or reopened, and how corrections are recorded.

---

# 15. Gold Price Management

**CONTRACT GAP — ENDPOINT NOT YET DEFINED**

The project requires daily gold prices, and sale pricing needs a reliable price snapshot.

However, `API_CONTRACT.md` version 1.2 does not define a confirmed daily gold-price endpoint.

Possible endpoint design for team discussion:

```http
GET /api/v1/gold-prices/
POST /api/v1/gold-prices/
```

Suggested example request:

```json
{
  "price_per_gram_toman": "8500000.00",
  "reference_purity": 750,
  "effective_at": "2026-11-15T09:00:00Z"
}
```

Suggested response:

```json
{
  "data": {
    "id": 1001,
    "price_per_gram_toman": "8500000.00",
    "reference_purity": 750,
    "effective_at": "2026-11-15T09:00:00Z"
  }
}
```

These paths and fields are proposals only.

The team must define:

- Who can register or update daily prices
- Whether price history is immutable
- How price changes are audited
- How the active price is selected
- Whether prices are shop-specific
- How finalized invoices preserve historical prices

---

# 16. Idempotency

Idempotency prevents duplicate financial or inventory operations when clients retry requests.

The following operations require an `Idempotency-Key` according to the contract:

- Purchase finalization
- Sale finalization
- Payment creation
- Invoice reversal
- Payment reversal
- Opening balance creation
- Daily closing

Example:

```http
POST /api/v1/sales/401/finalize/
Authorization: Bearer <access_token>
Idempotency-Key: sale-finalize-401-001
Content-Type: application/json
```

Request:

```json
{}
```

The same key and same operation must not produce duplicate financial effects.

If a key is reused with a conflicting request, the backend should return the contract's idempotency conflict error.

---

# 17. Audit Logs

**PROPOSED — NOT CONFIRMED**

Suggested endpoint:

```http
GET /api/v1/audit-logs/
```

Suggested query:

```http
GET /api/v1/audit-logs/?page=1&page_size=20
```

Suggested response:

```json
{
  "data": [
    {
      "id": 10001,
      "user_id": 1,
      "action": "SALE_FINALIZED",
      "entity_type": "SALE",
      "entity_id": 401,
      "created_at": "2026-11-15T13:30:00Z"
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

Audit logs must be protected from unauthorized modification and deletion.

The endpoint, filters, permissions, and response schema require approval.

---

# 18. Error Examples

All errors must follow the standard error structure.

## 18.1 Validation Error

HTTP `400 Bad Request`

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid data.",
    "details": {
      "weight_grams": [
        "Must be greater than zero."
      ]
    }
  }
}
```

## 18.2 Authentication Required

HTTP `401 Unauthorized`

```json
{
  "error": {
    "code": "AUTHENTICATION_REQUIRED",
    "message": "Authentication is required.",
    "details": {}
  }
}
```

## 18.3 Invalid Credentials

HTTP `401 Unauthorized`

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "The username or password is incorrect.",
    "details": {}
  }
}
```

## 18.4 Permission Denied

HTTP `403 Forbidden`

```json
{
  "error": {
    "code": "PERMISSION_DENIED",
    "message": "You do not have permission to perform this action.",
    "details": {}
  }
}
```

## 18.5 Resource Not Found

HTTP `404 Not Found`

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "details": {
      "resource": "sale",
      "id": 999
    }
  }
}
```

## 18.6 Invalid Invoice Status

HTTP `409 Conflict`

```json
{
  "error": {
    "code": "INVALID_INVOICE_STATUS",
    "message": "Only draft invoices can be finalized.",
    "details": {
      "current_status": "FINALIZED"
    }
  }
}
```

## 18.7 Idempotency Conflict

HTTP `409 Conflict`

```json
{
  "error": {
    "code": "IDEMPOTENCY_CONFLICT",
    "message": "The idempotency key was already used with a different request.",
    "details": {}
  }
}
```

## 18.8 Insufficient Stock

HTTP `422 Unprocessable Entity`

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "There is not enough available inventory for this sale.",
    "details": {
      "product_id": 201,
      "requested_weight_grams": "10.000",
      "available_weight_grams": "5.000"
    }
  }
}
```

## 18.9 Cross-Shop Access Denied

HTTP `403 Forbidden`

```json
{
  "error": {
    "code": "CROSS_SHOP_ACCESS_DENIED",
    "message": "You cannot access resources belonging to another shop.",
    "details": {}
  }
}
```

## 18.10 Business Rule Violation

HTTP `422 Unprocessable Entity`

```json
{
  "error": {
    "code": "BUSINESS_RULE_VIOLATION",
    "message": "The requested operation violates a business rule.",
    "details": {
      "reason": "The invoice cannot be reversed in its current state."
    }
  }
}
```

---

# 19. HTTP Status Code Reference

| Status | Meaning | Typical use |
|---|---|---|
| 200 | OK | Successful retrieval or operation |
| 201 | Created | Resource successfully created |
| 204 | No Content | Successful operation without response body |
| 400 | Bad Request | Invalid request data |
| 401 | Unauthorized | Missing or invalid authentication |
| 403 | Forbidden | Permission denied |
| 404 | Not Found | Resource does not exist or is unavailable |
| 409 | Conflict | State or idempotency conflict |
| 422 | Unprocessable Entity | Business rule violation |
| 500 | Internal Server Error | Unexpected server error |

---

# 20. Multi-Shop Data Isolation

Every authenticated request must be scoped to the user's authorized shop.

The frontend must not be trusted to select or enforce shop ownership.

Example:

A user belonging to Shop A must not be able to retrieve, update, or delete records belonging to Shop B by changing an ID in the URL.

The backend must enforce shop-level access control for:

- Parties
- Products
- Purchases
- Sales
- Payments
- Inventory
- Reports
- Daily closing
- QR-related protected information
- Audit logs

The exact authorization rules must follow the approved role and permission model.

---

# 21. Contract Gaps and Team Review Checklist

The following points must be resolved before treating all examples as final implementation contracts.

| ID | Topic | Required decision |
|---|---|---|
| 1 | Daily gold price | Define confirmed price endpoints and schemas |
| 2 | Opening inventory | Define how opening stock is imported |
| 3 | Product ownership | Decide whether product creation returns `ownership_type` and what its default is |
| 4 | Pricing policy | Define backend configuration for profit and tax rates |
| 5 | Purity conversion | Confirm the approved purity conversion formula |
| 6 | Purchase valuation | Confirm how purchase totals are calculated |
| 7 | Sales returns | Approve or reject the proposed returns endpoint |
| 8 | Payment reversal | Approve or reject the proposed reversal endpoint |
| 9 | Party opening balances | Confirm endpoint and debit/credit semantics |
| 10 | Inventory report | Decide whether a separate report endpoint is needed |
| 11 | Daily closing | Define GET behavior, duplicate closing rules, and reopening rules |
| 12 | Audit logs | Define endpoint, filters, permissions, and response schema |
| 13 | QR response | Confirm the exact QR payload and public/private information |
| 14 | Ledger conventions | Confirm debit and credit meanings for money and gold |
| 15 | Idempotency | Confirm retention, key scope, and retry behavior |
| 16 | Tax compliance | Confirm the sale tax calculation with the accountant |
| 17 | Finalized snapshots | Confirm all applied pricing inputs are preserved |

---

# 22. Implementation Rules for Frontend and Backend

## Frontend

- Use the exact endpoint paths and field names defined in the approved contract.
- Do not send `profit_percent` or `tax_percent` as client-controlled sale fields.
- Do not calculate authoritative invoice totals independently.
- Treat backend-finalized invoice amounts as the source of truth.
- Display money and weight with appropriate precision.
- Keep draft and finalized invoice states separate.
- Never assume a draft invoice has changed inventory or account balances.
- Do not implement endpoints marked `PROPOSED` as final without team approval.
- Do not send a shop ID as a substitute for backend authorization.

## Backend

- Use decimal arithmetic for all financial and weight calculations.
- Validate all monetary, weight, purity, and quantity values.
- Enforce shop-level data isolation.
- Finalize invoices atomically.
- Prevent duplicate operations using idempotency.
- Preserve pricing snapshots at finalization.
- Keep money and physical gold ledgers separate.
- Keep customer-owned consignment gold separate from shop-owned stock.
- Do not edit finalized invoices directly.
- Use compensating entries for reversals.
- Record important operations in audit logs.

---

# 23. Version History

| Version | Date | Changes |
|---|---|---|
| 1.0 | Previous version | Initial API examples |
| 1.1 | November 2026 | Aligned examples with API Contract 1.2; updated parties, inventory, purchases, sales calculations, payments, reports, QR, daily closing, idempotency, errors, and proposed endpoints |

---

**End of Document**