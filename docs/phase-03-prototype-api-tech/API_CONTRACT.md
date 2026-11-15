# ZARVA — API EXAMPLES

**Project:** Zarva — Gold Shop Management & Accounting System  
**Document:** API Examples  
**Version:** 1.2  
**Status:** Phase 3 Submission — Ready for Team Review  
**Related Document:** API_CONTRACT.md  
**Last Updated:** November 2026

---

## 1. Purpose

This document provides practical request and response examples for the Zarva REST API.

All examples are aligned with `API_CONTRACT.md` version 1.2.

These examples are intended to help frontend and backend developers integrate with the API consistently.

**Important conventions:**

- Base URL: `/api/v1/`
- Request and response format: JSON
- Authentication: JWT Bearer Token
- Money unit: Toman
- Weight unit: Gram
- Weight, money, price, and percentage values use decimal strings.
- Purity is an integer representing parts per thousand.
- Quantity is a positive integer.
- The backend is responsible for authoritative financial calculations.
- Example IDs, tokens, and dates are illustrative.
- Proposed endpoints and unresolved business rules are explicitly identified.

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
      "role": "OWNER",
      "shop_id": 1
    }
  }
}
```

Invalid credentials return HTTP 401.

The frontend must use the access token for protected requests.

Token storage must follow the application's security policy.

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
    "role": "OWNER",
    "shop_id": 1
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

Invalid, expired, or revoked refresh tokens return HTTP 401.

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

### 2.5 Trusted Device

The trusted-device experience is part of the MVP requirements, but its exact registration and revocation mechanism is still open under `BD-14`.

The current API Contract does not define a separate device-registration endpoint.

Therefore, frontend and backend developers must not assume that a browser identifier alone authenticates a user or that trusted-device registration is already implemented.

---

## 3. Parties

A party may have one or more business roles, such as CUSTOMER and SUPPLIER.

### 3.1 Create a Party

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
  "roles": [
    "CUSTOMER",
    "SUPPLIER"
  ],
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
    "roles": [
      "CUSTOMER",
      "SUPPLIER"
    ],
    "notes": "Regular customer",
    "created_at": "2026-11-12T10:00:00Z"
  }
}
```

A party must have at least one supported role.

### 3.2 List Parties

**GET** `/api/v1/parties/?search=ali&role=CUSTOMER&page=1&page_size=20`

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
      "national_id": null,
      "roles": [
        "CUSTOMER",
        "SUPPLIER"
      ],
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

Response — 200 OK:

```json
{
  "data": {
    "id": 1,
    "full_name": "Ali Ahmadi",
    "phone": "09120000000",
    "national_id": null,
    "roles": [
      "CUSTOMER",
      "SUPPLIER"
    ],
    "notes": "Regular customer",
    "created_at": "2026-11-12T10:00:00Z"
  }
}
```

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

### 3.5 Party Validation

The backend must validate:

- `full_name` is present.
- `roles` contains at least one supported role.
- Phone and national ID formats follow the agreed validation policy.
- Historical transaction references are preserved.

Duplicate phone and national ID handling remains open under the API Contract.

---

## 4. Products and Inventory

A product represents an item's identity and specifications.

Creating a product does not automatically increase inventory.

Inventory balances are derived from inventory movements.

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
    "quantity": 1,
    "is_active": true
  }
}
```

This operation creates a product record only. It does not create an inventory movement or add shop-owned stock.

### 4.2 List Products

**GET** `/api/v1/products/?category=NEW_GOLD&purity=750&search=ring&page=1&page_size=20`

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
      "ownership_type": "SHOP_OWNED",
      "available_quantity": 1,
      "is_active": true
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

`available_quantity` is calculated by the backend.

### 4.3 Retrieve Product Details

**GET** `/api/v1/products/1/`

Response — 200 OK:

```json
{
  "data": {
    "id": 1,
    "name": "Gold Ring",
    "category": "NEW_GOLD",
    "purity": 750,
    "weight_grams": "5.250",
    "quantity": 1,
    "ownership_type": "SHOP_OWNED",
    "is_active": true
  }
}
```

### 4.4 Inventory Summary

**GET** `/api/v1/inventory/summary/`

Response — 200 OK:

```json
{
  "data": {
    "total_items": 120,
    "shop_owned_items": 110,
    "consigned_items": 10,
    "total_shop_owned_weight_grams": "800.500",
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

Customer-owned consignment gold must be distinguished from shop-owned inventory.

### 4.5 Inventory Movements

**GET** `/api/v1/inventory/movements/?product_id=1&movement_type=PURCHASE&date_from=2026-11-01&date_to=2026-11-30`

Example response:

```json
{
  "data": [
    {
      "id": 12,
      "product_id": 1,
      "movement_type": "PURCHASE",
      "quantity_change": 1,
      "weight_change_grams": "5.250",
      "source_type": "PURCHASE",
      "source_id": 101,
      "created_at": "2026-11-12T10:30:00Z"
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

Each movement must reference its source transaction where applicable.

### 4.6 Inventory Adjustment

**POST** `/api/v1/inventory/adjustments/`

Request:

```json
{
  "product_id": 1,
  "quantity_change": -1,
  "weight_change_grams": "-5.250",
  "reason": "Physical inventory correction"
}
```

Response — 201 Created:

```json
{
  "data": {
    "id": 13,
    "product_id": 1,
    "movement_type": "ADJUSTMENT",
    "quantity_change": -1,
    "weight_change_grams": "-5.250",
    "reason": "Physical inventory correction"
  }
}
```

Adjustments require appropriate permission and a mandatory reason.

The backend must validate the resulting stock balance according to the shop's approved stock policy.

### 4.7 Consigned Inventory

Supported ownership types:

- `SHOP_OWNED`
- `CONSIGNED`

A consigned item is physically held by the shop but remains owned by the customer.

Example product-list representation:

```json
{
  "data": [
    {
      "id": 2,
      "name": "Consigned Gold Bracelet",
      "category": "NEW_GOLD",
      "purity": 750,
      "weight_grams": "8.000",
      "quantity": 1,
      "ownership_type": "CONSIGNED",
      "available_quantity": 0,
      "is_active": true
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

The exact consignment intake, return, and sale workflows remain open under `BD-06`.

---

## 5. Purchase Workflow

Purchases represent gold bought by the shop from customers or suppliers.

A purchase draft must not affect inventory or account balances until finalized.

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
      "gold_price_per_gram_toman": "8000000",
      "reference_purity": 750,
      "ownership_type": "SHOP_OWNED"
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

The initial purchase base calculation is:

```text
Purchase Base Amount =
Weight × Gold Price per Gram
```

For this example:

```text
10.500 × 8,000,000 = 84,000,000 Toman
```

Purity conversion, deductions, and additional fees depend on the approved purchase pricing policy.

### 5.2 Retrieve a Purchase

**GET** `/api/v1/purchases/101/`

Example response:

```json
{
  "data": {
    "id": 101,
    "invoice_number": "PUR-000101",
    "party_id": 1,
    "invoice_date": "2026-11-12",
    "status": "DRAFT",
    "grand_total_toman": "84000000",
    "items": [
      {
        "description": "Used Gold Necklace",
        "category": "USED_GOLD",
        "purity": 750,
        "weight_grams": "10.500",
        "quantity": 1,
        "gold_price_per_gram_toman": "8000000",
        "reference_purity": 750,
        "ownership_type": "SHOP_OWNED"
      }
    ]
  }
}
```

### 5.3 Update a Purchase Draft

**PATCH** `/api/v1/purchases/101/`

Request:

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
    "grand_total_toman": "84000000",
    "finalized_at": "2026-11-12T10:30:00Z"
  }
}
```

Finalization must atomically:

- Validate the invoice and party.
- Validate item specifications and pricing.
- Create inventory movements.
- Create relevant money and/or gold ledger entries.
- Save pricing and calculation snapshots.
- Record the audit event.

---

## 6. Sales Workflow

Sales represent gold items sold by the shop.

The backend calculates and validates authoritative invoice totals.

The frontend must not submit or overwrite authoritative final totals.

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
      "wage_percent": "7.00"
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

The draft may contain a calculation preview, but the backend must calculate and validate the authoritative amounts during finalization.

### 6.2 Sales Calculation Model

The initial calculation model described by the shop owner is:

**Step 1 — Base Amount**

```text
Base Amount = Weight × Gold Price per Gram
```

**Step 2 — Wage**

```text
Wage Amount = Base Amount × Wage Percent / 100
```

**Step 3 — Profit**

```text
Profit Amount = Base Amount × 7 / 100
```

**Step 4 — Tax on Wage**

```text
Wage Tax = Wage Amount × 3 / 100
```

**Step 5 — Final Amount**

```text
Final Amount =
Base Amount
+ Wage Amount
+ Profit Amount
+ Wage Tax
```

The initial values are:

| Parameter | Initial value |
|---|---:|
| Profit rate | 7% |
| Wage tax rate | 3% |
| Wage rate | Depends on the item |

These are initial business assumptions, not confirmed legal tax rules.

### 6.3 Sales Calculation Example

Input:

- Weight: 5.250 grams
- Gold price per gram: 8,500,000 Toman
- Reference purity: 750
- Item purity: 750
- Wage rate: 7%
- Profit rate: 7%
- Wage tax rate: 3%

Calculation:

```text
Base Amount =
5.250 × 8,500,000
= 44,625,000

Wage Amount =
44,625,000 × 7%
= 3,123,750

Profit Amount =
44,625,000 × 7%
= 3,123,750

Wage Tax =
3,123,750 × 3%
= 93,712.50

Final Amount =
44,625,000
+ 3,123,750
+ 3,123,750
+ 93,712.50

= 50,966,212.50 Toman
```

Response example after finalization:

```json
{
  "data": {
    "id": 201,
    "status": "FINALIZED",
    "invoice_number": "SAL-000201",
    "base_amount_toman": "44625000",
    "wage_amount_toman": "3123750",
    "profit_amount_toman": "3123750",
    "wage_tax_toman": "93712.50",
    "grand_total_toman": "50966212.50",
    "finalized_at": "2026-11-12T11:00:00Z"
  }
}
```

This example assumes no purity adjustment because the item's purity equals the reference purity.

### 6.4 Retrieve a Sale

**GET** `/api/v1/sales/201/`

Example response:

```json
{
  "data": {
    "id": 201,
    "invoice_number": "SAL-000201",
    "party_id": 1,
    "invoice_date": "2026-11-12",
    "status": "DRAFT",
    "grand_total_toman": "0",
    "items": [
      {
        "product_id": 1,
        "description": "Gold Ring",
        "purity": 750,
        "weight_grams": "5.250",
        "quantity": 1,
        "wage_percent": "7.00"
      }
    ],
    "pricing_snapshot": {
      "gold_price_per_gram_toman": "8500000",
      "reference_purity": 750
    }
  }
}
```

### 6.5 Update a Sales Draft

**PATCH** `/api/v1/sales/201/`

Request:

```json
{
  "notes": "Updated sales note"
}
```

Only DRAFT sales may be updated.

### 6.6 Finalize a Sale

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
    "base_amount_toman": "44625000",
    "wage_amount_toman": "3123750",
    "profit_amount_toman": "3123750",
    "wage_tax_toman": "93712.50",
    "grand_total_toman": "50966212.50",
    "finalized_at": "2026-11-12T11:00:00Z"
  }
}
```

Finalization must atomically:

- Validate stock availability.
- Validate product ownership and sale eligibility.
- Calculate and persist final totals.
- Create inventory movements.
- Create money and/or gold account entries.
- Save pricing and calculation snapshots.
- Record the audit event.

### 6.7 Calculation Snapshot

A finalized sale must preserve the values used in its calculation, including:

- Gold price per gram.
- Reference purity.
- Item purity.
- Weight and quantity.
- Wage percentage and amount.
- Profit percentage and amount.
- Tax percentage and amount.
- Applied calculation policy/version.
- Calculated line total.
- Final invoice total.

Changing the daily gold price or calculation settings must never change a historical finalized invoice.

### 6.8 Purity Conversion

The API Contract proposes the following conversion model:

```text
Purity Factor = Item Purity / Reference Purity

Adjusted Base Amount =
Weight × Gold Price per Gram × Purity Factor
```

This is a proposed model only. It must not be treated as a confirmed rule until the relevant business policy is approved.

---

## 7. Invoice Lifecycle, Returns, and Reversals

Supported invoice statuses:

- `DRAFT`
- `FINALIZED`
- `REVERSED`

Allowed transitions:

```text
DRAFT → FINALIZED → REVERSED
```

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

Response — 200 OK:

```json
{
  "data": {
    "invoice_id": 101,
    "status": "REVERSED",
    "reversal_id": 401,
    "reversed_at": "2026-11-12T12:00:00Z"
  }
}
```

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

Response — 200 OK:

```json
{
  "data": {
    "invoice_id": 201,
    "status": "REVERSED",
    "reversal_id": 402,
    "reversed_at": "2026-11-12T12:05:00Z"
  }
}
```

Reversal creates compensating inventory and account ledger entries.

The original invoice and audit history remain available.

### 7.3 Reversal Versus Physical Return

A reversal and a physical return are different operations.

- Reversal compensates for the effects of an incorrect finalized transaction.
- A physical return represents gold actually returned to the shop or customer.
- A reversal must not increase stock unless the physical inventory situation justifies that movement.
- Return operations must reference the original transaction where applicable.

### 7.4 Partial Returns

The following endpoint is proposed in the API Contract but is not yet a finalized implementation requirement:

**POST** `/api/v1/sales/201/returns/`

Illustrative request:

```json
{
  "items": [
    {
      "original_item_id": 1,
      "quantity": 1,
      "weight_grams": "2.500",
      "physical_item_received": true
    }
  ],
  "reason": "Partial customer return"
}
```

This example is illustrative only. The exact request and response schema must be approved before implementation.

The return workflow must define returned quantity and weight, physical receipt, money and gold account adjustments, and previous payment reconciliation.

### 7.5 Payments on Reversed Invoices

Payments already recorded against a reversed invoice must not be silently deleted or ignored.

The backend must preserve payment history and record any required refund, credit, or outstanding balance adjustment.

The exact settlement policy remains open.

---

## 8. Payments

Payments may represent money or gold.

These are separate payment types and must update the appropriate ledger.

### 8.1 Create a Money Payment

**POST** `/api/v1/payments/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: payment-money-301
Content-Type: application/json
```

Request:

```json
{
  "party_id": 1,
  "invoice_id": 201,
  "payment_type": "MONEY",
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
    "payment_type": "MONEY",
    "direction": "RECEIVED",
    "amount_toman": "20000000",
    "payment_method": "CASH",
    "payment_date": "2026-11-12"
  }
}
```

Supported directions:

- `RECEIVED`
- `PAID`

Supported payment methods:

- `CASH`
- `CARD`
- `BANK_TRANSFER`
- `OTHER`

### 8.2 Create a Gold Payment

**POST** `/api/v1/payments/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: payment-gold-302
Content-Type: application/json
```

Request:

```json
{
  "party_id": 1,
  "invoice_id": 201,
  "payment_type": "GOLD",
  "direction": "RECEIVED",
  "weight_grams": "2.500",
  "purity": 750,
  "payment_date": "2026-11-12",
  "description": "Gold settlement"
}
```

Illustrative response — 201 Created:

```json
{
  "data": {
    "id": 302,
    "party_id": 1,
    "invoice_id": 201,
    "payment_type": "GOLD",
    "direction": "RECEIVED",
    "weight_grams": "2.500",
    "purity": 750,
    "payment_date": "2026-11-12"
  }
}
```

A gold payment updates the gold ledger, not the money ledger.

### 8.3 List Payments

**GET** `/api/v1/payments/?party_id=1&invoice_id=201&payment_type=MONEY&direction=RECEIVED&page=1&page_size=20`

Example response:

```json
{
  "data": [
    {
      "id": 301,
      "party_id": 1,
      "invoice_id": 201,
      "payment_type": "MONEY",
      "direction": "RECEIVED",
      "amount_toman": "20000000",
      "payment_method": "CASH",
      "payment_date": "2026-11-12"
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

### 8.4 Payment Reversal

The following endpoint is proposed in the API Contract:

**POST** `/api/v1/payments/301/reverse/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: payment-reverse-301
Content-Type: application/json
```

Request:

```json
{
  "reason": "Incorrect payment entry"
}
```

Illustrative response:

```json
{
  "data": {
    "payment_id": 301,
    "status": "REVERSED",
    "reversal_id": 501,
    "reversed_at": "2026-11-12T13:00:00Z"
  }
}
```

This response is illustrative. The final response schema and refund behavior require team approval.

### 8.5 Payment Rules

- Payments must reference a valid party.
- Invoice-linked payments must reference an invoice belonging to the same party and shop.
- Invoice total and paid amount must remain separate.
- Gold payments must preserve weight and purity.
- Payment corrections must preserve the original record.
- Overpayments and payments without invoices require explicit business rules.

---

## 9. Party Balances and Ledger

Money and gold balances are maintained separately.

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

Definitions are from the shop's perspective:

- `receivable_from_party_toman`: money the party owes the shop.
- `payable_to_party_toman`: money the shop owes the party.
- `gold_owed_by_party_grams`: gold the party owes the shop.
- `gold_owed_to_party_grams`: gold the shop owes the party.

Different gold purities must not be combined without an explicit conversion rule.

### 9.2 Retrieve a Party Ledger

**GET** `/api/v1/parties/1/ledger/?date_from=2026-11-01&date_to=2026-11-30&type=GOLD`

Example response:

```json
{
  "data": [
    {
      "entry_id": 701,
      "entry_type": "GOLD_PAYMENT",
      "direction": "RECEIVED",
      "weight_grams": "2.500",
      "purity": 750,
      "source_type": "PAYMENT",
      "source_id": 302,
      "transaction_date": "2026-11-12",
      "running_balance_grams": "0.000"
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

The ledger must return chronological entries, source references, and running balances.

### 9.3 Opening Party Balances

The following endpoint is proposed in the API Contract:

**POST** `/api/v1/parties/1/opening-balances/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: opening-balance-party-1
Content-Type: application/json
```

Request:

```json
{
  "money_balance_toman": "5000000",
  "gold_balances": [
    {
      "purity": 750,
      "weight_grams": "2.500"
    }
  ],
  "effective_date": "2026-11-01",
  "notes": "Opening balance migrated from paper ledger"
}
```

Illustrative response:

```json
{
  "data": {
    "id": 801,
    "party_id": 1,
    "effective_date": "2026-11-01",
    "status": "RECORDED"
  }
}
```

Opening balances must create ledger entries and must not overwrite existing history.

The endpoint's final response schema and migration workflow require approval.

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

Illustrative response:

```json
{
  "data": {
    "date_from": "2026-11-01",
    "date_to": "2026-11-30",
    "total_sales_toman": "50966212.50",
    "invoice_count": 1
  }
}
```

### 10.3 Purchases Report

**GET** `/api/v1/reports/purchases/?date_from=2026-11-01&date_to=2026-11-30`

Illustrative response:

```json
{
  "data": {
    "date_from": "2026-11-01",
    "date_to": "2026-11-30",
    "total_purchases_toman": "84000000",
    "invoice_count": 1
  }
}
```

### 10.4 Inventory Report

**GET** `/api/v1/reports/inventory/?category=NEW_GOLD&ownership_type=SHOP_OWNED`

This endpoint is proposed in the API Contract.

Illustrative response:

```json
{
  "data": [
    {
      "category": "NEW_GOLD",
      "ownership_type": "SHOP_OWNED",
      "quantity": 80,
      "weight_grams": "500.000"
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

Reports must include only authorized shop data.

Reversed transactions must not be counted as active transactions. Return and reversal treatment must follow approved report definitions.

---

## 11. QR and Digital Product Identity

QR functionality is included in the MVP.

### 11.1 Retrieve Product QR Information

**GET** `/api/v1/products/1/qr/`

Response — 200 OK:

```json
{
  "data": {
    "product_id": 1,
    "qr_code_id": "ZARVA-ITEM-000001",
    "qr_payload": "ZARVA-ITEM-000001"
  }
}
```

The QR payload must not contain sensitive customer or financial information.

### 11.2 Generate or Regenerate QR

**POST** `/api/v1/products/1/qr/`

Illustrative response:

```json
{
  "data": {
    "product_id": 1,
    "qr_code_id": "ZARVA-ITEM-000001",
    "qr_payload": "ZARVA-ITEM-000001"
  }
}
```

QR generation must not create a duplicate product record.

### 11.3 Lookup by QR

**GET** `/api/v1/qr/ZARVA-ITEM-000001/`

Response — 200 OK:

```json
{
  "data": {
    "product_id": 1,
    "name": "Gold Ring",
    "category": "NEW_GOLD",
    "purity": 750,
    "weight_grams": "5.250",
    "ownership_type": "SHOP_OWNED"
  }
}
```

Only authorized users may retrieve product information.

The exact QR asset format, printing behavior, and individual-item versus grouped-stock relationship must be finalized with the product data model.

---

## 12. Daily Closing

Daily closing is part of the MVP.

The following endpoints are proposed in the API Contract.

### 12.1 Retrieve Daily Closing

**GET** `/api/v1/daily-closing/?date=2026-11-12`

Illustrative response:

```json
{
  "data": {
    "id": 501,
    "closing_date": "2026-11-12",
    "status": "CLOSED",
    "created_at": "2026-11-12T18:00:00Z"
  }
}
```

### 12.2 Create Daily Closing

**POST** `/api/v1/daily-closing/`

Headers:

```http
Authorization: Bearer <access_token>
Idempotency-Key: daily-close-2026-11-12
Content-Type: application/json
```

Request:

```json
{
  "closing_date": "2026-11-12",
  "notes": "Daily closing"
}
```

Illustrative response — 201 Created:

```json
{
  "data": {
    "id": 501,
    "closing_date": "2026-11-12",
    "status": "CLOSED",
    "created_at": "2026-11-12T18:00:00Z"
  }
}
```

The closing should preserve a snapshot of relevant totals, including:

- Sales totals.
- Purchase totals.
- Money received and paid.
- Relevant gold movements.
- Closing inventory summary.
- Outstanding party balances, where applicable.

The exact closing calculations and reopening permissions remain open under `BD-16`.

---

## 13. Audit Logs

The audit endpoint is proposed in the API Contract.

### 13.1 Retrieve Audit Logs

**GET** `/api/v1/audit-logs/?resource_type=SALE&resource_id=201&date_from=2026-11-01`

Illustrative response:

```json
{
  "data": [
    {
      "id": 901,
      "actor_id": 1,
      "shop_id": 1,
      "action": "SALE_FINALIZED",
      "resource_type": "SALE",
      "resource_id": 201,
      "timestamp": "2026-11-12T11:00:00Z",
      "reason": null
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

Audit logs must:

- Preserve important business actions.
- Exclude sensitive credentials and tokens.
- Be accessible only to authorized users.
- Preserve the history of financial and inventory-changing operations.

The final audit response schema and access permissions remain open under `TD-02`.

---

## 14. Opening Inventory Migration

The MVP requires migration of opening inventory from the shop's existing paper records.

The API Contract identifies `OPENING_BALANCE` as an inventory movement type and includes opening balance support for party accounts.

However, it does not yet define a dedicated opening-inventory creation endpoint or request schema.

Therefore, the following is a **contract gap**, not an implemented API example.

Before implementation, the team must define:

- Whether opening inventory is recorded per physical product or as grouped stock.
- How ownership is represented.
- How purity, weight, and quantity are recorded.
- How the opening date is stored.
- Which permissions are required.
- How duplicate migration requests are prevented.
- How the operation creates inventory ledger and audit records.

The team should add an explicit endpoint to `API_CONTRACT.md` before frontend integration.

---

## 15. Daily Gold Price

The MVP requires daily gold price management and historical price snapshots.

The current API Contract describes pricing snapshots in purchase and sales requests but does not define a dedicated endpoint for retrieving or managing the daily gold price.

Therefore, no final endpoint example is defined here.

Before implementation, the contract must specify:

- How the current gold price is retrieved.
- How an authorized user records or updates a price.
- Which purity the reference price represents.
- Whether price history is retained.
- Whether manual price overrides are allowed.
- How the selected price is preserved in finalized invoices.

A dedicated pricing endpoint and response schema must be agreed upon before frontend integration.

---

## 16. Error Response Examples

All errors follow the standard structure defined in `API_CONTRACT.md`.

### 16.1 Validation Error — 400 Bad Request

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

### 16.2 Authentication Error — 401 Unauthorized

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

### 16.3 Invalid Credentials — 401 Unauthorized

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "The username or password is incorrect.",
    "details": {}
  }
}
```

### 16.4 Permission Error — 403 Forbidden

```json
{
  "error": {
    "code": "PERMISSION_DENIED",
    "message": "You do not have permission to perform this action.",
    "details": {}
  }
}
```

### 16.5 Resource Not Found — 404 Not Found

Example: requesting a resource that does not exist or is not accessible within the user's authorized shop.

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "details": {}
  }
}
```

### 16.6 Invalid Invoice Status — 409 Conflict

Example: attempting to finalize an invoice that has already been finalized.

```json
{
  "error": {
    "code": "INVALID_INVOICE_STATUS",
    "message": "The invoice cannot be finalized in its current state.",
    "details": {
      "status": [
        "Only DRAFT invoices can be finalized."
      ]
    }
  }
}
```

### 16.7 Idempotency Conflict — 409 Conflict

Example: reusing an idempotency key with a different request payload.

```json
{
  "error": {
    "code": "IDEMPOTENCY_CONFLICT",
    "message": "This idempotency key has already been used with a different request payload.",
    "details": {}
  }
}
```

### 16.8 Insufficient Stock — 422 Unprocessable Entity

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

### 16.9 Cross-Shop Access Denied

The API Contract requires cross-shop access to be denied. Depending on the resource-disclosure policy, the backend may return 403 or 404.

Example using the proposed error code:

```json
{
  "error": {
    "code": "CROSS_SHOP_ACCESS_DENIED",
    "message": "The requested resource is not accessible.",
    "details": {}
  }
}
```

The exact HTTP status and error-code mapping must be finalized by the backend team.

---

## 17. Idempotency and Duplicate Prevention

Critical POST operations must support:

```http
Idempotency-Key: <unique-client-generated-key>
```

This applies at least to:

- Purchase finalization.
- Sale finalization.
- Payment creation.
- Invoice reversal.
- Payment reversal.
- Opening balance creation.
- Daily closing creation.

### 17.1 Example: Payment Creation

First request:

```http
POST /api/v1/payments/
Authorization: Bearer <access_token>
Idempotency-Key: payment-money-301
Content-Type: application/json
```

Request body:

```json
{
  "party_id": 1,
  "invoice_id": 201,
  "payment_type": "MONEY",
  "direction": "RECEIVED",
  "amount_toman": "20000000",
  "payment_method": "CASH",
  "payment_date": "2026-11-12",
  "description": "Partial payment"
}
```

Expected behavior:

1. The first successful request creates the payment and returns HTTP 201.
2. Repeating the same request with the same key and same payload must not create another payment.
3. The server returns the original successful result for the repeated request.
4. Reusing the same key with a different payload returns HTTP 409 with `IDEMPOTENCY_CONFLICT`.

The idempotency record and the financial operation must be coordinated transactionally.

### 17.2 Important Frontend Rule

A new idempotency key should be generated for a new logical operation.

A retry of the same logical operation must reuse its original key.

The exact retention period and storage strategy remain open under `TD-01`.

---

## 18. Important Frontend Integration Rules

The frontend team must follow these rules:

1. Send the access token in the `Authorization` header for protected endpoints.
2. Use the exact field names and JSON structures defined by the API.
3. Send weight and money values as decimal strings.
4. Send percentage values as percentage points. For example, `"7.00"` means 7%.
5. Never calculate or overwrite authoritative invoice totals on the client.
6. Treat backend responses as the source of truth.
7. Show validation errors next to relevant form fields where possible.
8. Distinguish between `DRAFT`, `FINALIZED`, and `REVERSED` invoices.
9. Do not allow finalized invoices to be silently edited or deleted.
10. Use an idempotency key for critical POST operations.
11. Refresh displayed inventory and balances after successful finalized transactions.
12. Handle loading, success, validation, authentication, permission, and server-error states.
13. Do not assume that hiding a frontend button is sufficient authorization.
14. Never trust a client-provided `shop_id` as proof of access.
15. Do not treat consigned gold as shop-owned inventory.
16. Preserve historical invoice values even when the current gold price changes.
17. Do not implement unresolved business policies as hard-coded assumptions.

---

## 19. Backend Implementation Notes

The backend team should ensure that:

- Decimal-safe types are used for weights, money, prices, and percentages.
- Floating-point arithmetic is not used for financial calculations.
- Financial and inventory-changing operations use database transactions.
- Draft invoices do not affect inventory or balances.
- Finalized invoices preserve their original calculation snapshots.
- Reversals create compensating ledger entries.
- Inventory balances are derived from inventory movements.
- Gold and monetary balances are maintained separately.
- Customer-owned consignment gold is not treated as shop-owned inventory.
- Shop-level data isolation is enforced on every business endpoint.
- Idempotency records are scoped to the authorized shop and agreed operation scope.
- Concurrent requests cannot execute the same financial operation twice.
- Sensitive actions generate audit events.
- Historical records are not silently overwritten.
- Backend calculations follow approved business policies rather than client-provided totals.

---

## 20. Open Decisions and Contract Gaps

The following items must be resolved before the corresponding functionality is implemented as a finalized API.

| Item | Current status | Required action |
|---|---|---|
| Daily gold price management | Contract gap | Define current-price and price-history endpoints |
| Opening inventory migration | Contract gap | Define explicit opening-inventory endpoint and schema |
| Trusted device registration | Open — BD-14 | Define registration, expiry, and revocation |
| Purchase purity conversion | Open — BD-01 | Confirm business pricing policy |
| Sales purity conversion | Open — BD-01 | Confirm category-specific conversion rules |
| Legal tax calculation | Open — BD-02, BD-04 | Confirm with accountant |
| Profit rate applicability | Open — BD-03 | Confirm applicable product categories |
| Consignment workflows | Open — BD-06 | Define intake, return, and sale behavior |
| Negative stock | Open — BD-09 | Confirm shop policy |
| Partial returns | Open — BD-10 | Define request, response, and accounting effects |
| Payment reversal and refunds | Open — BD-11, BD-12 | Approve settlement behavior |
| Monetary rounding | Open — BD-13 | Define calculation precision and final rounding |
| Inventory item modeling | Open — BD-15 | Confirm individual versus grouped stock |
| Daily closing | Open — BD-16 | Define totals, snapshots, and reopening |
| Opening balances and migration | Proposed — BD-17 | Approve migration workflow |
| Idempotency implementation | Open — TD-01 | Define retention and concurrency behavior |
| Audit response schema | Open — TD-02 | Finalize fields and access permissions |
| Error catalog | Open — TD-03 | Agree on final code and HTTP status mapping |
| Response schemas | Open — TD-04 | Finalize list and detail responses |

These items must be tracked and updated as the business owner and technical team confirm them.

Unresolved decisions must not be silently converted into hard-coded production behavior.

---

## 21. Scope and Maintenance

These examples are aligned with `API_CONTRACT.md` version 1.2.

They cover the documented MVP endpoints and clearly label proposed operations and contract gaps.

If an endpoint, field, response, status code, or business rule changes, both documents must be updated and reviewed by the frontend and backend teams.

The API Contract remains the primary integration reference.

The API Examples document provides practical illustrations and must not override the contract.

**End of Document**