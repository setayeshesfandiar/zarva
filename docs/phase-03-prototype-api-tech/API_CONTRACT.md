# ZARVA — API CONTRACT

**Project:** Zarva — Gold Shop Management & Accounting System  
**Document:** API Contract  
**Version:** 1.3  
**Status:** Phase 3 Submission — Ready for Team Review  
**Last Updated:** December 2026

---

## Change Log

### Version 1.4

- Added optional per-line manual purchase price per gram, with market-rate fallback.
- Documented purchase preview, persistence, and output behavior for manual pricing.

### Version 1.3

- Aligned invoice routes and request fields with the implemented shared invoice API.
- Documented invoice preview and current draft/finalization behavior.
- Clarified optional per-line wage override with shop-default fallback.
- Documented the atomic inventory opening-balance endpoint for the new-item form.
- Updated reversal and return routes to match the current implementation.

### Version 1.2

- Updated the initial sales calculation model based on the shop owner's explanation.
- Corrected the inconsistent sales calculation example.
- Clarified the distinction between product records and inventory movements.
- Added party roles and clarified customer/supplier classification.
- Added explicit ownership tracking for consigned gold.
- Clarified purchase pricing fields and calculation responsibilities.
- Expanded payment, account ledger, reversal, and idempotency rules.
- Added proposed API endpoints for QR-based item identification and daily closing.
- Added opening inventory and balance migration support.
- Expanded validation, error handling, audit, and multi-shop security rules.
- Identified unresolved business decisions instead of treating assumptions as confirmed rules.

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
- Inventory and accounting behavior
- Integration requirements between frontend and backend

The API is designed for a modular monolithic backend using Django REST Framework and PostgreSQL.

This document is the shared integration reference for the frontend and backend teams. Proposed or unresolved business rules must be confirmed before production use.

---

## 2. General API Conventions

### 2.1 Base URL

```text
/api/v1/
```

### 2.2 Data Format

- Request and response bodies use JSON.
- Character encoding is UTF-8.
- Field names use `snake_case`.
- Dates use ISO 8601 format (`YYYY-MM-DD`).
- Date-time values are stored and returned in UTC.
- All endpoints use the standard response structure defined below unless explicitly stated otherwise.

### 2.3 Units and Precision

| Field | Unit | Format |
|---|---|---|
| Weight | Gram | Decimal string, up to 3 decimal places |
| Money | Toman | Decimal string |
| Gold price | Toman per gram | Decimal string |
| Purity | Parts per thousand | Integer |
| Quantity | Piece | Positive integer |
| Percentage | Percent | Decimal string |

Examples:

```json
{
  "weight_grams": "12.350",
  "amount_toman": "125000000",
  "gold_price_per_gram_toman": "8500000",
  "purity": 750,
  "quantity": 2,
  "wage_percent": "7.00"
}
```

**Important rules:**

- Monetary and weight values must use decimal-safe types in the backend.
- Floating-point arithmetic must not be used for financial calculations.
- All monetary amounts are denominated in Toman.
- Percentage values are expressed as percentage points. For example, `"7.00"` means 7%, not 0.07%.
- The backend must validate decimal precision and reject invalid values rather than silently truncating them.
- Final monetary rounding rules must be configurable or explicitly documented before production use.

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
      "weight_grams": [
        "This field is required."
      ]
    }
  }
}
```

The `details` field may contain field-specific validation errors or relevant business-rule information.

### 2.6 HTTP Status Codes

| Status | Meaning |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 204 | Successful request with no response body |
| 400 | Invalid request format or validation error |
| 401 | Authentication required or token invalid |
| 403 | Permission denied |
| 404 | Resource not found or not accessible in the current shop |
| 409 | Business rule conflict or idempotency conflict |
| 422 | Semantically invalid operation |
| 500 | Internal server error |

### 2.7 Pagination

List endpoints support:

```text
?page=1&page_size=20
```

- Default page size: 20
- Maximum page size: 100
- Invalid page values must return a validation error.
- List endpoints should use consistent pagination response structures.

### 2.8 Common Filtering and Sorting

Where applicable, list endpoints may support:

- `search`
- `date_from`
- `date_to`
- `status`
- `page`
- `page_size`
- `ordering`

Only documented filters are supported by each endpoint. The backend must validate filter values.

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
      "role": "OWNER",
      "shop_id": 1
    }
  }
}
```

Invalid credentials return 401.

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

Invalid, expired, or revoked refresh tokens return 401.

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
    "role": "OWNER",
    "shop_id": 1
  }
}
```

### 3.5 Authorization Rules

- Authentication is required for all business endpoints.
- Permissions must be enforced by the backend.
- Users can only access data belonging to shops they are authorized to use.
- Shop context must be determined from authenticated user membership, not trusted from arbitrary client input.
- Owner and authorized staff permissions must be enforced server-side.
- Hiding a frontend button does not count as authorization.
- Unauthorized access to another shop's records must be denied even if the requester knows the record ID.

### 3.6 Trusted Device and Session Policy

The MVP user requirements include a trusted-device experience.

However, the exact device registration and automatic-login policy has not yet been finalized.

The implementation must not treat a browser identifier alone as proof of identity.

Before production, the team must define:

- How a device becomes trusted.
- Whether device approval requires an initial login or owner confirmation.
- Token expiry and refresh behavior.
- How a device or session can be revoked.
- What happens when a password changes.
- Whether multiple trusted devices are permitted.

**Status: OPEN — authentication policy decision required.**

The JWT login, refresh, and logout endpoints above remain the initial authentication contract.

---

## 4. Parties (Customers and Suppliers)

A party represents a customer, supplier, or another business contact.

A party may have more than one business role. For example, the same person may both buy gold from and sell gold to the shop.

### 4.1 List Parties

**GET** `/api/v1/parties/`

Optional query parameters:

```text
?search=ali&role=CUSTOMER&page=1&page_size=20
```

Response:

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

Supported roles:

- CUSTOMER
- SUPPLIER
- OTHER

### 4.2 Create Party

**POST** `/api/v1/parties/`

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

Response — 201:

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

### 4.3 Retrieve and Update Party

**GET** `/api/v1/parties/{id}/`

**PATCH** `/api/v1/parties/{id}/`

Only permitted editable fields may be updated.

### 4.4 Party Validation Rules

- `full_name` is required.
- `roles` must contain at least one supported role.
- Phone and national ID formats must be validated according to the agreed local format.
- Duplicate phone or national ID handling must follow a documented shop policy.
- A party must not be deleted if doing so would break historical transaction references. Deactivation is preferred.

**Status: OPEN — duplicate contact policy and exact validation rules require team agreement.**

---

## 5. Products and Inventory

Products represent gold items or other inventory items managed by the shop.

The API distinguishes between:

- **Product:** The identity and specifications of an item.
- **Inventory movement:** A recorded change in the shop's physical holdings.
- **Inventory balance:** The result of inventory movements, not a manually overwritten number.

Creating a product does not automatically increase inventory.

### 5.1 List Products

**GET** `/api/v1/products/`

Optional filters:

```text
?category=NEW_GOLD&purity=750&search=ring&page=1&page_size=20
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
    "quantity": 1,
    "is_active": true
  }
}
```

Creating a product through `POST /api/v1/products/` does not create an inventory movement.

For the frontend's **new inventory item / opening stock form**, use the atomic endpoint:

**POST** `/api/v1/inventory/opening-balances/`

Request:

```json
{
  "name": "Gold Ring",
  "category": "NEW_GOLD",
  "purity": 750,
  "weight_grams": "5.250",
  "quantity": 1,
  "ownership_type": "SHOP_OWNED",
  "description": "18-karat gold ring"
}
```

For consigned stock, send `"ownership_type": "CONSIGNED"` and a valid `owner_party` ID belonging to the current shop.

The endpoint atomically creates the product and its `OPENING_BALANCE` inventory movement. Its 201 response contains both `data.product` and `data.movement`. The movement weight is the unit weight multiplied by quantity. If either creation fails, neither record is persisted.

Use `POST /api/v1/products/` only when creating a product record without adding opening stock.

### 5.3 Product Detail

**GET** `/api/v1/products/{id}/`

Returns the product specifications and relevant inventory information.

### 5.4 Inventory Summary

**GET** `/api/v1/inventory/summary/`

Response:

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

The response must distinguish shop-owned gold from customer-owned consignment gold.

The exact summary fields may be expanded as reporting requirements are finalized.

### 5.5 Inventory Movements

**GET** `/api/v1/inventory/movements/`

Optional filters:

```text
?product_id=1&movement_type=PURCHASE&date_from=2026-11-01&date_to=2026-11-30
```

Each movement must reference its source transaction where applicable.

Movement types:

- OPENING_BALANCE
- PURCHASE
- SALE
- RETURN
- EXCHANGE
- ADJUSTMENT
- REVERSAL

Inventory movements must be recorded as ledger entries. Existing movements must not be silently overwritten.

### 5.6 Inventory Adjustment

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

Response — 201:

```json
{
  "data": {
    "id": 12,
    "product_id": 1,
    "movement_type": "ADJUSTMENT",
    "quantity_change": -1,
    "weight_change_grams": "-5.250",
    "reason": "Physical inventory correction"
  }
}
```

Rules:

- Adjustments require appropriate permission.
- A reason is mandatory.
- The adjustment must be recorded in the inventory ledger and audit log.
- The backend must validate that the resulting inventory balance is allowed by the shop's stock policy.

### 5.7 Inventory Ownership and Consignment

Inventory ownership must be explicit.

Supported ownership types:

- `SHOP_OWNED`
- `CONSIGNED`

Customer-owned consignment gold is physically held by the shop but is not an asset owned by the shop.

Consigned items must:

- Be linked to the relevant party where known.
- Be distinguishable from shop-owned inventory.
- Be excluded from shop-owned inventory totals.
- Not be treated as freely available shop-owned stock.
- Preserve ownership information through movements and transactions.

**Status: OPEN — exact consignment intake, return, and sale workflows require business confirmation.**

### 5.8 Stock Availability

`available_quantity` must be calculated by the backend.

It must not include:

- Customer-owned consignment items available only under a separate authorization.
- Items already sold.
- Items reserved for another transaction, if reservation functionality is implemented.

Whether the MVP allows negative stock is an unresolved business decision.

### 5.9 Product Identity and Inventory Structure

The MVP requires item identification and QR support.

The final database design must distinguish a unique physical item from an aggregate quantity of identical items where necessary.

The team must confirm whether all physical gold items receive individual records or whether identical items can be represented as grouped stock.

**Status: OPEN — product and stock-unit modeling decision required.**

---

## 6. Invoices — Sales and Purchases

The backend implements sales and purchases through one invoice resource. The invoice type is selected with `invoice_type`; there are no separate `/sales/` or `/purchases/` routes.

Supported invoice types:

- `SALE`
- `PURCHASE`

### 6.1 List Invoices

**GET** `/api/v1/invoices/`

Supported query parameters:

```text
?invoice_type=SALE&status=FINALIZED&search=Ali&page=1&page_size=20
```

- `invoice_type`: `SALE` or `PURCHASE`
- `status`: invoice lifecycle status
- `search`: invoice number, party name, or party phone
- Pagination: `page`, `page_size` (default 20, maximum 100)

The response contains `data` and `pagination`.

### 6.2 Preview Invoice

**POST** `/api/v1/invoices/preview/`

The request uses the same item structure as invoice creation. Preview calculates amounts without creating an invoice, inventory movement, or ledger entry.

Example — sale preview:

```json
{
  "invoice_type": "SALE",
  "party_id": 1,
  "invoice_date": "2026-11-12",
  "items": [
    {
      "product_id": 1,
      "quantity": 1,
      "weight_grams": "5.250",
      "wage_percent": "7.00",
      "description": "Gold Ring"
    }
  ],
  "notes": ""
}
```

Example — purchase preview:

```json
{
  "invoice_type": "PURCHASE",
  "party_id": 1,
  "items": [
    {
      "item_name": "Used Gold Necklace",
      "category": "USED_GOLD",
      "purity": 750,
      "weight_grams": "10.500",
      "quantity": 1,
      "ownership_type": "SHOP_OWNED"
    }
  ]
}
```

The preview response is wrapped in `data` and includes:

- `invoice_type`
- `gold_rate`: current effective rate ID, rate per gram, karat, and effective date
- `pricing`: shop defaults for karat, wage, profit, and tax
- `items`: product/item details, applied percentages, and calculated line amounts
- `totals`: subtotal, wage, profit, tax, and total amount

A missing effective gold rate returns `GOLD_RATE_NOT_FOUND` (400).

### 6.3 Create Invoice Draft

**POST** `/api/v1/invoices/`

Common fields:

- `invoice_type` (required): `SALE` or `PURCHASE`
- `party_id` (optional, nullable): active party belonging to the authenticated shop
- `invoice_date` (optional; defaults to the current local date)
- `items` (required, non-empty)
- `notes` (optional)

For a **sale**, each item must contain:

| Field | Requirement |
|---|---|
| `product_id` | Required; active product in the current shop |
| `quantity` | Required positive integer |
| `weight_grams` | Required decimal, up to 3 places, at least 0.001 |
| `wage_percent` | Optional decimal from 0 to 100, up to 2 places |
| `description` | Optional |

Purity, product name, category, and ownership are taken from the selected inventory product. If the client sends `purity`, it must match the product's purity. The client must not submit an authoritative gold rate, profit, tax, or line total.

For a **purchase**, each item must contain:

| Field | Requirement |
|---|---|
| `item_name` | Required |
| `category` | Optional supported invoice-item category |
| `purity` | Required integer from 1 to 1000 |
| `weight_grams` | Required decimal, up to 3 places, at least 0.001 |
| `quantity` | Required positive integer |
| `ownership_type` | Optional; defaults to `SHOP_OWNED` |
| `purchase_price_per_gram` | Optional decimal in Toman, minimum 0.01, up to 2 decimal places; applies only to purchases |
| `owner_party_id` | Required for `CONSIGNED`; must belong to this shop |
| `description` | Optional |

`product_id` is not accepted for purchase items. `wage_percent` is not applicable to purchases and is rejected if supplied. `purchase_price_per_gram` is not applicable to sales and is rejected if supplied.

For purchases, if `purchase_price_per_gram` is supplied, the backend calculates the line base amount as `weight_grams × purchase_price_per_gram` (rounded to two monetary decimal places). This negotiated price is used for both preview and invoice creation, and is preserved in the line's `calculation_snapshot` and returned as `purchase_price_per_gram`. If omitted, the existing market gold-rate and purity conversion calculation remains in effect. The field represents the price of one gram in Toman, not the total line amount.

A successful create returns HTTP 201 with the serialized invoice under `data`, including its ID, invoice number, type, status (`DRAFT`), items, calculation totals, and snapshots.

Creating a draft does not change inventory or party balances. The invoice and its line items are created atomically. The current effective gold rate is selected by the backend and its values are snapshotted; the frontend must not supply the authoritative rate or totals.

### 6.4 Wage, Profit, Tax, and Rate Rules

For sales:

- If an item supplies `wage_percent`, that value is used for that line only.
- If it omits `wage_percent`, the shop's `default_wage_percent` is used.
- Profit and tax percentages always come from the shop's `default_profit_percent` and `default_tax_percent`; the client cannot override them.
- Preview and invoice creation use the same per-line wage rule.
- The applied values and calculation results are stored on each invoice line and in its calculation snapshot.

For purchases, wage, profit, and tax are zero. An optional `purchase_price_per_gram` overrides the market-rate-derived base amount for that purchase line only; if omitted, the existing market-rate calculation is used. The selected manual price is preserved in the calculation snapshot.

The backend selects the latest gold-rate record whose `effective_at` is not in the future. The client must not send `gold_price_per_gram_toman`, `reference_purity`, or a client-calculated total as authoritative input.

For purity conversion, see section 7.5: rate karat is on a 24-point scale (for example, 18), while item purity is parts per thousand (for example, 750).

### 6.5 Retrieve Invoice

**GET** `/api/v1/invoices/{invoice_id}/`

Returns the invoice serialized under `data`. The invoice must belong to the authenticated user's shop.

### 6.6 Finalize Invoice

**POST** `/api/v1/invoices/{invoice_id}/finalize/`

No request body is required by the current endpoint.

A successful response (200) contains the updated invoice under `data`.

Finalization is atomic. For a sale, the backend validates available inventory, records the stock movement, and creates the corresponding party ledger entry. For a purchase, it records the incoming inventory movement and corresponding party ledger entry. A failed finalization must not leave partial inventory, ledger, or invoice-status changes.

### 6.7 Current Implementation Boundaries

- There is currently no `PATCH /api/v1/invoices/{id}/` endpoint for editing a draft.
- Sales and purchases share the invoice endpoints described above; do not call the legacy `/sales/` or `/purchases/` paths.
- The frontend may show a preview, but the backend remains authoritative for all financial calculations.

---

## 7. Sales Calculation and Purity

The backend is authoritative for all sale calculations. The frontend may request a preview, but it must not submit or persist its own calculated totals as authoritative values.

### 7.1 Base Amount

```text
Rate Purity = Rate Karat × 1000 / 24

Base Amount =
  Weight × Rate per Gram × Item Purity / Rate Purity
```

### 7.2 Wage

```text
Wage Amount = Base Amount × Wage Percent / 100
```

The item-level `wage_percent` is optional. If supplied, it applies to that invoice line; otherwise the shop's `default_wage_percent` is used.

### 7.3 Profit

```text
Profit Amount = (Base Amount + Wage Amount) × Shop Default Profit Percent / 100
```

The profit percentage is read from the shop settings and cannot be overridden by the client.

### 7.4 Tax

```text
Tax Amount =
  (Wage Amount + Profit Amount) × Shop Default Tax Percent / 100
```

The tax percentage is read from the shop settings and cannot be overridden by the client. Purchase invoices currently have zero wage, profit, and tax.

### 7.5 Purity and Pricing — Units and Conversion

The API uses two different purity scales. They are **not interchangeable**:

| Field | Meaning | Unit / scale | Example for 18-karat gold |
|---|---|---|---:|
| `karat` (gold-rate record; exposed as `rate_karat` in calculation snapshots) | Karat of the published gold rate | Karat out of 24 | `18` |
| `purity` (product or invoice-line purity) | Fineness of the item | Parts per thousand (‰) | `750` |

The backend converts the rate's karat value to the same parts-per-thousand scale before comparing it with the item's purity:

```text
rate_purity = rate_karat × 1000 / 24
```

For an 18-karat rate and an 18-karat item:

```text
rate_karat = 18
rate_purity = 18 × 1000 / 24 = 750
item_purity = 750
purity_factor = 750 / 750 = 1
```

Therefore, send/store the gold-rate karat as `18` and the product or invoice-line purity as `750`. Do not send `750` as `karat`, and do not send `18` as item `purity`.

For example, with weight `5.250` grams and a rate of `8,500,000` Toman per gram:

```text
Base Amount = 5.250 × 8,500,000 × 750 / 750
            = 44,625,000 Toman
```

The rate snapshot preserves the original karat value. Each invoice-line calculation snapshot preserves `rate_karat` and `product_purity`, so historical calculations remain reproducible.

## 8. Invoice Lifecycle, Returns, and Reversals

Supported invoice statuses:

- DRAFT
- FINALIZED
- REVERSED

Allowed transitions:

```text
DRAFT → FINALIZED → REVERSED
```

### 8.1 Lifecycle Rules

1. Draft invoices do not affect inventory or account balances.
2. Draft editing and cancellation endpoints are not currently implemented.
3. Finalized invoices cannot be silently edited or deleted.
4. Reversal requires a reason and appropriate permission.
5. Reversal creates compensating inventory and account ledger entries.
6. The original invoice and its audit history remain available.
7. Finalization and reversal must be atomic database transactions.
8. An already reversed invoice cannot be reversed again.

### 8.2 Reverse Invoice

**POST** `/api/v1/invoices/{invoice_id}/reverse/`

The same endpoint is used for sales and purchases.

Request:

```json
{
  "reason": "Incorrect invoice"
}
```

The endpoint requires a non-empty `reason` and returns the updated serialized invoice under `data`. The invoice must belong to the authenticated shop.

### 8.4 Reversal Versus Physical Return

A reversal and a physical return are not automatically the same operation.

- A reversal compensates for the accounting and inventory effects of an incorrect finalized transaction.
- A physical return represents gold actually being returned to the shop or to the customer.
- A reversal must not increase stock unless the physical inventory situation justifies that movement.
- Return operations must reference the original transaction where applicable.

### 8.5 Partial Returns

Partial returns are not fully defined in this initial contract.

The current endpoint accepts a reason and reverses the full invoice through the existing reversal service. It is not a partial-return workflow.

**POST** `/api/v1/invoices/{invoice_id}/return/`

The implementation must define:

- Which original line items are being returned.
- Returned quantity and weight.
- Whether the physical item has been received.
- The corresponding money and gold account adjustments.
- How previous payments are reconciled.

**Status: OPEN — partial return workflow is not implemented and requires business approval.**

### 8.6 Payments on Reversed Invoices

If payments already exist for an invoice being reversed, the backend must not silently delete or ignore them.

The reversal workflow must preserve payment history and record any required refund, credit, or outstanding balance adjustment.

Exact refund and settlement behavior remains an open business decision.

---

## 9. Payments

Payments record money or gold received or paid by the shop.

The initial payment example below describes a money payment. Gold payments must use explicit weight and purity fields and must not be represented as money amounts.

### 9.1 Create Money Payment

**POST** `/api/v1/payments/`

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
    "payment_type": "MONEY",
    "direction": "RECEIVED",
    "amount_toman": "20000000",
    "payment_method": "CASH",
    "payment_date": "2026-11-12"
  }
}
```

### 9.2 Gold Payment

The contract must support gold payments separately from money payments.

Proposed request structure:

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

A gold payment must update the relevant gold ledger, not the money ledger.

Whether gold and money can be combined in one settlement and how their values are reconciled remain open business decisions.

### 9.3 List Payments

**GET** `/api/v1/payments/`

Optional filters:

```text
?party_id=1&invoice_id=201&payment_type=MONEY&direction=RECEIVED
```

### 9.4 Payment Rules

- Payments must reference a valid party.
- Invoice-linked payments must reference an invoice belonging to the same party and shop.
- A payment without an invoice may be permitted for account settlement, subject to the agreed business rules.
- Payment records must be auditable.
- Corrections must use reversal or adjustment records, not silent deletion.
- Invoice total and paid amount must remain separate.
- Overpayments must be handled through an explicit credit or settlement rule.
- A payment must not be applied to an invoice from another shop.
- Gold payments must preserve weight and purity.

### 9.5 Payment Reversal

Proposed endpoint:

**POST** `/api/v1/payments/{id}/reverse/`

Request:

```json
{
  "reason": "Incorrect payment entry"
}
```

The reversal must create compensating ledger entries and preserve the original payment.

**Status: OPEN — exact payment reversal, refund, and overpayment policies require business confirmation.**

---

## 10. Party Accounts and Balances

Party balances are derived from financial and gold ledger entries.

Money and physical gold must be tracked separately.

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

Gold balances must preserve purity distinctions. Different purities must not be combined without an explicit conversion rule.

### 10.2 Party Ledger

**GET** `/api/v1/parties/{id}/ledger/`

Optional filters:

```text
?date_from=2026-11-01&date_to=2026-11-30&type=GOLD
```

Returns chronological financial and gold transactions, with:

- Entry ID.
- Entry type.
- Direction.
- Amount or weight.
- Purity where applicable.
- Source transaction reference.
- Transaction date.
- Running balance.

### 10.3 Ledger Rules

- Ledger entries are the source of truth for party balances.
- A balance summary may be cached for performance, but it must be reconcilable with the ledger.
- Ledger entries must not be silently edited or deleted.
- Corrections must create new compensating entries.
- Each entry must reference its source document where applicable.
- Money and gold balances must never be merged into one numeric balance.

### 10.4 Opening Balances

The shop currently has historical records maintained outside Zarva.

The initial data migration must support recording opening money and gold balances for parties.

Proposed endpoint:

**POST** `/api/v1/parties/{id}/opening-balances/`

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

Opening balance entries must:

- Be created only by authorized users.
- Be recorded in the relevant ledgers.
- Include an effective date and description.
- Be auditable.
- Not overwrite existing ledger history.

**Status: PROPOSED — opening balance workflow and migration approval required.**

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

### 11.4 Inventory Report

Proposed endpoint:

**GET** `/api/v1/reports/inventory/`

Optional filters:

```text
?category=NEW_GOLD&ownership_type=SHOP_OWNED
```

### 11.5 Report Rules

- Reports must include only authorized shop data.
- Finalized transactions are included by default.
- Reversed transactions must not be counted as active transactions.
- Report definitions must specify how returns and reversals affect totals.
- Inventory valuation must not be confused with physical inventory weight.
- Profit reporting must use a documented cost and valuation method.

Advanced profit calculations, export formats, and detailed accounting reports remain outside the initial reporting scope unless explicitly prioritized.

---

## 12. QR and Digital Product Identity

The MVP includes digital product identification and QR support.

### 12.1 Retrieve Product QR Information

**GET** `/api/v1/products/{id}/qr/`

Response:

```json
{
  "data": {
    "product_id": 1,
    "qr_code_id": "ZARVA-ITEM-000001",
    "qr_payload": "ZARVA-ITEM-000001"
  }
}
```

The QR payload must contain an opaque product identifier or a secure reference, not sensitive customer or financial information.

### 12.2 Generate or Regenerate QR

**POST** `/api/v1/products/{id}/qr/`

The backend creates or returns the QR identity associated with the product.

A QR identity must not accidentally create a second product record.

### 12.3 Lookup by QR

**GET** `/api/v1/qr/{qr_code_id}/`

Response:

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

QR generation, printing, and scanning are part of the MVP scope. The exact printable label layout is a frontend responsibility.

---

## 13. Daily Closing

Daily closing is included in the MVP requirements.

### 13.1 Retrieve Daily Closing

**GET** `/api/v1/daily-closing/`

Optional filters:

```text
?date=2026-11-12
```

### 13.2 Create Daily Closing

**POST** `/api/v1/daily-closing/`

Request:

```json
{
  "closing_date": "2026-11-12",
  "notes": "Daily closing"
}
```

Response — 201:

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

### 13.3 Daily Closing Rules

The backend must define which finalized transactions and balances are included in a daily closing.

A closing record should preserve a snapshot of relevant totals, including:

- Sales totals.
- Purchase totals.
- Money received and paid.
- Relevant gold movements.
- Closing inventory summary.
- Outstanding party balances, where applicable.

A daily closing must not silently modify historical invoices or ledger entries.

Whether a closed day can be reopened, and who may authorize reopening, requires business approval.

**Status: PROPOSED — exact daily closing calculations and reopening permissions require confirmation.**

---

## 14. Idempotency and Duplicate Prevention

Critical POST operations must support:

```text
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

### 14.1 Idempotency Rules

1. Repeating a request with the same key and same payload must not create duplicate records.
2. The server should return the original result for a repeated successful request.
3. Reusing the same key with a different payload must return HTTP 409.
4. Idempotency records must be scoped to the authenticated shop, user or agreed client scope, and operation.
5. Concurrent requests with the same key must not execute the same financial operation twice.
6. The idempotency record and business operation must be coordinated transactionally.
7. A failed operation must not leave partially applied inventory or account changes.

### 14.2 Idempotency Response

A repeated successful request should return the original response and must not repeat its side effects.

The exact retention period and storage strategy must be documented in the backend implementation.

---

## 15. Audit Logging and Data Integrity

The backend must maintain an audit trail for important business actions, including:

- Login and logout events where applicable.
- Party creation and update.
- Product creation and update.
- Invoice creation and finalization.
- Invoice reversal.
- Payment creation and reversal.
- Inventory adjustment.
- Opening balance creation.
- QR identity generation.
- Daily closing.
- Permission-sensitive actions.

Each audit event should include:

- Audit event ID.
- User or system actor.
- Shop.
- Action.
- Affected resource type and ID.
- Timestamp.
- Relevant before/after information when appropriate.
- Reason for sensitive corrections.

### 15.1 Audit Rules

- Audit events must not be silently edited or deleted through ordinary application operations.
- Sensitive credentials and tokens must never be recorded in audit data.
- Audit access must be permission-controlled.
- Financial and inventory-changing operations must use database transactions.
- Audit records for successful business operations must be committed consistently with those operations.

### 15.2 Audit Endpoint

Proposed endpoint:

**GET** `/api/v1/audit-logs/`

Optional filters:

```text
?resource_type=SALE&resource_id=201&date_from=2026-11-01
```

Only authorized users may access audit logs.

---

## 16. Multi-Shop Data Isolation

The system is designed to support multiple shops in the future.

The initial architecture may use a shared database and shared tables with a `shop_id` field.

Rules:

- Every business record belongs to a shop, directly or through a parent record.
- Every authenticated user accesses only shops they are authorized to use.
- The backend determines the active shop from verified membership/context.
- Client-provided shop IDs must never bypass authorization.
- Related objects must be checked for shop ownership before use.
- Cross-shop access must be tested and denied.
- List, retrieve, update, delete, and custom actions must all enforce shop isolation.
- Background tasks and system operations must also preserve shop isolation.

### 16.1 User and Shop Membership

The data model must support a user-to-shop membership relationship.

A user may be associated with one or more shops in the future, but the MVP may use one primary shop membership per user.

The system must not assume that a client can select an arbitrary shop by sending a `shop_id`.

### 16.2 System Administration

System administrators may create and configure shops and their initial owner accounts.

System administration permissions must be separate from ordinary shop-owner permissions.

Access to operational shop data must require explicit authorization and must be auditable.

### 16.3 Required Security Tests

The backend test suite must verify that:

- A user cannot retrieve another shop's party.
- A user cannot update another shop's product.
- A user cannot finalize another shop's invoice.
- A user cannot access another shop's payments or balances.
- A user cannot bypass isolation by changing an ID in the URL or request body.

---

## 17. MVP API Scope

The first usable release must prioritize the following complete business workflows:

1. Authentication and current-user information.
2. Party management.
3. Product management and digital product identity.
4. Daily gold price and pricing snapshots.
5. Purchase draft creation and finalization.
6. Sales draft creation, calculation, and finalization.
7. Inventory management and movement history.
8. Customer-owned consignment tracking.
9. Money and gold account balances.
10. Money and gold payment recording, according to the approved scope.
11. Invoice search and reversal.
12. Basic dashboard and reports.
13. QR generation, printing, and scanning.
14. Daily closing.
15. Audit logging.
16. Opening balance and inventory migration from existing paper records.

The following remain outside the initial MVP unless explicitly prioritized:

- Multi-branch transfers.
- Subscription payment processing.
- Payment gateway integration.
- Native mobile applications.
- Bank and tax authority integrations.
- Advanced AI features.
- Enterprise accounting integrations.
- Advanced multi-user staff management.

The MVP must still support the complete essential shop workflow rather than isolated demonstration screens.

---

## 18. Core Business Rules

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
13. Product creation does not automatically increase inventory.
14. The backend calculates authoritative invoice totals.
15. The frontend must not be trusted to submit final financial totals.
16. A finalized invoice must preserve its calculation snapshot.
17. Different gold purities must not be combined without an explicit conversion rule.
18. Payments and reversals must preserve historical records.
19. All business records must be isolated by shop.
20. Inventory and account corrections must be auditable.

---

## 19. Open Business and Technical Decisions

The following decisions must be confirmed with the shop owner/accountant or agreed by the technical team before production use.

| ID | Decision | Status |
|---|---|---|
| BD-01 | Exact gold pricing and purity conversion rules for each product category | OPEN |
| BD-02 | Legal tax calculation base and applicable tax policy | OPEN |
| BD-03 | Whether the initial 7% profit rate applies to every sale category | OPEN |
| BD-04 | Confirmation of the 3% tax rate and its wage-only calculation base | OPEN |
| BD-05 | Rules for used, broken, melted, and bullion gold | OPEN |
| BD-06 | Treatment of customer-owned consignment items | OPEN |
| BD-07 | Whether purchase transactions require deductions or additional fees | OPEN |
| BD-08 | Exact permissions for owner and staff roles | OPEN |
| BD-09 | Negative inventory policy | OPEN |
| BD-10 | Partial return and refund workflow | OPEN |
| BD-11 | Payment without invoice and overpayment handling | OPEN |
| BD-12 | Gold and money settlement rules | OPEN |
| BD-13 | Monetary rounding policy | OPEN |
| BD-14 | Trusted device registration, expiry, and revocation policy | OPEN |
| BD-15 | Individual physical item versus grouped inventory modeling | OPEN |
| BD-16 | Daily closing calculation and reopening permissions | OPEN |
| BD-17 | Opening inventory and balance migration procedure | OPEN |
| TD-01 | Idempotency retention and concurrency strategy | OPEN |
| TD-02 | Audit record schema and access permissions | OPEN |
| TD-03 | Exact API error codes and validation conventions | OPEN |
| TD-04 | Final response schemas for all list and detail endpoints | OPEN |

These decisions must be tracked and updated as the business owner and technical team confirm them.

Unresolved decisions must not be silently converted into hard-coded production behavior.

---

## 20. API Error Codes

The following error codes are proposed for consistent frontend and backend handling.

| Code | Meaning |
|---|---|
| VALIDATION_ERROR | Submitted fields are invalid |
| AUTHENTICATION_REQUIRED | User is not authenticated |
| INVALID_CREDENTIALS | Login credentials are incorrect |
| TOKEN_EXPIRED | Access or refresh token has expired |
| PERMISSION_DENIED | User lacks required permission |
| RESOURCE_NOT_FOUND | Requested resource does not exist or is inaccessible |
| DUPLICATE_REQUEST | Request has already been processed |
| IDEMPOTENCY_CONFLICT | Same idempotency key used with a different payload |
| INVALID_INVOICE_STATUS | Operation is not allowed for the current invoice status |
| INSUFFICIENT_STOCK | Available inventory is insufficient |
| INVALID_PARTY | Party reference is invalid |
| INVALID_PRODUCT | Product reference is invalid |
| CROSS_SHOP_ACCESS_DENIED | Resource belongs to another shop |
| INVALID_PAYMENT | Payment operation is invalid |
| BUSINESS_RULE_VIOLATION | Operation violates an approved business rule |
| INTERNAL_ERROR | Unexpected server error |

These codes are proposed conventions. The backend team must implement and document the final list consistently.

---

## 21. API Contract Maintenance

- Changes to endpoint paths, request fields, response fields, or business behavior must be documented.
- Frontend and backend teams must agree on contract changes before implementation.
- Breaking changes require a versioning decision.
- API examples must be kept consistent with this document.
- Business decisions must be reflected in the relevant API sections.
- Open decisions must be updated when approved.
- The API contract is the shared integration reference for all team members.
- The document must be maintained in Git with meaningful commit messages.

### Versioning Policy

The API base path currently uses:

```text
/api/v1/
```

Non-breaking additions may be introduced within the existing version.

Changes that break existing clients require a versioning decision and coordination between frontend and backend.

---

**End of Document**