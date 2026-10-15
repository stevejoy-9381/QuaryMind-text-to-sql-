-- Charminar Mart Demo Schema
-- Retail chain with 12 branches across 4 South Indian cities

DROP TABLE IF EXISTS returns CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS branches CASCADE;

-- 1. Branches table
CREATE TABLE branches (
    branch_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    city VARCHAR(50) NOT NULL,
    region VARCHAR(50) NOT NULL,
    opened_on DATE NOT NULL,
    manager_name VARCHAR(100) NOT NULL
);

-- 2. Customers table (email is nullable per deliberate realism)
CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150),
    phone VARCHAR(20),
    city VARCHAR(50) NOT NULL,
    signup_date DATE NOT NULL,
    segment VARCHAR(20) NOT NULL CHECK (segment IN ('regular', 'premium', 'new'))
);

-- 3. Categories table (hierarchical parent-child)
CREATE TABLE categories (
    category_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    parent_category_id INT REFERENCES categories(category_id)
);

-- 4. Products table
CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    category_id INT NOT NULL REFERENCES categories(category_id),
    brand VARCHAR(100) NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL,
    cost_price NUMERIC(10, 2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT true
);

-- 5. Orders table (uses order_ts timestamp)
CREATE TABLE orders (
    order_id SERIAL PRIMARY KEY,
    customer_id INT NOT NULL REFERENCES customers(customer_id),
    branch_id INT NOT NULL REFERENCES branches(branch_id),
    order_ts TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('placed', 'shipped', 'delivered', 'cancelled')),
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('store', 'app', 'web')),
    discount_amt NUMERIC(10, 2) NOT NULL DEFAULT 0.00
);

-- 6. Order Items table (unit_price_at_sale may differ from current product price)
CREATE TABLE order_items (
    item_id SERIAL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    product_id INT NOT NULL REFERENCES products(product_id),
    qty INT NOT NULL CHECK (qty > 0),
    unit_price_at_sale NUMERIC(10, 2) NOT NULL
);

-- 7. Payments table (uses column amt and paid_ts)
CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES orders(order_id),
    method VARCHAR(50) NOT NULL,
    amt NUMERIC(10, 2) NOT NULL,
    paid_ts TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('paid', 'failed', 'refunded'))
);

-- 8. Returns table (uses refund_amt and returned_on date)
CREATE TABLE returns (
    return_id SERIAL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES orders(order_id),
    item_id INT NOT NULL REFERENCES order_items(item_id),
    reason TEXT,
    returned_on DATE NOT NULL,
    refund_amt NUMERIC(10, 2) NOT NULL
);

-- Indexes on all Foreign Keys
CREATE INDEX idx_categories_parent_category_id ON categories(parent_category_id);
CREATE INDEX idx_products_category_id ON products(category_id);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_branch_id ON orders(branch_id);
CREATE INDEX idx_order_items_order_id ON order_items(order_id);
CREATE INDEX idx_order_items_product_id ON order_items(product_id);
CREATE INDEX idx_payments_order_id ON payments(order_id);
CREATE INDEX idx_returns_order_id ON returns(order_id);
CREATE INDEX idx_returns_item_id ON returns(item_id);

-- Index on orders.order_ts
CREATE INDEX idx_orders_order_ts ON orders(order_ts);
