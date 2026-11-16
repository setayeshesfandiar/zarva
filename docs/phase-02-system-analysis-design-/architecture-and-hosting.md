# System Architecture, Data Model & Hosting Plan — Zarva

## 1. System Architecture Overview
**Zarva** follows a **Modular Monolith** architecture structured into three distinct layers:

1. **Client Layer (Frontend):**
   - Built as a Single Page Application (SPA) using **React** and **TypeScript**.
   - Handles dynamic invoice calculation previews, inventory management forms, daily closing summaries, and QR code display/scanning.
   - Communicates exclusively over **HTTPS** using JSON payloads.

2. **Application Server Layer (Backend & API):**
   - Built with **Python** and **Django REST Framework (DRF)**.
   - **Auth & Tenant Middleware:** Authenticates every incoming request via a trusted device token (`device_token`) and resolves the `shop_id` strictly on the server side to prevent cross-tenant data access.
   - **Serializers & Input Validation:** Validates payload structure, data types, and business constraints prior to processing.
   - **Business Logic & Calculation Engine:** Executes gold pricing, wage, profit, and tax formulas using fixed-point `Decimal` arithmetic and wraps invoice creation, inventory updates, and customer balance adjustments inside atomic database transactions (**ACID**).

3. **Persistent Data Layer (Database):**
   - Powered by **PostgreSQL**.
   - Enforces shop-level data isolation through mandatory `shop_id` foreign keys across all core entities.

### Architectural Justification: Why Modular Monolith?
- **Transactional Integrity (ACID):** Recording a gold sale requires updating `Invoice`, `InvoiceItem`, `InventoryItem`, `Customer`, and `AccountTransaction` simultaneously. A modular monolith keeps all operations within a single database transaction boundary without distributed transaction overhead.
- **MVP Scope & Delivery Timeline:** For a 3-person engineering team targeting 3–4 pilot gold shops within a single semester, a modular monolith minimizes operational complexity while maintaining clean module boundaries for future scaling.

---

## 2. Database Design Highlights (ERD)
- **Strict Multi-Tenancy:** Every core entity (`User`, `Customer`, `GoldRate`, `InventoryItem`, `Invoice`, `AccountTransaction`, `DailyClosing`) references `Shop.id` via a non-nullable `shop_id` foreign key.
- **Dual Currency & Gold Accounting:** The `Customer` entity tracks `balance_rial` (`decimal(18,0)`) and `balance_gold_gram` (`decimal(18,3)`) separately using exact numeric types to eliminate floating-point rounding errors.
- **Custody Gold Separation:** `InventoryItem` uses `is_pledged` and a nullable `owner_customer_id` to isolate customer-owned custody gold from shop-owned assets.
- **Invoice Immutability:** Finalized invoices lock the active gold rate in `gold_rate_snapshot` so future rate updates never alter historical records. Returns and adjustments are recorded as separate linked documents via `reference_invoice_id`.

---

## 3. Hosting Plan, Cost Estimation & Limits

### Expected Usage (MVP)
- **Pilot Scale:** 3 to 4 active gold shops.
- **Concurrency & Traffic:** 5 to 10 concurrent users and approximately 100–500 daily transactions (lightweight structured JSON payloads).

### Infrastructure & Cost Estimate
- **Hosting Provider:** Managed Platform-as-a-Service (PaaS) such as **Liara** or **ArvanCloud**, hosting the Django REST API, a managed PostgreSQL instance, and static React frontend assets.
- **Security:** Automatic **HTTPS / TLS** termination on a dedicated domain or subdomain.
- **Estimated Monthly Cost:** **~300,000 – 400,000 IRR/month** (approx. $4–$6 USD equivalent) for a basic tier (1 vCPU, 1 GB RAM, and managed PostgreSQL with automated daily backups).
- **Resource Limits & Adequacy:** The starter database storage limit (5–10 GB) is more than sufficient for multi-year accounting records (text and numeric data only), eliminating the need for external caching (Redis) or message queues in the MVP phase.