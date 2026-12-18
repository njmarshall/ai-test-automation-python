"""
test_test_data_factory.py
-------------------------
Unit tests for shared.dataprovider.TestDataFactory, the payload builders the
PetStore suite uses. No network.

The PetStore tests call these builders against the live public API, which the
coverage gate does not run. These tests pin what the PetStore tests rely on:
id ranges that match the Java factory, and usernames that are safe in a URL path.
"""

from __future__ import annotations

import re

import pytest

from shared.dataprovider.test_data_factory import TestDataFactory

pytestmark = pytest.mark.unit


def test_random_id_is_in_the_java_range():
    # Same range as TestDataFactory.randomId() in the Java repo
    for _ in range(200):
        assert 1 <= TestDataFactory.random_id() <= 999_999


def test_non_existent_id_matches_java_and_is_outside_random_range():
    assert TestDataFactory.non_existent_id() == 999_999_999
    assert TestDataFactory.non_existent_id() > 999_999


def test_pet_payload_uses_the_given_name_and_status():
    payload = TestDataFactory.pet_payload("Buddy", "pending")

    assert payload["name"] == "Buddy"
    assert payload["status"] == "pending"
    for field in ("id", "photoUrls", "tags", "category"):
        assert field in payload


def test_user_payload_has_every_field_post_user_needs():
    payload = TestDataFactory.user_payload()

    assert set(payload) == {
        "id", "username", "firstName", "lastName",
        "email", "password", "phone", "userStatus",
    }
    assert payload["userStatus"] == 1
    assert 1 <= payload["id"] <= 999_999


def test_user_payload_username_is_url_safe_and_ends_with_a_random_number():
    # The username goes into the URL path (GET/PUT/DELETE /user/{username}), and the
    # random suffix keeps teardown from deleting another user on the shared PetStore.
    for _ in range(200):
        username = TestDataFactory.user_payload()["username"]
        assert re.fullmatch(r"[a-z0-9]*\d{6}", username), username


def test_user_payload_usernames_differ_between_calls():
    names = {TestDataFactory.user_payload()["username"] for _ in range(50)}
    assert len(names) == 50
