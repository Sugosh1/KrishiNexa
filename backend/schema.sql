-- KrishiNexa schema (PostgreSQL dialect). Generated from app/models.py.
-- Development uses SQLite via SQLAlchemy create_all; this file is for reference / manual setup.

CREATE TABLE products (
	id SERIAL NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	category VARCHAR(20) NOT NULL, 
	brand VARCHAR(60) NOT NULL, 
	price FLOAT NOT NULL, 
	stock INTEGER NOT NULL, 
	photo_url VARCHAR(255) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_products_category ON products (category);
CREATE INDEX ix_products_is_active ON products (is_active);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	phone VARCHAR(10) NOT NULL, 
	location VARCHAR(160) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(200) NOT NULL, 
	is_admin BOOLEAN NOT NULL, 
	wallet_paise INTEGER NOT NULL, 
	is_banned BOOLEAN NOT NULL, 
	ban_reason VARCHAR(300), 
	banned_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE INDEX ix_users_phone ON users (phone);
CREATE UNIQUE INDEX uq_users_name_lower ON users (lower(name));

CREATE TABLE auth_sessions (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token_hash)
);

CREATE INDEX ix_auth_sessions_user_id ON auth_sessions (user_id);

CREATE TABLE listings (
	id SERIAL NOT NULL, 
	farmer_id INTEGER NOT NULL, 
	crop_name VARCHAR(60) NOT NULL, 
	is_custom_crop BOOLEAN NOT NULL, 
	quantity_kg FLOAT NOT NULL, 
	base_price FLOAT NOT NULL, 
	photo_url VARCHAR(255) NOT NULL, 
	location VARCHAR(160) NOT NULL, 
	quality_grade VARCHAR(30), 
	closes_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	cancel_reason VARCHAR(12), 
	parent_id INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(farmer_id) REFERENCES users (id), 
	FOREIGN KEY(parent_id) REFERENCES listings (id) ON DELETE SET NULL
);

CREATE INDEX ix_listings_crop_name ON listings (crop_name);
CREATE INDEX ix_listings_closes_at ON listings (closes_at);
CREATE INDEX ix_listings_farmer_id ON listings (farmer_id);
CREATE INDEX ix_listings_status ON listings (status);

CREATE TABLE bids (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	bidder_id INTEGER NOT NULL, 
	amount FLOAT NOT NULL, 
	quantity_kg FLOAT NOT NULL, 
	withdrawn BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE CASCADE, 
	FOREIGN KEY(bidder_id) REFERENCES users (id)
);

CREATE INDEX ix_bids_bidder_id ON bids (bidder_id);
CREATE INDEX ix_bids_listing_id ON bids (listing_id);
CREATE INDEX ix_bids_listing_bidder ON bids (listing_id, bidder_id);

CREATE TABLE coupons (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	code VARCHAR(20) NOT NULL, 
	percent INTEGER NOT NULL, 
	listing_id INTEGER, 
	status VARCHAR(10) NOT NULL, 
	used_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (code), 
	UNIQUE (listing_id), 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE SET NULL
);

CREATE INDEX ix_coupons_user_id ON coupons (user_id);

CREATE TABLE messages (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	buyer_id INTEGER NOT NULL, 
	sender_id INTEGER NOT NULL, 
	body VARCHAR(500) NOT NULL, 
	is_read BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE CASCADE, 
	FOREIGN KEY(buyer_id) REFERENCES users (id), 
	FOREIGN KEY(sender_id) REFERENCES users (id)
);

CREATE INDEX ix_messages_thread ON messages (listing_id, buyer_id, id);

CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	message VARCHAR(300) NOT NULL, 
	type VARCHAR(30) NOT NULL, 
	listing_id INTEGER, 
	is_read BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE SET NULL
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE selections (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	bidder_id INTEGER NOT NULL, 
	rank VARCHAR(10) NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	price_per_kg FLOAT NOT NULL, 
	quantity_kg FLOAT NOT NULL, 
	completed_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE CASCADE, 
	FOREIGN KEY(bidder_id) REFERENCES users (id)
);

CREATE INDEX ix_selections_listing_id ON selections (listing_id);

CREATE TABLE orders (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price FLOAT NOT NULL, 
	subtotal FLOAT NOT NULL, 
	discount FLOAT NOT NULL, 
	total FLOAT NOT NULL, 
	coupon_id INTEGER, 
	address VARCHAR(200) NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(coupon_id) REFERENCES coupons (id)
);

CREATE INDEX ix_orders_user_id ON orders (user_id);
CREATE INDEX ix_orders_product_id ON orders (product_id);

CREATE TABLE payments (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	selection_id INTEGER NOT NULL, 
	buyer_id INTEGER NOT NULL, 
	farmer_id INTEGER NOT NULL, 
	amount_paise INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	paid_at TIMESTAMP WITHOUT TIME ZONE, 
	release_at TIMESTAMP WITHOUT TIME ZONE, 
	released_paise INTEGER NOT NULL, 
	refunded_paise INTEGER NOT NULL, 
	settled_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE CASCADE, 
	UNIQUE (selection_id), 
	FOREIGN KEY(selection_id) REFERENCES selections (id) ON DELETE CASCADE, 
	FOREIGN KEY(buyer_id) REFERENCES users (id), 
	FOREIGN KEY(farmer_id) REFERENCES users (id)
);

CREATE INDEX ix_payments_buyer_id ON payments (buyer_id);
CREATE INDEX ix_payments_farmer_id ON payments (farmer_id);
CREATE INDEX ix_payments_listing_id ON payments (listing_id);
CREATE INDEX ix_payments_status ON payments (status);

CREATE TABLE disputes (
	id SERIAL NOT NULL, 
	payment_id INTEGER NOT NULL, 
	reason VARCHAR(20) NOT NULL, 
	description VARCHAR(1000) NOT NULL, 
	buyer_photos VARCHAR(1000) NOT NULL, 
	farmer_response VARCHAR(1000), 
	farmer_photos VARCHAR(1000) NOT NULL, 
	farmer_responded_at TIMESTAMP WITHOUT TIME ZONE, 
	status VARCHAR(10) NOT NULL, 
	outcome VARCHAR(10), 
	admin_note VARCHAR(500), 
	resolved_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (payment_id), 
	FOREIGN KEY(payment_id) REFERENCES payments (id) ON DELETE CASCADE
);


CREATE TABLE payment_events (
	id SERIAL NOT NULL, 
	payment_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	note VARCHAR(300) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(payment_id) REFERENCES payments (id) ON DELETE CASCADE
);

CREATE INDEX ix_payment_events_payment_id ON payment_events (payment_id);

CREATE TABLE wallet_txns (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	amount_paise INTEGER NOT NULL, 
	balance_after_paise INTEGER NOT NULL, 
	payment_id INTEGER, 
	note VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(payment_id) REFERENCES payments (id) ON DELETE SET NULL
);

CREATE INDEX ix_wallet_txns_user_id ON wallet_txns (user_id);
