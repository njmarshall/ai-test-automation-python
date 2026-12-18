import re

from faker import Faker

_fake = Faker()


class TestDataFactory:
    """
    Random test data factory — replaces TestDataFactory.java.
    Uses python-faker, same concept as Java Faker.
    """

    @staticmethod
    def random_id() -> int:
        """Random id in 1..999,999, same range as TestDataFactory.randomId() in Java."""
        return _fake.random_int(min=1, max=999_999)

    @staticmethod
    def non_existent_id() -> int:
        """Fixed id assumed not to exist. Same value as TestDataFactory.nonExistentId() in Java."""
        return 999_999_999

    @staticmethod
    def random_pet_payload(status: str = "available") -> dict:
        return {
            "id": _fake.random_int(min=10000, max=99999),
            "name": _fake.first_name(),
            "status": status,
            "photoUrls": [_fake.image_url()],
            "tags": [{"id": 1, "name": _fake.word()}],
            "category": {"id": 1, "name": _fake.word()},
        }

    @staticmethod
    def pet_payload(name: str, status: str) -> dict:
        """Pet payload with a fixed name and status. Mirrors PetTestDataFactory.petPayload()."""
        payload = TestDataFactory.random_pet_payload(status=status)
        payload["name"] = name
        return payload

    @staticmethod
    def random_order_payload(pet_id: int) -> dict:
        return {
            "id": _fake.random_int(min=1, max=9999),
            "petId": pet_id,
            "quantity": _fake.random_int(min=1, max=5),
            "shipDate": "2025-06-01T00:00:00.000Z",
            "status": "placed",
            "complete": False,
        }

    @staticmethod
    def user_payload() -> dict:
        """
        User payload for POST /user. Mirrors PetTestDataFactory.userPayload().
        Java builds the username from first + last name only. Here a random number
        is added, because the public PetStore is shared: a plain "janesmith" can
        already exist, and deleting it in teardown would remove someone else's user.
        """
        first = _fake.first_name()
        last = _fake.last_name()
        return {
            "id": TestDataFactory.random_id(),
            # Letters and digits only: the username goes into the URL path
            "username": re.sub(r"[^a-z0-9]", "", f"{first}{last}{_fake.random_int(min=100000, max=999999)}".lower()),
            "firstName": first,
            "lastName": last,
            "email": _fake.email(),
            "password": _fake.password(length=12),
            "phone": _fake.phone_number(),
            "userStatus": 1,
        }
