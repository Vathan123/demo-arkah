# Database fields and nullability

This describes the schema after the initial, status and UUID migrations, not fields that the client necessarily has to send. **NOT NULL** means PostgreSQL requires a value. **NULL** means the column may be empty (`NULL`). A database-generated ID or a column with a default is NOT NULL but can be omitted by the client. The API may validate more strictly than the database.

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
| role_name | NOT NULL | Required, unique |
| status | NOT NULL | Defaults to `active` |

Superior role IDs are stored in `role_superiors`, not in a roles column.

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
| company_id | NOT NULL | Derived from authenticated session; references companies |
| user_id | NOT NULL | Required login ID; unique within company |
| name | NOT NULL | Required |
| password_hash | NOT NULL | Backend generates it from the required password; never returned |
| role_id | NOT NULL | Required; references roles |
| status | NOT NULL | Defaults to `active` |
| phone_number | NULL | Optional |
| profile_url | NULL | Optional; created from the uploaded image when present |
| token_version | NOT NULL | Backend-managed; defaults to 0 |

User permissions are stored in `user_permissions`. An empty permission list is allowed. For the multipart endpoint, `user_id`, `name`, `password`, and `role_id` are required; `company_id` is derived from the session. `permission_ids`, `status`, `phone_number`, and `image` are optional. JSON `POST /users` continues to accept an optional `profile_url` directly.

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
| company_id | NOT NULL | References companies |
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
