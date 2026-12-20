import allure
import pytest
from shared.assertions.response_validator import ResponseValidator
from shared.dataprovider.test_data_factory import TestDataFactory


@allure.feature("PetStore")
@allure.story("Pet CRUD")
@pytest.mark.petstore
class TestPet:
    """
    Full CRUD tests for /pet endpoints.
    Mirrors PetTests.java test for test: same names (snake_case), same assertions.
    See docs/petstore-parity.md.

    Each test is self-contained: it creates its own data, acts, asserts, and cleans
    up through the created_pet_ids fixture, so tests do not depend on run order.
    """

    # ── POST /pet ─────────────────────────────────────────────────────────────

    @allure.title("POST /pet with a valid payload returns 200 and the persisted pet id")
    @pytest.mark.smoke
    def test_create_pet_happy_path(self, api, created_pet_ids):
        payload = TestDataFactory.pet_payload("Buddy", "available")
        # The payload carries its own id, so it is recorded for cleanup before the checks run
        created_pet_ids.append(payload["id"])

        response = api.post("/pet", json=payload)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .has_field("id")
            .field_equals("name", payload["name"])
            .field_equals("status", "available"))

    @allure.title("POST /pet with all optional fields (tags, category, photoUrls) succeeds")
    def test_create_pet_with_all_fields(self, api, created_pet_ids):
        payload = TestDataFactory.random_pet_payload()
        # Java does not clean this pet up; here it is deleted in teardown
        created_pet_ids.append(payload["id"])

        response = api.post("/pet", json=payload)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .has_field("id")
            .has_field("category")
            .has_field("tags"))

    # ── GET /pet/{id} ─────────────────────────────────────────────────────────

    @allure.title("GET /pet/{id} for an existing pet returns 200 with its data")
    def test_get_pet_by_id_found(self, api, create_pet):
        pet_id = create_pet("Buddy", "available")

        response = api.get(f"/pet/{pet_id}")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .field_equals("id", pet_id)
            .field_equals("name", "Buddy")
            .field_equals("status", "available"))

    @allure.title("GET /pet/{id} for a pet that was just deleted returns 404")
    def test_get_pet_by_id_not_found(self, api, create_pet, created_pet_ids):
        # A fixed "non-existent" id can be created by anyone on the public PetStore,
        # so create a pet and delete it to get an id that is known to be gone.
        deleted_pet_id = create_pet("Buddy", "available")

        delete_response = api.delete(f"/pet/{deleted_pet_id}")
        ResponseValidator.from_response(delete_response).status_code(200)

        # Already deleted, so teardown has nothing left to clean up
        created_pet_ids.remove(deleted_pet_id)

        response = api.get(f"/pet/{deleted_pet_id}")

        ResponseValidator.from_response(response).status_code(404)

    @allure.title("GET /pet/{id} with a non-numeric id returns 404 on the public PetStore")
    @allure.description("Documents actual behavior; a real API should return 400.")
    def test_get_pet_by_id_invalid_id(self, api):
        response = api.get("/pet/not-a-number")

        (ResponseValidator.from_response(response)
            .status_code(404)  # ✅ actual PetStore behavior: 404, not 400
            .within_sla())

    # ── PUT /pet ──────────────────────────────────────────────────────────────

    @allure.title("PUT /pet with an updated name and status returns 200 and saves the new values")
    def test_update_pet_happy_path(self, api, create_pet):
        pet_id = create_pet("Buddy", "available")
        # Preserve the created ID so the server can locate the record
        update_payload = {
            "id": pet_id,
            "name": "UpdatedBuddy",
            "status": "pending",
            "photoUrls": ["https://example.com/updated.jpg"],
        }

        response = api.put("/pet", json=update_payload)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .field_equals("id", pet_id)
            .field_equals("name", "UpdatedBuddy")
            .field_equals("status", "pending"))

        # The PUT echoes its input, so read the record back to prove it was saved
        saved = api.get(f"/pet/{pet_id}")

        (ResponseValidator.from_response(saved)
            .status_code(200)
            .field_equals("id", pet_id)
            .field_equals("name", "UpdatedBuddy")
            .field_equals("status", "pending")
            .field_equals("photoUrls", ["https://example.com/updated.jpg"]))

    # ── DELETE /pet/{id} ──────────────────────────────────────────────────────

    @allure.title("DELETE /pet/{id} for an existing pet returns 200, then GET returns 404")
    def test_delete_pet_happy_path(self, api, create_pet, created_pet_ids):
        pet_id = create_pet("Buddy", "available")

        response = api.delete(f"/pet/{pet_id}")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

        # Confirm deletion — subsequent GET should 404
        # Already deleted, so teardown has nothing left to clean up
        created_pet_ids.remove(pet_id)

        verify_response = api.get(f"/pet/{pet_id}")
        ResponseValidator.from_response(verify_response).status_code(404)

    @allure.title("DELETE /pet/{id} for a pet that was just deleted returns 404")
    def test_delete_pet_not_found(self, api, create_pet, created_pet_ids):
        # A fixed "non-existent" id can be created by anyone on the public PetStore,
        # so create a pet and delete it to get an id that is known to be gone.
        deleted_pet_id = create_pet("Buddy", "available")

        delete_response = api.delete(f"/pet/{deleted_pet_id}")
        ResponseValidator.from_response(delete_response).status_code(200)

        # Already deleted, so teardown has nothing left to clean up
        created_pet_ids.remove(deleted_pet_id)

        response = api.delete(f"/pet/{deleted_pet_id}")

        ResponseValidator.from_response(response).status_code(404)

    # ── GET /pet/findByStatus ─────────────────────────────────────────────────

    @allure.title("GET /pet/findByStatus with each valid status returns 200")
    @pytest.mark.parametrize("status", ["available", "pending", "sold"])
    def test_find_by_status_valid_status(self, api, status):
        """Replaces @DataProvider in TestNG: runs 3 times, one per status."""
        response = api.get("/pet/findByStatus", params={"status": status})

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())
        # Body is an array — check it's not a 4xx

    @allure.title("GET /pet/findByStatus with an invalid status returns 200 and an empty list on the public PetStore")
    @allure.description("Documents actual behavior; a real API should return 400.")
    def test_find_by_status_invalid_status(self, api):
        response = api.get("/pet/findByStatus", params={"status": "definitely_not_valid"})

        # PetStore returns 200 with empty array for invalid status
        # A production API should return 400
        (ResponseValidator.from_response(response)
            .status_code(200)    # ✅ actual PetStore behavior
            .within_sla())
        body = response.json()
        assert body == [], f"Expected an empty list, got: {str(body)[:200]}"  # ✅ actual PetStore behavior: body is []
