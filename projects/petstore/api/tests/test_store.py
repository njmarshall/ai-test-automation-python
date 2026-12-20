import allure
import pytest
from shared.assertions.response_validator import ResponseValidator
from shared.dataprovider.test_data_factory import TestDataFactory


@allure.feature("PetStore")
@allure.story("Store Orders")
@pytest.mark.petstore
class TestStore:
    """
    Tests for /store endpoints: inventory and the order lifecycle.
    Mirrors StoreTests.java test for test: same names (snake_case), same assertions.
    See docs/petstore-parity.md.

    Each test cleans up the orders it places through the created_order_ids fixture.
    """

    # ── GET /store/inventory ──────────────────────────────────────────────────

    @allure.title("GET /store/inventory returns 200 with a JSON inventory map")
    @pytest.mark.smoke
    def test_get_inventory_happy_path(self, api):
        response = api.get("/store/inventory")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .content_type("application/json"))

    # ── POST /store/order ─────────────────────────────────────────────────────

    @allure.title("POST /store/order with a valid payload returns 200 and the order id")
    def test_place_order_happy_path(self, api, created_order_ids):
        payload = TestDataFactory.random_order_payload(pet_id=TestDataFactory.random_id())
        # The payload carries its own id, so it is recorded for cleanup before the checks run
        created_order_ids.append(payload["id"])

        response = api.post("/store/order", json=payload)

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .has_field("id")
            .field_equals("status", "placed"))

    @allure.title("POST /store/order with quantity=0 is accepted (2xx) by the public PetStore")
    def test_place_order_zero_quantity_is_accepted(self, api, created_order_ids):
        payload = {
            "id": TestDataFactory.random_id(),
            "petId": TestDataFactory.random_id(),
            "quantity": 0,
            "status": "placed",
            "complete": False,
        }
        # Java does not clean this order up; here it is deleted in teardown
        created_order_ids.append(payload["id"])

        response = api.post("/store/order", json=payload)

        # PetStore API accepts 0 — document actual behaviour here
        # Change to 400 if your target API enforces positive quantity
        ResponseValidator.from_response(response).is_2xx()

    # ── GET /store/order/{orderId} ────────────────────────────────────────────

    @allure.title("GET /store/order/{id} for an existing order returns 200 with order details")
    def test_get_order_found(self, api, place_order):
        created_order_id = place_order()

        response = api.get(f"/store/order/{created_order_id}")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .field_equals("id", created_order_id)
            .has_field("petId")
            .field_equals("status", "placed"))

    @allure.title("GET /store/order/{id} for an order that was just deleted returns 404")
    def test_get_order_not_found(self, api, place_order, created_order_ids):
        # A fixed "non-existent" id can be created by anyone on the public PetStore,
        # so place an order and delete it to get an id that is known to be gone.
        deleted_order_id = place_order()

        delete_response = api.delete(f"/store/order/{deleted_order_id}")
        ResponseValidator.from_response(delete_response).status_code(200)

        # Already deleted, so teardown has nothing left to clean up
        created_order_ids.remove(deleted_order_id)

        response = api.get(f"/store/order/{deleted_order_id}")

        ResponseValidator.from_response(response).status_code(404)

    # ── DELETE /store/order/{orderId} ─────────────────────────────────────────

    @allure.title("DELETE /store/order/{id} for an existing order returns 200, then GET returns 404")
    def test_delete_order_happy_path(self, api, place_order, created_order_ids):
        created_order_id = place_order()

        response = api.delete(f"/store/order/{created_order_id}")

        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla())

        # Confirm deletion
        verify = api.get(f"/store/order/{created_order_id}")
        ResponseValidator.from_response(verify).status_code(404)

        # Already deleted, so teardown has nothing left to clean up
        created_order_ids.remove(created_order_id)
