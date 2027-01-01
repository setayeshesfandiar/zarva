# Inventory costing design proposal

## Status

**Proposal only — not implemented.** No database migration or accounting behavior should be changed until the business rules below are approved.

## Problem

The current inventory ledger records quantity and weight changes, while a purchase invoice keeps its agreed purchase price in the invoice-item calculation snapshot. Opening inventory has no valuation input. Therefore, the system can report physical stock but cannot reliably calculate cost of goods sold (COGS) or realized gross profit for each sale.

Do not infer historical cost from the latest gold rate, current sale rate, or the sale invoice's calculated profit.

## Proposed model: cost layers

For shop-owned inventory, create an immutable cost layer when a finalized purchase adds stock. A layer should identify:

- shop and product;
- source purchase invoice item (unique where applicable);
- original and remaining quantity and weight;
- unit cost basis and total acquisition cost;
- currency and valuation timestamp;
- created/reversed state and audit references.

The cost basis should be derived from the agreed purchase amount stored on the finalized invoice item, not from a later market rate. Store sufficient precision and use deterministic rounding rules.

When a sale is finalized, allocate its sold quantity/weight against eligible layers in FIFO order. Persist each allocation against the sale invoice item and layer. Never recalculate historic allocations from current prices.

## Reversals and returns

- **Sale invoice reversal:** reverse the exact allocations made by that sale and restore the same quantities, weights, and costs to their original layers. Do not create a new layer at today's price.
- **Customer return / correction:** restore cost only for the returned quantity that is physically accepted back into shop-owned inventory. Link the restoration to the original sale allocation. A refund or ledger correction without physical return must not increase stock.
- **Purchase reversal:** permit reversal only if the corresponding layer balance and downstream allocations can be reversed consistently. If any portion was consumed, reject the operation or require a separately designed compensating workflow; never silently remove consumed cost.
- **Payment reversal:** changes settlement and party ledger only; it must not change inventory cost allocations.

All operations must be atomic, tenant-scoped, idempotent against duplicate reversal, and serialized with the existing shop/day-closing lock order.

## Opening stock and consignment

Opening stock needs an explicit valuation policy. Possible inputs include a manually entered historical total cost, a unit cost, or an explicitly marked unknown/unvalued balance. The chosen method must preserve who supplied the valuation, its date, and audit history. Do not silently value opening stock at the current gold rate.

Consigned goods are not shop-owned inventory and must not contribute to shop-owned COGS or profit. They need a separate owner/consignment balance and return-to-owner lifecycle. A sale of consigned goods requires an explicit accounting rule for the shop's payable to the owner and the shop's commission, if any.

## Required invariants

1. A cost allocation cannot exceed the layer's remaining quantity or weight.
2. Every allocation belongs to the same shop as its product, layer, and invoice.
3. Reversals reference original allocations and can be applied only once.
4. Sum of remaining layer balances must reconcile to the costed portion of shop-owned physical stock.
5. Unvalued opening stock must be reported as unvalued, never as zero-cost profit.
6. Reports must distinguish sales markup/profit calculated on the invoice from realized gross profit based on allocated COGS.

## Decisions required before implementation

1. Select FIFO or weighted-average costing. FIFO is the proposed default because it preserves purchase-specific historical costs and supports exact restoration on reversal.
2. Decide the opening-stock valuation workflow and whether unvalued stock may be sold before valuation.
3. Confirm whether any purchase-side charges beyond the agreed base purchase amount are part of inventory cost.
4. Define consignment settlement, owner payable, and commission treatment.
5. Define treatment of partial returns, exchanges, and corrections that change product/weight.

## Safe implementation sequence after approval

1. Add cost-layer and allocation models with tenant-consistency constraints and indexes.
2. Add migration/backfill that explicitly marks existing stock as unvalued; do not fabricate historical costs.
3. Add purchase finalization layer creation and tests.
4. Add sale allocation and concurrency/insufficient-cost tests.
5. Add exact reversal and partial-return restoration.
6. Add reconciliation checks and separate COGS reporting.
7. Run migration, regression, tenant-isolation, and full CI tests before enabling the feature.
