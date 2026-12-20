import pytest
from shared.assertions.response_validator import ResponseValidator
from shared.http.api_client import ApiClient
from shared.dataprovider.test_data_factory import TestDataFactory


@pytest.fixture(scope="session")
def api():
    """
    Session-scoped HTTP client.
    Created ONCE for the entire test run — replaces @BeforeClass ApiClient setup.
    Torn down automatically after all tests finish.
    """
    client = ApiClient()
    yield client          # ← everything after yield is teardown (@AfterClass)
    client.close()


def _cleanup(api, paths):
    """Best-effort delete of every path, ignoring failures. Cleanup must never fail the run."""
    for path in paths:
        try:
            api.delete(path)
        except Exception:
            pass


# ── Per-test cleanup lists (replace @AfterMethod cleanup in the Java tests) ──
# A test appends what it created; teardown deletes it. A test that deletes a
# record itself removes it from the list, so teardown has nothing left to do.

@pytest.fixture
def created_pet_ids(api):
    ids: list[int] = []
    yield ids
    _cleanup(api, [f"/pet/{i}" for i in ids])


@pytest.fixture
def created_order_ids(api):
    ids: list[int] = []
    yield ids
    _cleanup(api, [f"/store/order/{i}" for i in ids])


@pytest.fixture
def created_usernames(api):
    names: list[str] = []
    yield names
    _cleanup(api, [f"/user/{n}" for n in names])


# ── Setup helpers (factory fixtures; mirror the private helpers in the Java tests) ──

@pytest.fixture
def create_pet(api, created_pet_ids):
    """POSTs a new pet, asserts 200, records its id for cleanup, and returns the id. Mirrors PetTests.createPet()."""
    def _create(name: str = "Buddy", status: str = "available") -> int:
        response = api.post("/pet", json=TestDataFactory.pet_payload(name, status))
        (ResponseValidator.from_response(response)
            .status_code(200)
            .has_field("id"))
        pet_id = response.json()["id"]
        created_pet_ids.append(pet_id)
        return pet_id
    return _create


@pytest.fixture
def place_order(api, created_order_ids):
    """POSTs a new order, asserts 200 and status "placed", records its id for cleanup, and returns it.
    Mirrors StoreTests.placeOrder()."""
    def _place() -> int:
        payload = TestDataFactory.random_order_payload(pet_id=TestDataFactory.random_id())
        response = api.post("/store/order", json=payload)
        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .has_field("id")
            .field_equals("status", "placed"))
        order_id = response.json()["id"]
        created_order_ids.append(order_id)
        return order_id
    return _place


@pytest.fixture
def create_user_record(api, created_usernames):
    """POSTs a new user, asserts 200, records its username for cleanup, and returns the payload sent.
    Mirrors UserTests.createUserRecord()."""
    def _create() -> dict:
        payload = TestDataFactory.user_payload()
        response = api.post("/user", json=payload)
        # Recorded before the checks, so a user the server did create is still deleted if a check fails
        created_usernames.append(payload["username"])
        (ResponseValidator.from_response(response)
            .status_code(200)
            .within_sla()
            .has_field("message"))
        return payload
    return _create


@pytest.fixture
def create_user(create_user_record):
    """POSTs a new user, asserts 200, records its username for cleanup, and returns it. Mirrors UserTests.createUser()."""
    def _create() -> str:
        return create_user_record()["username"]
    return _create
