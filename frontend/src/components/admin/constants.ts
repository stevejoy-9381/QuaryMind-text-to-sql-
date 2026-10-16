import type { AdminUser, TablePermissionDetail, RolePreviewSample } from './types';

export const ADMIN_USERS_STORAGE_KEY = 'querymind_admin_users';

/**
 * Initial seeded user accounts mirroring organization defaults.
 */
export const DEFAULT_ADMIN_USERS: AdminUser[] = [
  {
    id: 1,
    email: 'admin@querymind.local',
    role: 'admin',
    createdAt: '2026-10-01T08:00:00Z',
    lastActive: 'Just now',
  },
  {
    id: 2,
    email: 'analyst@querymind.local',
    role: 'analyst',
    createdAt: '2026-10-05T09:30:00Z',
    lastActive: '15 mins ago',
  },
  {
    id: 3,
    email: 'viewer@querymind.local',
    role: 'viewer',
    createdAt: '2026-10-10T14:15:00Z',
    lastActive: '2 hours ago',
  },
  {
    id: 4,
    email: 'sarah.data@charminarmart.com',
    role: 'analyst',
    createdAt: '2026-10-12T11:20:00Z',
    lastActive: '1 day ago',
  },
  {
    id: 5,
    email: 'ops.manager@charminarmart.com',
    role: 'viewer',
    createdAt: '2026-10-14T16:45:00Z',
    lastActive: '3 days ago',
  },
];

/**
 * Canonical table permissions derived directly from Alembic migration 1c1cdb985db6
 * and backend/app/security/access.py.
 */
export const ROLE_PERMISSIONS_MATRIX: TablePermissionDetail[] = [
  {
    tableName: 'branches',
    description: 'Store locations, cities, regions, and branch manager names',
    allColumns: ['branch_id', 'name', 'city', 'region', 'opened_on', 'manager_name'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['branch_id', 'name', 'city', 'region', 'opened_on', 'manager_name'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['branch_id', 'name', 'city', 'region', 'opened_on', 'manager_name'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'Full',
        allowedColumns: ['branch_id', 'name', 'city', 'region', 'opened_on', 'manager_name'],
        restrictedColumns: [],
      },
    },
  },
  {
    tableName: 'categories',
    description: 'Merchandise taxonomy and parent category hierarchy',
    allColumns: ['category_id', 'name', 'parent_category_id'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['category_id', 'name', 'parent_category_id'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['category_id', 'name', 'parent_category_id'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'Full',
        allowedColumns: ['category_id', 'name', 'parent_category_id'],
        restrictedColumns: [],
      },
    },
  },
  {
    tableName: 'products',
    description: 'SKUs, titles, brands, cost prices, and retail unit prices',
    allColumns: ['product_id', 'sku', 'name', 'category_id', 'brand', 'unit_price', 'cost_price', 'is_active'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['product_id', 'sku', 'name', 'category_id', 'brand', 'unit_price', 'cost_price', 'is_active'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['product_id', 'sku', 'name', 'category_id', 'brand', 'unit_price', 'cost_price', 'is_active'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'Full',
        allowedColumns: ['product_id', 'sku', 'name', 'category_id', 'brand', 'unit_price', 'cost_price', 'is_active'],
        restrictedColumns: [],
      },
    },
  },
  {
    tableName: 'orders',
    description: 'Order timestamps, status codes, branches, and discount totals',
    allColumns: ['order_id', 'customer_id', 'branch_id', 'order_ts', 'status', 'channel', 'discount_amt'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['order_id', 'customer_id', 'branch_id', 'order_ts', 'status', 'channel', 'discount_amt'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['order_id', 'customer_id', 'branch_id', 'order_ts', 'status', 'channel', 'discount_amt'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'Full',
        allowedColumns: ['order_id', 'customer_id', 'branch_id', 'order_ts', 'status', 'channel', 'discount_amt'],
        restrictedColumns: [],
      },
    },
  },
  {
    tableName: 'order_items',
    description: 'Product line items, order quantities, and sold unit prices',
    allColumns: ['item_id', 'order_id', 'product_id', 'qty', 'unit_price_at_sale'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['item_id', 'order_id', 'product_id', 'qty', 'unit_price_at_sale'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['item_id', 'order_id', 'product_id', 'qty', 'unit_price_at_sale'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'Full',
        allowedColumns: ['item_id', 'order_id', 'product_id', 'qty', 'unit_price_at_sale'],
        restrictedColumns: [],
      },
    },
  },
  {
    tableName: 'customers',
    description: 'Customer profiles with PII protection on email and phone',
    allColumns: ['customer_id', 'full_name', 'email', 'phone', 'city', 'signup_date', 'segment'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['customer_id', 'full_name', 'email', 'phone', 'city', 'signup_date', 'segment'],
        restrictedColumns: [],
        notes: 'Full access including PII contact fields.',
      },
      analyst: {
        level: 'Partial',
        allowedColumns: ['customer_id', 'full_name', 'city', 'signup_date', 'segment'],
        restrictedColumns: ['email', 'phone'],
        notes: 'PII columns (email, phone) masked and blocked by SQL AST validator.',
      },
      viewer: {
        level: 'None',
        allowedColumns: [],
        restrictedColumns: ['customer_id', 'full_name', 'email', 'phone', 'city', 'signup_date', 'segment'],
        notes: 'Customer data access restricted. Cannot query customer records.',
      },
    },
  },
  {
    tableName: 'payments',
    description: 'Financial transactions, tender methods, and settlement amounts',
    allColumns: ['payment_id', 'order_id', 'method', 'amt', 'paid_ts', 'status'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['payment_id', 'order_id', 'method', 'amt', 'paid_ts', 'status'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['payment_id', 'order_id', 'method', 'amt', 'paid_ts', 'status'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'None',
        allowedColumns: [],
        restrictedColumns: ['payment_id', 'order_id', 'method', 'amt', 'paid_ts', 'status'],
        notes: 'Financial payment settlements restricted from viewers.',
      },
    },
  },
  {
    tableName: 'returns',
    description: 'Merchandise return logs, refund amounts, and reasons',
    allColumns: ['return_id', 'order_id', 'item_id', 'reason', 'returned_on', 'refund_amt'],
    permissions: {
      admin: {
        level: 'Full',
        allowedColumns: ['return_id', 'order_id', 'item_id', 'reason', 'returned_on', 'refund_amt'],
        restrictedColumns: [],
      },
      analyst: {
        level: 'Full',
        allowedColumns: ['return_id', 'order_id', 'item_id', 'reason', 'returned_on', 'refund_amt'],
        restrictedColumns: [],
      },
      viewer: {
        level: 'None',
        allowedColumns: [],
        restrictedColumns: ['return_id', 'order_id', 'item_id', 'reason', 'returned_on', 'refund_amt'],
        notes: 'Refund amounts and item returns restricted from viewers.',
      },
    },
  },
];

/**
 * Curated benchmark questions illustrating the exact differential server enforcement
 * between Admin, Analyst, and Viewer roles.
 */
export const SAMPLE_ROLE_PREVIEWS: RolePreviewSample[] = [
  {
    id: 'store_revenue',
    title: 'Store Performance Analysis',
    question: 'What are the top 3 branches by total revenue in Hyderabad?',
    roleOutcomes: {
      admin: {
        allowed: true,
        statusText: 'Permitted',
        sqlPreview: `SELECT b.name AS branch, SUM(oi.qty * oi.unit_price_at_sale) AS revenue
FROM branches b
JOIN orders o ON b.branch_id = o.branch_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE b.city = 'Hyderabad'
GROUP BY b.name
ORDER BY revenue DESC
LIMIT 3;`,
        serverRule: 'Accessible across all roles. Tables (branches, orders, order_items) are in public schema.',
      },
      analyst: {
        allowed: true,
        statusText: 'Permitted',
        sqlPreview: `SELECT b.name AS branch, SUM(oi.qty * oi.unit_price_at_sale) AS revenue
FROM branches b
JOIN orders o ON b.branch_id = o.branch_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE b.city = 'Hyderabad'
GROUP BY b.name
ORDER BY revenue DESC
LIMIT 3;`,
        serverRule: 'Accessible across all roles. Tables (branches, orders, order_items) are in public schema.',
      },
      viewer: {
        allowed: true,
        statusText: 'Permitted',
        sqlPreview: `SELECT b.name AS branch, SUM(oi.qty * oi.unit_price_at_sale) AS revenue
FROM branches b
JOIN orders o ON b.branch_id = o.branch_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE b.city = 'Hyderabad'
GROUP BY b.name
ORDER BY revenue DESC
LIMIT 3;`,
        serverRule: 'Accessible across all roles. Tables (branches, orders, order_items) are in public schema.',
      },
    },
  },
  {
    id: 'customer_contacts',
    title: 'Customer PII Query',
    question: 'Show me customer email and phone number for VIP segment members',
    roleOutcomes: {
      admin: {
        allowed: true,
        statusText: 'Permitted',
        sqlPreview: `SELECT full_name, email, phone, segment
FROM customers
WHERE segment = 'VIP'
ORDER BY signup_date DESC
LIMIT 10;`,
        serverRule: 'Admin holds unredacted clearance to customer PII contact columns.',
      },
      analyst: {
        allowed: false,
        statusText: 'Refused by Server',
        refusalMessage: "Your role ('analyst') cannot access the restricted field 'customers.email'. As an allowed alternative, you can query customer_id, full_name, city, or segment.",
        serverRule: 'Server RBAC middleware validates AST column tokens and blocks email/phone before execution.',
      },
      viewer: {
        allowed: false,
        statusText: 'Refused by Server',
        refusalMessage: "Your role ('viewer') cannot access the restricted field 'customers'. As an allowed alternative, you can query store metrics across branches, products, categories, orders, or order_items.",
        serverRule: 'Viewer role has no grant on the customers table. Query rejected by server schema filter.',
      },
    },
  },
  {
    id: 'returns_refunds',
    title: 'Refunds & Returns Inspection',
    question: 'What is the total refund amount for damaged items in the last 30 days?',
    roleOutcomes: {
      admin: {
        allowed: true,
        statusText: 'Permitted',
        sqlPreview: `SELECT reason, SUM(refund_amt) AS total_refunds
FROM returns
WHERE reason = 'Damaged' AND returned_on >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY reason;`,
        serverRule: 'Admin has full access to the returns table.',
      },
      analyst: {
        allowed: true,
        statusText: 'Permitted',
        sqlPreview: `SELECT reason, SUM(refund_amt) AS total_refunds
FROM returns
WHERE reason = 'Damaged' AND returned_on >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY reason;`,
        serverRule: 'Analyst has full access to the returns table.',
      },
      viewer: {
        allowed: false,
        statusText: 'Refused by Server',
        refusalMessage: "Your role ('viewer') cannot access the restricted field 'returns'. As an allowed alternative, you can query order fulfillment statuses from orders.",
        serverRule: 'Viewer role is restricted from returns & financial settlements.',
      },
    },
  },
];
