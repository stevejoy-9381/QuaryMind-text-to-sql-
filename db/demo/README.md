# Charminar Mart Demo Database

Schema and role definitions for Charminar Mart, a fictional retail chain with 12 branches across South India.

## Tables

### branches
Physical retail branch locations across South Indian cities with opening dates and assigned store managers.
Provides regional sales segmentation and geographic distribution for store-channel orders.

### customers
Registered customer profiles capturing contact information, signup timestamps, and city of residence.
Segments shoppers into regular, premium, and new tiers while supporting realistic nullable email fields.

### categories
Hierarchical product taxonomy supporting multi-level parent and sub-category relationships.
Organizes retail merchandise into structured departments such as fresh food, apparel, and electronics.

### products
Master inventory catalog tracking unique SKUs, brand classifications, and current availability status.
Maintains unit retail pricing alongside wholesale cost prices to enable profit margin analysis.

### orders
Customer purchase transactions recorded with precise order timestamps across store, mobile app, and web channels.
Captures lifecycle fulfillment status (placed, shipped, delivered, cancelled) and applied promotional discount amounts.

### order_items
Individual line items linked to orders capturing purchased quantities and historical transaction pricing.
Records the exact unit price at sale time to reflect promotional markdowns independent of current catalog price.

### payments
Settlement transaction events detailing payment methods, transaction amounts, timestamps, and status states.
Tracks revenue collection, authorization failures, and refunded amounts linked back to parent orders.

### returns
Merchandise return logs identifying specific returned line items, return dates, and reported customer reasons.
Maintains audit trails of customer returns and the corresponding refund amounts issued.
