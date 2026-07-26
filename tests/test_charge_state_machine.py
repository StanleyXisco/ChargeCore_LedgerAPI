import pytest
from app.models.charge import ChargeStatus, IllegalChargeTransition


def test_pending_to_succeeded_is_legal(make_charge):
    charge = make_charge(status=ChargeStatus.pending)

    charge.transition_to(ChargeStatus.succeeded)

    assert charge.status == ChargeStatus.succeeded


def test_failed_to_refunded_is_illegal(make_charge):
    charge = make_charge(status=ChargeStatus.failed)

    with pytest.raises(IllegalChargeTransition):
        charge.transition_to(ChargeStatus.refunded)