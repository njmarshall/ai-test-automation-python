# PetStore API test parity with the Java repo

Source of truth: `PetTests`, `StoreTests` and `UserTests` on `main` of the Java repo
(`ai-test-automation`, `api/src/test/java/com/aitesting/petstore/api/`).
Java has 29 tests: Pet 12 (`findByStatus_validStatus` runs 3 statuses), Store 6, User 11.

Why: PetStore is a cross-framework benchmark. The same 29 tests run against the same
public API in both frameworks, so a failure in one framework only points to the
framework, and a failure in both points to the API.

Each Python test has the Java name in snake_case and the same assertions: same status
codes, same fields checked, same follow-up checks. Where Java documents real PetStore
behavior instead of the spec, Python does the same and keeps the Java comment.

"Before" is what `main` had before this change (11 tests: 7 pet, 4 store, no user tests).

## Pet (12)

| Java test | Python test | Before |
|---|---|---|
| `createPet_happyPath` | `test_create_pet_happy_path` | renamed from `test_create_pet` |
| `createPet_withAllFields` | `test_create_pet_with_all_fields` | new |
| `getPetById_found` | `test_get_pet_by_id_found` | renamed from `test_get_pet` |
| `getPetById_notFound` | `test_get_pet_by_id_not_found` | new |
| `getPetById_invalidId` | `test_get_pet_by_id_invalid_id` | new |
| `updatePet_happyPath` | `test_update_pet_happy_path` | renamed from `test_update_pet` |
| `deletePet_happyPath` | `test_delete_pet_happy_path` | renamed from `test_delete_pet` |
| `deletePet_notFound` | `test_delete_pet_not_found` | new |
| `findByStatus_validStatus` (available) | `test_find_by_status_valid_status[available]` | renamed from `test_find_by_status` |
| `findByStatus_validStatus` (pending) | `test_find_by_status_valid_status[pending]` | renamed from `test_find_by_status` |
| `findByStatus_validStatus` (sold) | `test_find_by_status_valid_status[sold]` | renamed from `test_find_by_status` |
| `findByStatus_invalidStatus` | `test_find_by_status_invalid_status` | new |

## Store (6)

| Java test | Python test | Before |
|---|---|---|
| `getInventory_happyPath` | `test_get_inventory_happy_path` | renamed from `test_get_inventory` |
| `placeOrder_happyPath` | `test_place_order_happy_path` | renamed from `test_place_order` |
| `placeOrder_zeroQuantity_isAccepted` | `test_place_order_zero_quantity_is_accepted` | new |
| `getOrder_found` | `test_get_order_found` | renamed from `test_get_order` |
| `getOrder_notFound` | `test_get_order_not_found` | new |
| `deleteOrder_happyPath` | `test_delete_order_happy_path` | renamed from `test_delete_order` |

## User (11)

| Java test | Python test | Before |
|---|---|---|
| `createUser_happyPath` | `test_create_user_happy_path` | new |
| `createUsersWithArray_happyPath` | `test_create_users_with_array_happy_path` | new |
| `createUsersWithList_happyPath` | `test_create_users_with_list_happy_path` | new |
| `getUserByUsername_found` | `test_get_user_by_username_found` | new |
| `getUserByUsername_notFound` | `test_get_user_by_username_not_found` | new |
| `updateUser_happyPath` | `test_update_user_happy_path` | new |
| `login_validCredentials` | `test_login_valid_credentials` | new |
| `login_missingCredentials_returns200` | `test_login_missing_credentials_returns200` | new |
| `logout_happyPath` | `test_logout_happy_path` | new |
| `deleteUser_happyPath` | `test_delete_user_happy_path` | new |
| `deleteUser_notFound` | `test_delete_user_not_found` | new |

Totals: 29 Java, 29 Python. 11 existed before in some form (8 functions, one of them
parametrized 3 ways), 18 are new.

## Where Python differs from Java on purpose

These change cleanup and test data only, never an assertion.

- **Cleanup of tests Java leaves behind.** `createPet_withAllFields`,
  `placeOrder_zeroQuantity_isAccepted`, `createUsersWithArray_happyPath` and
  `createUsersWithList_happyPath` do not delete what they create in Java. In Python
  they do, through the per-test cleanup fixtures.
- **Cleanup is recorded before the checks** when the payload carries its own id or
  username, so a record the server did create is still deleted if a check fails.
- **Usernames get a random number.** Java builds the username from first and last name
  only. The public PetStore is shared, so a plain `janesmith` can already exist, and
  teardown would delete someone else's user.

## Known differences not changed here

- **SLA.** Java's `withinSla` uses `LIVE_API_SLA_MS` (default 8000 ms) for live servers.
  Python's `within_sla()` uses `RESPONSE_TIME_SLA_MS` (default 3000 ms), so Python is
  stricter.
- **Two checks from `main` were dropped for parity.** The old `test_get_pet` asserted
  `id` equals the created pet's id, and the old `test_get_order` asserted `id` equals
  the placed order's id. Their Java twins only check that `id` exists, so the Python
  tests now do the same. See the next section.

## Java assertions that look wrong (copied as they are)

- `getPetById_found` and `getOrder_found` check that `id` exists, not that it is the id
  that was requested. A server that returned a different record would pass.
- `deletePet_notFound` accepts 404 or 200, so it cannot fail on the status it is named
  for. Its description says 404.
- `getPetById_invalidId` and `findByStatus_invalidStatus` have descriptions that say
  400, but assert 404 and 200. The assertions document the public PetStore, so the
  descriptions are the stale part.
- `createUser_happyPath`'s description promises "the created user ID", but the test
  only checks that `message` exists.
- `updatePet_happyPath` and `updateUser_happyPath` never read the record back, so they
  do not prove the update was stored. `updateUser_happyPath` checks only the status.
