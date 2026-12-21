import allure
import pytest
from shared.assertions.response_validator import ResponseValidator
from shared.dataprovider.test_data_factory import TestDataFactory
from shared.testing.known_issue import xfail_if_upstream


@allure.feature("PetStore")
@allure.story("User")
@pytest.mark.petstore
class TestUser:
    """
    Tests for /user endpoints, including login and logout.
    Mirrors UserTests.java test for test: same names (snake_case), same assertions.
    See docs/petstore-parity.md.

    Each test deletes the users it creates through the created_usernames fixture.
    """

    # ── POST /user ────────────────────────────────────────────────────────────

    @allure.title("POST /user with a valid payload returns 200 and the created user id as the message")
    def test_create_user_happy_path(self, api, created_usernames):
        payload = TestDataFactory.user_payload()
        created_usernames.append(payload["username"])

        response = api.post("/user", json=payload)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            # PetStore returns {"code":200,"type":"unknown","message":"<id from the payload>"}
            .field_equals("message", str(payload["id"])))

    @allure.title("POST /user/createWithArray with a list of users returns 200")
    def test_create_users_with_array_happy_path(self, api, created_usernames):
        users = [TestDataFactory.user_payload(), TestDataFactory.user_payload()]
        # Java does not clean these users up; here they are deleted in teardown
        created_usernames.extend(u["username"] for u in users)

        response = api.post("/user/createWithArray", json=users)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

    @allure.title("POST /user/createWithList with a list of users returns 200")
    def test_create_users_with_list_happy_path(self, api, created_usernames):
        users = [TestDataFactory.user_payload() for _ in range(3)]
        # Java does not clean these users up; here they are deleted in teardown
        created_usernames.extend(u["username"] for u in users)

        response = api.post("/user/createWithList", json=users)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

    # ── GET /user/{username} ──────────────────────────────────────────────────

    @allure.title("GET /user/{username} for an existing user returns 200 with user data")
    def test_get_user_by_username_found(self, api, create_user):
        created_username = create_user()

        response = api.get(f"/user/{created_username}")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .has_field("id")
            .has_field("username")
            .has_field("email")
            .field_equals("username", created_username))

    @allure.title("GET /user/{username} for a non-existent username returns 404")
    def test_get_user_by_username_not_found(self, api):
        ghost = f"user_does_not_exist_{TestDataFactory.random_id()}"

        response = api.get(f"/user/{ghost}")

        (ResponseValidator.from_response(response)
            .status_code(404)
            .within_sla())

    # ── PUT /user/{username} ──────────────────────────────────────────────────

    @allure.title("PUT /user/{username} with updated fields returns 200 and saves the new values")
    def test_update_user_happy_path(self, api, create_user_record):
        created = create_user_record()
        created_username = created["username"]
        # Keep the same id and username so the server updates this record.
        # Public PetStore (2026.12.18): a PUT with a different id returns 200 but the
        # GET by username still shows the old values, so the id must be kept.
        # Reported upstream: https://github.com/swagger-api/swagger-petstore/issues/263
        updated_payload = TestDataFactory.user_payload()
        updated_payload["id"] = created["id"]
        updated_payload["username"] = created_username
        updated_payload["firstName"] = "UpdatedFirst"

        response = api.put(f"/user/{created_username}", json=updated_payload)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

        # Read the record back to prove the update was saved
        saved = api.get(f"/user/{created_username}")

        (ResponseValidator.from_response(saved)
            .status_code(200)
            .field_equals("id", updated_payload["id"])
            .field_equals("username", created_username)
            .field_equals("firstName", "UpdatedFirst")
            .field_equals("lastName", updated_payload["lastName"])
            .field_equals("email", updated_payload["email"]))

    @allure.title("PUT /user/{username} with a different id either saves the update or returns 400 "
                  "(xfails on known upstream issue #263)")
    @allure.issue("https://github.com/swagger-api/swagger-petstore/issues/263", "swagger-petstore#263")
    def test_update_user_different_id_known_issue_263(self, api, create_user_record, created_usernames):
        created = create_user_record()
        created_username = created["username"]
        old_first_name = created["firstName"]
        different_id = created["id"] + 1

        updated_payload = TestDataFactory.user_payload()
        updated_payload["id"] = different_id
        updated_payload["username"] = created_username
        updated_payload["firstName"] = "UpdatedFirst"
        # With bug #263 the PUT creates a second user under the same username, so teardown
        # deletes this username twice (cleanup ignores the 404 when there is only one).
        created_usernames.append(created_username)

        put = api.put(f"/user/{created_username}", json=updated_payload)
        saved = api.get(f"/user/{created_username}")

        saved_first_name = saved.json().get("firstName") if saved.status_code == 200 else None

        # Bug signature: the PUT reports success but the record was not changed.
        bug_seen = put.status_code == 200 and old_first_name is not None and saved_first_name == old_first_name
        xfail_if_upstream(bug_seen,
                          "https://github.com/swagger-api/swagger-petstore/issues/263",
                          "the update saved or a 400",
                          "200 but GET shows the old firstName",
                          "swagger-petstore public site")

        # Correct behavior: reject the mismatched id, or save the update.
        rejected = put.status_code == 400
        update_saved = saved_first_name == "UpdatedFirst"
        assert rejected or update_saved, (
            f"Expected PUT 400 or GET firstName 'UpdatedFirst', but PUT returned {put.status_code}, "
            f"GET returned {saved.status_code} with firstName {saved_first_name!r} "
            f"(created firstName {old_first_name!r})")

    # ── GET /user/login ───────────────────────────────────────────────────────

    @allure.title("GET /user/login with valid credentials returns 200 and a session token")
    def test_login_valid_credentials(self, api):
        # PetStore accepts any non-blank username/password
        response = api.get("/user/login", params={"username": "testuser", "password": "password123"})

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .has_field("message"))   # message contains the session token

    @allure.title("GET /user/login with missing credentials returns 200 on the public PetStore")
    def test_login_missing_credentials_returns200(self, api):
        # No username or password params
        response = api.get("/user/login")

        # PetStore public API returns 200 even without creds — document actual behavior
        # In a real API this should assert 400; adjust per your target system
        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

    # ── GET /user/logout ──────────────────────────────────────────────────────

    @allure.title("GET /user/logout always returns 200")
    def test_logout_happy_path(self, api):
        response = api.get("/user/logout")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

    # ── DELETE /user/{username} ───────────────────────────────────────────────

    @allure.title("DELETE /user/{username} for an existing user returns 200, then GET returns 404")
    def test_delete_user_happy_path(self, api, create_user, created_usernames):
        created_username = create_user()

        response = api.delete(f"/user/{created_username}")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

        # Confirm deletion — GET should now return 404
        # Public PetStore returned 404 on the GET right after delete in 3 of 3 runs (2026.11.20)
        verify = api.get(f"/user/{created_username}")
        ResponseValidator.from_response(verify).status_code(404)

        # Already deleted, so teardown has nothing left to clean up
        created_usernames.remove(created_username)

    @allure.title("DELETE /user/{username} for a non-existent user returns 404")
    def test_delete_user_not_found(self, api):
        ghost = f"ghost_user_{TestDataFactory.random_id()}"

        response = api.delete(f"/user/{ghost}")

        ResponseValidator.from_response(response).status_code(404)
