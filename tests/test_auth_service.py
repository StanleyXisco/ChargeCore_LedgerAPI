import pytest
from app.services.auth_service import (
    authenticate_api_key,
    require_permission,
    authenticate_and_authorize,
    InvalidApiKey,
    PermissionDenied,
)


def test_valid_key_authenticates_successfully(db_session, make_api_key):
    api_key, plaintext_key = make_api_key(permissions=["charge.create"])

    result = authenticate_api_key(db_session, plaintext_key)

    assert result.id == api_key.id


def test_unknown_key_raises_invalid_api_key(db_session):
    with pytest.raises(InvalidApiKey):
        authenticate_api_key(db_session, "sk_test_this_key_was_never_created")


def test_revoked_key_raises_invalid_api_key(db_session, make_api_key):
    api_key, plaintext_key = make_api_key(revoked=True)

    with pytest.raises(InvalidApiKey):
        authenticate_api_key(db_session, plaintext_key)


def test_key_with_permission_passes(db_session, make_api_key):
    api_key, _ = make_api_key(permissions=["charge.create", "refund.create"])

    require_permission(api_key, "refund.create")  # should not raise


def test_key_without_permission_raises_permission_denied(db_session, make_api_key):
    api_key, _ = make_api_key(permissions=["charge.create"])

    with pytest.raises(PermissionDenied):
        require_permission(api_key, "refund.create")


def test_authenticate_and_authorize_succeeds_when_both_checks_pass(db_session, make_api_key):
    api_key, plaintext_key = make_api_key(permissions=["refund.create"])

    result = authenticate_and_authorize(db_session, plaintext_key, "refund.create")

    assert result.id == api_key.id


def test_authenticate_and_authorize_raises_permission_denied_not_invalid_key(db_session, make_api_key):
    api_key, plaintext_key = make_api_key(permissions=["charge.create"])  # valid key, wrong permission

    with pytest.raises(PermissionDenied):
        authenticate_and_authorize(db_session, plaintext_key, "refund.create")