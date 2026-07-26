# tests/conftest.py
import os
import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import uuid

from app.models.charge import Charge, ChargeStatus
from app.models.refund import Refund, RefundStatus

load_dotenv()

TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]


@pytest.fixture
def db_session():
    engine = create_engine(TEST_DATABASE_URL)
    connection = engine.connect()
    outer_transaction = connection.begin()  # the outer transaction

    SessionForTest = sessionmaker(bind=connection)
    session = SessionForTest()

    yield session  # test runs here, using this session

    session.close()
    outer_transaction.rollback()  # undoes everything, even inner commits
    connection.close()

@pytest.fixture
def make_charge(db_session):
    def _make_charge(**overrides):
        defaults = dict(
            merchant_id=uuid.uuid4(),
            amount=5000,  # $50.00, in cents
            currency="usd",
            status=ChargeStatus.pending,
            idempotency_key=f"test-key-{uuid.uuid4()}",
            idempotency_request_hash="test-hash",
        )
        defaults.update(overrides)
        charge = Charge(**defaults)
        db_session.add(charge)
        db_session.commit()
        return charge

    return _make_charge

@pytest.fixture
def make_refund(db_session):
    def _make_refund(charge, **overrides):
        defaults = dict(
            charge_id=charge.id,
            amount=1000,
            status=RefundStatus.succeeded,
            idempotency_key=f"test-refund-key-{uuid.uuid4()}",
            idempotency_request_hash="test-hash",
            charge_status_before=charge.status,
            charge_status_after=charge.status,
        )
        defaults.update(overrides)
        refund = Refund(**defaults)
        db_session.add(refund)
        db_session.commit()
        return refund

    return _make_refund