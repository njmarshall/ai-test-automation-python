# PetStore API test parity with the Java repo

Source of truth: `PetTests`, `StoreTests` and `UserTests` on `main` of the Java repo
(`ai-test-automation`, `api/src/test/java/com/aitesting/petstore/api/`).
Java has 30 tests: Pet 12 (`findByStatus_validStatus` runs 3 statuses), Store 6, User 12.

Why: PetStore is a cross-framework benchmark. The same 30 tests run against the same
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

## User (12)

| Java test | Python test | Before |
|---|---|---|
| `createUser_happyPath` | `test_create_user_happy_path` | new |
| `createUsersWithArray_happyPath` | `test_create_users_with_array_happy_path` | new |
| `createUsersWithList_happyPath` | `test_create_users_with_list_happy_path` | new |
| `getUserByUsername_found` | `test_get_user_by_username_found` | new |
| `getUserByUsername_notFound` | `test_get_user_by_username_not_found` | new |
| `updateUser_happyPath` | `test_update_user_happy_path` | new |
| `updateUser_differentId_knownIssue263` | `test_update_user_different_id_known_issue_263` | new (added after the parity change, with the Java test) |
| `login_validCredentials` | `test_login_valid_credentials` | new |
| `login_missingCredentials_returns200` | `test_login_missing_credentials_returns200` | new |
| `logout_happyPath` | `test_logout_happy_path` | new |
| `deleteUser_happyPath` | `test_delete_user_happy_path` | new |
| `deleteUser_notFound` | `test_delete_user_not_found` | new |

Totals: 30 Java, 30 Python. 11 existed before in some form (8 functions, one of them
parametrized 3 ways), 18 came with the parity change, and 1 (the known issue #263 test)
was added later in both repos.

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

- **Known issue #263 xfails instead of skipping.** Java's `KnownIssue.skipIfUpstream`
  throws `SkipException`; Python's `xfail_if_upstream` calls `pytest.xfail` with the same
  reason format and the same argument checks. In pytest, xfail is the result for "this
  ran and hit a known bug"; a skip would read as "did not run".
- **Known issue #263 scope.** Java's scope is `swagger-petstore 1.0.9 (Docker) and the
  public site`, because its gate runs against a pinned Docker image. Python runs PetStore
  only against the public site, so its scope is `swagger-petstore public site`.
- **Known issue #263 cleanup.** With the bug, the PUT creates a second user under the same
  username. Python deletes that username twice in teardown (the 404 on the second delete
  is ignored when there is only one record).

## Known differences not changed here

- **SLA.** Java's `withinSla` uses `LIVE_API_SLA_MS` (default 8000 ms) for live servers.
  Python's `within_sla()` uses `RESPONSE_TIME_SLA_MS` (default 3000 ms), so Python is
  stricter.
- **Two checks from `main` were dropped for parity, then restored.** The old `test_get_pet`
  and `test_get_order` asserted the returned id. They were dropped to match Java, which
  only checked that `id` exists. Java PR #44 and Python PR #3 now assert the id
  in both repos. See the next section.

## Doubtful assertions: fixed in both repos

These Java assertions were copied as they were in the parity change. They are now
fixed in both repos with the same assertions: Java PR #44 (tracker row 40) and Python
PR #3.

| Test | Before | Now (both repos) |
|---|---|---|
| `getPetById_found` / `test_get_pet_by_id_found` | `id`, `name`, `status` exist | `id` is the created id, `name` is `Buddy`, `status` is `available` |
| `getOrder_found` / `test_get_order_found` | `id`, `petId`, `status` exist | `id` is the placed order id, `petId` exists, `status` is `placed` |
| `deletePet_notFound` / `test_delete_pet_not_found` | a fixed "non-existent" id, 404 or 200 accepted | create a pet, delete it (200), delete it again: exactly 404 |
| `getPetById_invalidId` / `test_get_pet_by_id_invalid_id` | description said 400, test asserts 404 | description says 404 (actual PetStore behavior; a real API should return 400) |
| `findByStatus_invalidStatus` / `test_find_by_status_invalid_status` | 200 only; description said 400 | 200 and the body is an empty list; description says so |
| `createUser_happyPath` / `test_create_user_happy_path` | `message` exists | `message` is the payload id as a string |
| `updatePet_happyPath` / `test_update_pet_happy_path` | PUT response only | also GET after the PUT: `id`, `name`, `status`, `photoUrls` were saved |
| `updateUser_happyPath` / `test_update_user_happy_path` | status 200 only | the PUT keeps the created id; GET after it: `id`, `username`, `firstName`, `lastName`, `email` were saved |

`updateUser_happyPath` must send the created user's id. With a different id the public
PetStore returns 200 but creates a second user, and the GET by username still returns
the old record: https://github.com/swagger-api/swagger-petstore/issues/263.

Java also changed `ResponseValidator.fieldEquals` to compare numbers by value, because
JsonPath returns an Integer for small ids and the tests pass a Long. Python needs no
change: `json` returns `int` for every size of id, and `field_equals` uses `==`. All six
Java `fieldEquals` unit cases give the same result in Python. One difference stays, as
already documented and unit tested: Python's `==` makes `true` equal `1`, which Java
rejects. No PetStore test compares a boolean with a number.
