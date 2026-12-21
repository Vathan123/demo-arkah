# Database fields and nullability

This describes the schema through Alembic revision `012_add_item_hsn`, not fields that the client necessarily has to send. **NOT NULL** means PostgreSQL requires a value. **NULL** means the column may be empty (`NULL`). A database-generated ID or a column with a default is NOT NULL but can be omitted by the client. The API may validate more strictly than the database.

## companies

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| company_name | NOT NULL | Required for company creation |
| phone_number | NULL | Optional |
| address | NULL | Optional |
| gstin | NULL | Optional |
| pan | NULL | Optional |
| status | NOT NULL | Defaults to `active` |

## roles

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| company_id | NULL for the built-in role | UUID foreign key to companies. Required for ordinary roles. |
| role_name | NOT NULL | Required and globally unique |
| status | NOT NULL | Defaults to `active` |

Superior role IDs are stored in `role_superiors`. The API allows links within the company and links to the built-in role. Migration 009 uses the assigned users' original company to backfill ordinary roles. Unassigned roles go to the seeded Arkah company. The migration stops if existing data has ambiguous ownership or incompatible superior links.

## permissions

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| display_name | NOT NULL | Supplied by a manual migration |
| code | NOT NULL | Unique; supplied by a manual migration |
| is_visible | NOT NULL | Defaults to `true` |
| status | NOT NULL | Defaults to `active` |

## users

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| user_id | NOT NULL | Required login ID; globally unique across all companies |
| name | NOT NULL | Required |
| password_hash | NOT NULL | Backend generates it from the required password; never returned |
| role_id | NOT NULL | Required; references roles |
| status | NOT NULL | Defaults to `active` |
| phone_number | NULL | Optional |
| profile_url | NULL | Optional; created from the uploaded image when present |
| token_version | NOT NULL | Backend-managed; defaults to 0 |

Permissions are stored once per user in `user_permissions`. An empty permission list is allowed. For the multipart endpoint, `user_id`, `name`, `password`, and `role_id` are required; `company_id` is required in the query string. `company_ids`, `permission_ids`, `status`, `phone_number`, and `image` are optional. Create requests store initial company memberships in `user_company_memberships`. JSON `POST /users` continues to accept an optional `profile_url` directly.

## user_company_memberships

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| user_id | NOT NULL | UUID foreign key to `users.id` |
| company_id | NOT NULL | UUID foreign key to `companies.id` |
| status | NOT NULL | Defaults to `active`. Accepts `active` or `inactive`. |
| created_at | NOT NULL | Database timestamp at creation |
| updated_at | NOT NULL | Database timestamp at creation or membership update |

Each `(user_id, company_id)` pair is unique. Migration 008 backfilled memberships from the original company. Migration 010 verifies that those memberships exist before removing `users.company_id`. Company access is stored in memberships.

## role_default_permissions

| Column | Nullability | Meaning |
| --- | --- | --- |
| role_id | NOT NULL | UUID foreign key to roles. Part of the composite primary key. |
| permission_id | NOT NULL | UUID foreign key to permissions. Part of the composite primary key. |

Ordinary roles store suggested selections for user setup. The built-in super-admin role stores every active permission. Migration 008 backfills those rows and a trigger updates them when permissions are added or change status.

## user_permissions

| Column | Nullability | How supplied |
| --- | --- | --- |
| user_id | NOT NULL | Foreign key to `users.id`; part of composite primary key |
| permission_id | NOT NULL | Foreign key to `permissions.id`; part of composite primary key |

The pair is unique. This `user_id` is the internal UUID database ID, not the login ID in `users.user_id`.

## role_superiors

| Column | Nullability | How supplied |
| --- | --- | --- |
| role_id | NOT NULL | Foreign key to `roles.id`; part of composite primary key |
| superior_role_id | NOT NULL | Foreign key to `roles.id`; part of composite primary key |

The pair is unique.

## login_events

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| user_id | NOT NULL | Internal user ID, references users |
| company_id | NULL | References companies on older company-scoped rows. Global login rows use null. |
| login_at | NOT NULL | Database timestamp defaults to current time |

Daily login count is calculated for the response; it is not a stored column.

## login_limits

| Column | Nullability | How supplied |
| --- | --- | --- |
| key | NOT NULL | Backend-generated hashed limiter key, primary key |
| count | NOT NULL | Defaults to 0 |
| window_start | NOT NULL | Set by backend |
| blocked_until | NULL | Set while blocked, otherwise NULL |

## alembic_version

Alembic maintains this internal table after migrations run. Its `version_num` is NOT NULL and records the current revision; clients do not create or update it.


## refresh_sessions

| Column | Nullability | How supplied |
| --- | --- | --- |
| id | NOT NULL | Database-generated UUID primary key |
| user_id | NOT NULL | UUID foreign key to users |
| token_hash | NOT NULL | Backend-generated SHA-256 hash; unique |
| csrf_hash | NOT NULL | Backend-generated SHA-256 hash |
| token_version | NOT NULL | Captured from the user to revoke sessions after password changes |
| expires_at | NOT NULL | End of session, capped at the 05:00 Asia/Kolkata cutoff |

Refresh tokens are rotated; only hashes are stored in this table. Expired entries require a future cleanup process.


## Masters tables

Migration `011_masters_module` creates the four company-owned Masters tables and seeds the `masters.view` and `masters.manage` permissions. Migration `012_add_item_hsn` adds nullable `items.hsn` as text. The database trigger from migration 008 adds both permissions to the built-in `super-admin` role defaults. Downgrading revision 011 deletes Masters data and removes user grants and role defaults for these two permission codes.

Each table has these shared columns: `id` (NOT NULL, database-generated UUID primary key), `company_id` (NOT NULL, UUID foreign key to `companies`), `status` (NOT NULL, default `active`, check `active` or `inactive`), `created_at` and `updated_at` (NOT NULL, database timestamps with time zones). All business columns are nullable in PostgreSQL; the API enforces required fields and conditional rules.

| Table | Business columns |
| --- | --- |
| `customers` | `customer_code` (varchar 32, generated by the backend as a per-company `CUST-001` sequence, unique within the company case-insensitively), `customer_name` (varchar 200), `phone_number` (varchar 32), `email`, `pan` (varchar 32), `gstin` (varchar 32), `registration_type` (varchar 12, check `registered` or `unregistered`), `address` (varchar 500), `state`, `pincode`, `type` (varchar 8, check `lead` or `customer`) |
| `items` | `item_code` (varchar 64, unique within the company case-insensitively), `item_name` (varchar 200), `hsn` (nullable varchar), `taxability` (text), `gst` (text), `type_of_supply` (varchar 7, check `service` or `goods`), `item_type` (varchar 11, check `product` or `accessories`), `brand` (text), `category` (text), `uom` (text), `is_stock_item` (boolean), `description` (text), `image_url` (varchar 2048), `type` (varchar 4, check `temp` or `main`) |
| `suppliers` | `supplier_name` (varchar 200), `phone_number` (varchar 32), `email`, `pan` (varchar 32), `gstin` (varchar 32), `registration_type` (varchar 12, check `registered` or `unregistered`), `address` (varchar 500), `state`, `pincode` |
| `facilities` | `facility_name` (varchar 200, unique within the company case-insensitively), `type` (varchar 9, check `warehouse` or `store`), `address` (varchar 500) |

`customer_code_sequences` stores per-company customer code counters: `company_id` (NOT NULL, UUID primary key and foreign key to `companies`) and `last_value` (NOT NULL, bigint, default 0). The backend increments it atomically in the same transaction when creating any customer or lead. It has no API endpoint of its own.

Item and facility uniqueness use case-insensitive PostgreSQL expression indexes on `(company_id, lower(...))`. Each table also has lookup indexes on `company_id`; customers, items and suppliers have `(company_id, name)` indexes for list sorting.


## Stock tables

Migration `013_stock_inventory_module` adds `stock.view` and `stock.manage`, company-scoped inventory tables and financial-year number counters. The super-admin permission trigger grants both module permissions. All primary IDs are database-generated UUIDs. All quantities use `NUMERIC(14,3)` and prices/monetary totals use `NUMERIC(14,2)`.

| Table | Columns and nullability |
| --- | --- |
| `grns` | `id` (UUID PK, NOT NULL), `company_id` (UUID FK, NOT NULL), `supplier_id` (UUID FK, NULL while draft), `grn_date` (date, NULL while draft), `invoice_value` (numeric 14,2, NULL), `no_of_items` (integer, NOT NULL, backend row count), `status` (varchar 12, NOT NULL, default `DRAFT`, check `DRAFT`/`SUBMITTED`/`CANCELLED`), `idempotency` (varchar 255, NOT NULL, unique per company), `idempotency_hash` (varchar 64, NOT NULL, backend SHA-256 of original request for replay comparison), `cancel_reason` (text, NULL), `notes` (text, NULL), timestamps (NOT NULL). |
| `grn_items` | `id` (UUID PK, NOT NULL), `grn_id` (UUID FK, NOT NULL), `item_id` (UUID FK, NULL while draft), `price` (numeric 14,2, NULL), `qty` (numeric 14,3, NULL while draft), `facility_breakdown` (JSONB, NULL while draft), timestamps (NOT NULL). |
| `inventory` | `id` (UUID PK, NOT NULL), `company_id`, `facility_id`, `item_id` (UUID FKs, NOT NULL), `on_hand` (numeric 14,3, NOT NULL, default 0 and check nonnegative), timestamps (NOT NULL). Unique by company, facility and item. |
| `stock_movements` | `id` (UUID PK, NOT NULL), `company_id`, `facility_id`, `item_id` (UUID FKs, NOT NULL), `movement_type`, `category` (`IN`/`OUT`), `qty_delta`, `qty_before`, `qty_after` (NOT NULL), `reference_id` (UUID, NULL; polymorphic), `reference_type` (varchar 32, NULL), `created_at` (NOT NULL). |
| `stock_adjustments` | `id` (UUID PK, NOT NULL), `company_id`, `facility_id`, `item_id` (UUID FKs, NOT NULL), `adjustment_number` (varchar 32, NOT NULL, unique per company), `qty_adjusted` (signed numeric 14,3, nonzero), `qty_before`, `qty_after` (numeric 14,3, NOT NULL and nonnegative), `reason` (varchar 200, NOT NULL), `notes` (text, NULL), timestamps (NOT NULL). |
| `transfers` | `id` (UUID PK, NOT NULL), `company_id` (UUID FK, NOT NULL), `transfer_number` (varchar 32, NOT NULL, unique per company), `no_of_items` (integer, NOT NULL, backend row count), `status` (varchar 12, NOT NULL, default `DRAFT`, check `DRAFT`/`SUBMITTED`), `notes` (text, NULL), timestamps (NOT NULL). |
| `transfer_items` | `id` (UUID PK, NOT NULL), `transfer_id` (UUID FK, NOT NULL), `item_id`, `from_facility`, `to_facility` (UUID FKs, NULL while draft), `qty` (numeric 14,3, NULL while draft), timestamps (NOT NULL). |
| `stock_adjustment_sequences`, `transfer_sequences` | `id` (UUID PK, NOT NULL), `company_id` (UUID FK, NOT NULL), `financial_year` (varchar 5, NOT NULL), `last_value` (bigint, NOT NULL, default 0); unique `(company_id, financial_year)`. |

GRN and transfer child rows may be incomplete while their parent is `DRAFT`. Submission validates the header, item, quantity and facility allocation fields. `facility_breakdown` stores a JSONB array of `{facility_id, qty}` objects; the service verifies that referenced facilities belong to the GRN's company and that allocated quantities sum to the line quantity. GRN idempotency stores a backend hash so an identical client retry returns the existing record and a changed request with the same key returns a conflict.

Adjustment numbers use `ADJ-YY-YY-NNN`; transfer numbers use `TRS-YY-YY-NNN`. Their independent counters restart per company each Indian financial year (April 1 through March 31). The sequence update is atomic. Inventory updates and append-only movement rows commit in the same transaction. The database also prevents negative on-hand balances.


## Sales module (migration 014)

All primary keys are UUIDs (backup membership uses a composite pair of UUID foreign keys). Internal audit columns are stored but not returned by sales APIs. Migration operations are manually authored.

### sales_references

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `company_id` | `UUID` | No |
| `ref_name` | `VARCHAR(50)` | No |
| `customer_id` | `UUID` | No |
| `sales_executive_id` | `UUID` | No |
| `is_credit` | `BOOLEAN` | No |
| `mobile_no` | `VARCHAR(32)` | Yes |
| `status` | `VARCHAR(20)` | No |
| `stage` | `VARCHAR(30)` | No |
| `id` | `UUID` | No |
| `created_by` | `UUID` | No |
| `updated_by` | `UUID` | Yes |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |

### reference_backups

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `reference_id` | `UUID` | No |
| `user_id` | `UUID` | No |
| `position` | `INTEGER` | No |

### sales_number_sequences

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `UUID` | No |
| `company_id` | `UUID` | No |
| `financial_year` | `VARCHAR(5)` | No |
| `kind` | `VARCHAR(3)` | No |
| `last_value` | `INTEGER` | No |

### enquiries

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `company_id` | `UUID` | No |
| `ref_id` | `UUID` | No |
| `enquiry_no` | `VARCHAR(50)` | No |
| `enquiry_date` | `DATE` | No |
| `status` | `VARCHAR(20)` | No |
| `reason` | `TEXT` | Yes |
| `id` | `UUID` | No |
| `created_by` | `UUID` | No |
| `updated_by` | `UUID` | Yes |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |

### extractions

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `company_id` | `UUID` | No |
| `enquiry_id` | `UUID` | No |
| `sequence_number` | `INTEGER` | No |
| `filename` | `VARCHAR(255)` | No |
| `content_type` | `VARCHAR(100)` | No |
| `size_bytes` | `INTEGER` | No |
| `object_key` | `TEXT` | No |
| `file_url` | `TEXT` | No |
| `status` | `VARCHAR(20)` | No |
| `attempt_count` | `INTEGER` | No |
| `cycle_attempts` | `INTEGER` | No |
| `next_attempt_at` | `TIMESTAMP WITH TIME ZONE` | Yes |
| `last_error` | `TEXT` | Yes |
| `lease_token` | `UUID` | Yes |
| `lease_expires_at` | `TIMESTAMP WITH TIME ZONE` | Yes |
| `started_at` | `TIMESTAMP WITH TIME ZONE` | Yes |
| `completed_at` | `TIMESTAMP WITH TIME ZONE` | Yes |
| `id` | `UUID` | No |
| `created_by` | `UUID` | No |
| `updated_by` | `UUID` | Yes |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |

### enquiry_items

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `enquiry_id` | `UUID` | No |
| `item_id` | `UUID` | Yes |
| `extraction_id` | `UUID` | Yes |
| `extraction_line_number` | `INTEGER` | Yes |
| `extracted_item_name` | `TEXT` | Yes |
| `extracted_item_code` | `TEXT` | Yes |
| `extracted_qty` | `NUMERIC(15, 3)` | Yes |
| `qty` | `NUMERIC(15, 3)` | Yes |
| `match_status` | `VARCHAR(20)` | No |
| `line_number` | `INTEGER` | No |
| `is_deleted` | `BOOLEAN` | No |
| `id` | `UUID` | No |
| `created_by` | `UUID` | No |
| `updated_by` | `UUID` | Yes |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |

### quotations

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `company_id` | `UUID` | No |
| `ref_id` | `UUID` | No |
| `enquiry_id` | `UUID` | Yes |
| `quotation_no` | `VARCHAR(50)` | No |
| `quotation_date` | `DATE` | No |
| `status` | `VARCHAR(20)` | No |
| `reason` | `TEXT` | Yes |
| `subtotal` | `NUMERIC(18, 2)` | No |
| `discount_amount` | `NUMERIC(18, 2)` | No |
| `taxable_amount` | `NUMERIC(18, 2)` | No |
| `tax_amount` | `NUMERIC(18, 2)` | No |
| `order_value` | `NUMERIC(18, 2)` | No |
| `id` | `UUID` | No |
| `created_by` | `UUID` | No |
| `updated_by` | `UUID` | Yes |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |

### quotation_items

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `quotation_id` | `UUID` | No |
| `item_id` | `UUID` | No |
| `qty` | `NUMERIC(15, 3)` | No |
| `price` | `NUMERIC(18, 2)` | Yes |
| `line_number` | `INTEGER` | No |
| `amount` | `NUMERIC(18, 2)` | No |
| `gst_rate` | `NUMERIC(7, 4)` | Yes |
| `discount_amount` | `NUMERIC(18, 2)` | No |
| `taxable_amount` | `NUMERIC(18, 2)` | No |
| `tax_amount` | `NUMERIC(18, 2)` | No |
| `is_deleted` | `BOOLEAN` | No |
| `id` | `UUID` | No |
| `created_by` | `UUID` | No |
| `updated_by` | `UUID` | Yes |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |

Company-aware document/extraction foreign keys are defined in migration 014. Services validate company ownership and active status of customer/item/executive inputs. RF/ENQ/QTN allocation is atomic per company and financial year. Extraction source pairs and enquiry line numbers are unique. Lease tokens and parent locks protect concurrent claims and writes. Quotation line rate, allocated discount and tax are stored snapshots.


## Quotation splits (migration 015)

`quotation_splits` stores optional allocations for a quotation item. `id` is a UUID primary key; `quotation_item_id` is a non-null UUID foreign key with cascade delete; `split_key` is non-null text up to 100 characters and unique within the item; `qty` is non-null `numeric(15,3)` and must be positive. When an item has splits, the service checks that their total equals `quotation_items.qty`. A draft PATCH replaces splits only when the field is present.
