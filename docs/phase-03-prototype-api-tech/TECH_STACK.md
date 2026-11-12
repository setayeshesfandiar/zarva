# Zarva — Technical Stack & Architecture Decisions

**Project:** Zarva  
**Document:** Technical Stack and Architecture Decisions  
**Version:** 1.1  
**Status:** Proposed — Pending Team Approval  
**Phase:** 03 — Prototype, API & Technical Planning

---

## 1. Purpose

This document describes the proposed technology stack, software architecture, development tools, and technical decisions for Zarva.

Zarva is a web-based management and accounting system designed for jewelry stores. It supports purchase and sales management, inventory tracking, customer and supplier records, financial transactions, and business reports.

The technical design prioritizes:

- Financial accuracy and data consistency
- Security and access control
- Maintainability and modularity
- Fast MVP development
- Future multi-user and multi-shop support
- Affordable deployment and operational simplicity

This document is the technical reference for the development team. Decisions marked as proposed must be reviewed and approved before implementation.

## 2. Technology Stack

### 2.1 Proposed Stack Overview

| Layer | Technology | Purpose | Status |
|---|---|---|---|
| Frontend | React | User interface | Proposed |
| Frontend Language | TypeScript | Type safety | Proposed |
| UI Styling | Tailwind CSS | Interface styling | Proposed |
| Backend | Python + Django | Application backend | Selected |
| API Framework | Django REST Framework | REST API development | Selected |
| Database | PostgreSQL | Persistent relational storage | Selected |
| Authentication | Django Authentication + JWT | API authentication | Proposed |
| API Documentation | OpenAPI / Swagger | API documentation | Proposed |
| Backend Testing | pytest + pytest-django | Automated backend tests | Proposed |
| Version Control | Git + GitHub | Source code management | Selected |
| UI/UX Design | Figma | Wireframes and prototype | Selected |

**Note:** The backend and database technologies are the primary architectural decisions. Frontend libraries and supporting tools remain subject to team approval.

## 3. Frontend Architecture

### 3.1 React

React is proposed for building the user interface.

Reasons:
- Component-based development
- Reusable interface components
- Suitable for dashboard-based applications
- Integration with REST APIs
- Large ecosystem and community support

### 3.2 TypeScript

TypeScript is proposed to improve frontend reliability.

Benefits:
- Static type checking
- Better maintainability
- Clear API data structures
- Reduced type-related runtime errors

### 3.3 UI and Localization Requirements

The frontend must support:

- Persian language
- Right-to-left (RTL) layout
- Responsive desktop and tablet layouts
- Reusable forms and tables
- Clear display of monetary values and gold weights
- Loading, success, empty, and error states
- Form validation before API submission

Frontend calculations may be used for previews, but the backend remains the source of truth for all financial calculations.

## 4. Backend Architecture

### 4.1 Python and Django

Django is selected as the primary backend framework.

Reasons:
- Mature and well-established framework
- Built-in authentication and permission mechanisms
- ORM for relational database operations
- Structured application organization
- Suitable for business-oriented applications
- Strong integration with Django REST Framework

### 4.2 Django REST Framework

Django REST Framework (DRF) will provide the REST API used by the frontend.

Responsibilities:
- Request validation
- Serialization and response formatting
- Authentication and authorization
- Pagination and filtering
- Standardized error handling
- API endpoint implementation

### 4.3 Architecture Style: Modular Monolith

Zarva will initially follow a Modular Monolith architecture.

The application runs as one backend deployment while its business responsibilities are separated into independent modules.

This approach is preferred over microservices because:
- The development team is small.
- The MVP does not require distributed services.
- Financial operations benefit from database transactions.
- Deployment and maintenance remain simpler.
- Modules can be developed and tested independently.

### 4.4 Proposed Backend Modules

| Module | Responsibility |
|---|---|
| accounts | Users, authentication, roles and permissions |
| shops | Shop information and configuration |
| parties | Customers and suppliers |
| products | Product definitions and specifications |
| inventory | Physical gold inventory and stock movements |
| purchases | Purchase invoices and purchase workflows |
| sales | Sales invoices and sales workflows |
| accounting | Financial transactions and balances |
| pricing | Daily gold prices and calculation parameters |
| reports | Financial and inventory reports |
| audit | Activity history and audit records |

Modules should communicate through clearly defined service interfaces. Business rules must not be duplicated across API views.

### 4.5 Separation of Responsibilities

The backend should separate the following responsibilities:

- **Models:** Database entities and relationships.
- **Serializers:** API input validation and output representation.
- **Views / ViewSets:** HTTP request handling.
- **Services:** Business operations and transaction workflows.
- **Selectors:** Reusable database queries and data retrieval.
- **Permissions:** Access control.
- **Tests:** Automated verification of business and API behavior.

Business calculations and important financial operations should be implemented in service functions rather than directly inside views or serializers.

## 5. Database Architecture

### 5.1 PostgreSQL

PostgreSQL is selected as the primary relational database.

Reasons:
- ACID transaction support
- Referential integrity
- Foreign key constraints
- Reliable concurrent transactions
- Exact decimal numeric types
- Suitable for structured accounting and inventory data

### 5.2 Financial Data Precision

Financial and inventory calculations must avoid binary floating-point arithmetic.

Requirements:

1. Monetary amounts must use exact decimal types.
2. Gold weights must use exact decimal types.
3. API numeric values must be validated and converted safely.
4. Rounding rules must be explicitly defined.
5. Calculation precision and display precision must be separate.
6. Currency and measurement units must be clearly identified.

The backend should use Python's Decimal type and PostgreSQL NUMERIC columns where appropriate.

Initial measurement conventions:

| Data | Unit |
|---|---|
| Gold weight | Gram |
| Monetary values | Toman |
| Gold price | Toman per gram |
| Weight display precision | 3 decimal places |

These conventions must be applied consistently across the API and database.

### 5.3 Transaction Integrity

The following operations must use database transactions:

- Creating a purchase invoice and its inventory movements
- Creating a sales invoice and its inventory movements
- Recording financial transactions associated with invoices
- Finalizing an invoice
- Reversing or correcting a finalized transaction

If any required step fails, the complete operation must roll back.

### 5.4 Historical Data Integrity

Finalized invoices must preserve their original values.

The system must store snapshots of relevant calculation inputs, including:

- Gold price used
- Gold weight
- Purity or karat
- Wage percentage
- Tax parameters
- Profit parameters
- Calculated totals
- Applied rounding rules

Changing the current gold price must not change historical invoices.

Finalized financial records must not be silently deleted or edited. Corrections should be recorded through explicit reversal or adjustment transactions.

## 6. Multi-Shop and Multi-User Design

Although the initial MVP is intended for one primary shop user, the architecture should support future expansion.

Requirements:

- Users may belong to one or more shops.
- Business records must be associated with the appropriate shop.
- User permissions must be evaluated on the backend.
- Every protected query must be scoped to the authorized shop.
- Cross-shop data access must be prevented.
- Shop membership and role changes must be controlled.

The frontend must never be trusted as the only mechanism for restricting access.

## 7. Authentication and Authorization

### 7.1 Authentication

Django authentication will manage user identities and password security.

JWT (JSON Web Token) is proposed for API authentication.

The implementation must define:

- Access token lifetime
- Refresh token lifetime
- Token renewal
- Token revocation or blacklisting
- Logout behavior
- Secure token storage on the frontend

A logout endpoint alone does not invalidate a JWT automatically. Token revocation must be implemented if the selected authentication strategy requires it.

### 7.2 Authorization

Authorization determines which authenticated users can perform specific operations.

The backend must enforce permissions for:

- Viewing records
- Creating invoices
- Editing permitted records
- Finalizing invoices
- Reversing transactions
- Accessing financial reports
- Managing users and shop settings

### 7.3 Initial Roles

| Role | Description |
|---|---|
| Owner | Full shop management access |
| Manager | Operational management access |
| Accountant | Financial and accounting access |
| Staff | Limited operational access |

Exact permissions will be defined during implementation.

## 8. Financial Calculation Engine

All final financial calculations must be performed by the backend.

The frontend may display estimated totals, but the backend must validate and calculate the authoritative invoice amounts.

### 8.1 Initial Calculation Model

The initial proposed calculation sequence is:

1. Calculate base gold value.
2. Apply wage percentage.
3. Apply tax according to the confirmed tax base and applicable rules.
4. Apply profit according to the confirmed business calculation rules.

A provisional formula is:

`Final = Base × (1 + Wage/100) × (1 + Tax/100) × (1 + Profit/100)`

Where:

`Base = Weight × Gold Price per Gram`

### 8.2 Important Business Constraints

The provisional formula must not be assumed to apply identically to every transaction type.

Different transaction types may require different calculation rules, including:

- New gold sales
- Second-hand gold
- Broken gold
- Melted gold
- Coins
- Purchases from customers

The final calculation rules, tax base, rounding behavior, and purity conversion rules must be confirmed with the shop owner and a qualified accountant before production use.

### 8.3 Calculation Requirements

- Use Decimal arithmetic.
- Store calculation inputs with every finalized invoice.
- Preserve the applicable gold price snapshot.
- Keep calculation rules configurable.
- Validate all inputs on the backend.
- Test calculations with representative business examples.

## 9. API Architecture

The backend will expose RESTful APIs.

General conventions:

- API base path: `/api/v1/`
- JSON request and response format
- Standard HTTP methods
- Consistent error response structure
- Authentication for protected endpoints
- Pagination for large collections
- Input validation on the backend

### 9.1 Example Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login/` | User login |
| POST | `/api/v1/auth/logout/` | User logout |
| GET | `/api/v1/parties/` | List customers and suppliers |
| GET | `/api/v1/products/` | List products |
| GET | `/api/v1/inventory/` | View inventory |
| POST | `/api/v1/purchases/` | Create purchase |
| POST | `/api/v1/sales/` | Create sale |
| GET | `/api/v1/reports/summary/` | Dashboard summary |

The detailed endpoint definitions, request examples, response examples, and error cases are maintained in `API_CONTRACT.md`.

The API contract is the primary reference for frontend-backend integration.

## 10. API Reliability and Error Handling

The API should provide predictable behavior.

Requirements:

- Use appropriate HTTP status codes.
- Validate required fields.
- Return consistent validation errors.
- Prevent duplicate financial operations where necessary.
- Use idempotency keys for supported invoice-creation operations.
- Distinguish authentication failures from permission failures.
- Avoid exposing internal exception details to clients.

For financial operations, the backend must ensure that retrying a request does not accidentally create duplicate invoices or inventory movements.

## 11. Testing Strategy

Testing will be performed at multiple levels.

### 11.1 Unit Tests

Test individual business rules and functions:

- Gold price calculations
- Wage and tax calculations
- Decimal precision and rounding
- Purity conversion
- Inventory balance calculations
- Financial balance calculations

### 11.2 API Integration Tests

Test:

- Authentication
- Authorization
- Request validation
- Purchase creation
- Sales creation
- Inventory updates
- Invoice finalization
- Reversal operations
- Error responses

### 11.3 User Journey Tests

Test complete business workflows:

1. User logs in.
2. User registers a purchase.
3. Inventory is updated.
4. User registers a sale.
5. Inventory is updated again.
6. Financial balances are updated.
7. User views the resulting report.

Tests must also verify that unauthorized users cannot access restricted operations or another shop's data.

## 12. Security

Security requirements include:

- HTTPS in production
- Secure password hashing
- Backend-enforced authorization
- Input validation
- Protection against cross-shop data access
- Secure secret management through environment variables
- Restricted database access
- Audit logging for sensitive operations
- Appropriate CORS configuration
- Secure token handling

Secrets, passwords, production credentials, and private keys must never be committed to GitHub.

An `.env.example` file may document required environment variable names without containing actual secret values.

## 13. Deployment Strategy

The MVP will be deployed as a web application.

Required components:

- Frontend hosting
- Django backend hosting
- Persistent PostgreSQL database
- HTTPS-enabled domain or approved subdomain
- Environment-based configuration

The hosting provider, deployment architecture, resource limits, and estimated costs will be documented in `HOSTING_PLAN.md`.

The application may later support Progressive Web App (PWA) installation to provide a desktop-like experience.

PWA functionality is not required for the initial MVP unless approved by the team.

## 14. Development Tools

| Tool | Purpose |
|---|---|
| Visual Studio Code | Code editor |
| Git | Version control |
| GitHub | Repository and collaboration |
| Figma | UI/UX design |
| Postman | API testing |
| Swagger / OpenAPI | API documentation |
| Python virtual environment | Dependency isolation |
| pytest | Backend testing |

Dependencies and exact versions must be recorded in project configuration files.

## 15. Proposed Backend Project Structure

```text
backend/
├── config/
│   ├── settings/
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── apps/
│   ├── accounts/
│   │   ├── models.py
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── permissions.py
│   │   ├── services.py
│   │   └── tests/
│   ├── shops/
│   ├── parties/
│   ├── products/
│   ├── inventory/
│   ├── purchases/
│   ├── sales/
│   ├── accounting/
│   ├── pricing/
│   ├── reports/
│   └── audit/
├── common/
├── tests/
├── manage.py
├── requirements.txt
└── .env.example
```

This is a proposed logical structure. Each module may contain its own models, serializers, views, services, selectors, permissions, and tests as needed.

The actual structure may be adjusted during implementation without changing the overall modular architecture.

## 16. Technical Decisions and Open Questions

| Topic | Proposed Decision | Status |
|---|---|---|
| Backend framework | Django | Selected |
| API framework | Django REST Framework | Selected |
| Database | PostgreSQL | Selected |
| Architecture | Modular Monolith | Selected |
| Financial precision | Decimal / NUMERIC | Required |
| Frontend | React | Proposed |
| Frontend language | TypeScript | Proposed |
| UI styling | Tailwind CSS | Proposed |
| Authentication | JWT | Pending implementation decision |
| Multi-shop support | Architecture-ready | Required |
| API documentation | OpenAPI / Swagger | Proposed |
| Hosting provider | To be selected | Open |
| Tax calculation rules | Confirm with accountant | Open |
| Gold purity conversion rules | Confirm with shop owner | Open |
| PWA | Future enhancement | Optional |

## 17. Conclusion

The proposed technical architecture provides a maintainable foundation for developing Zarva as a reliable jewelry store management and accounting system.

The Modular Monolith approach keeps the initial system simple while allowing independent business modules to evolve.

The combination of Django, Django REST Framework, and PostgreSQL provides the backend foundation required for secure API operations, accurate financial calculations, and consistent inventory management.

The architecture prioritizes data integrity, backend-enforced security, testability, and future extensibility without introducing unnecessary infrastructure complexity.

**Document Status:** Proposed — Ready for Team Review

**Related Documents:**
- `API_CONTRACT.md`
- `USER_STORIES.md`
- `MVP.md`
- `HOSTING_PLAN.md`
- `FRONTEND_API_MAPPING.md`
- `INTEGRATION_NOTES.md`
