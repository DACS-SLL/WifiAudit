from motor_wifi.suspicious_ap import (
    AccessPointBaseline, AccessPointObservation, evaluate_suspicious_ap,
)


def baseline(authorized=None):
    return AccessPointBaseline(
        ssid_alias="LAB-AUTORIZADO",
        authorized_bssids=frozenset(authorized or {"02:00:00:00:00:01"}),
        security_protocol="WPA3",
        cipher="CCMP",
        expected_channels=frozenset({36, 40}),
        typical_signal_percent=70,
    )


def test_positive_case_combines_unknown_radio_and_security_downgrade():
    result = evaluate_suspicious_ap(
        baseline(),
        AccessPointObservation("LAB-AUTORIZADO", "02:00:00:00:00:99", "OPEN", None, 6, 95),
        local_salt="test-only-salt-1234",
    )
    assert result.level == "suspicious"
    assert result.score >= 60
    assert "unknownRadioForAuthorizedSsid" in result.indicators
    assert "securityDowngrade" in result.indicators
    assert "02:00:00" not in str(result.to_dict())


def test_mesh_radio_is_false_positive_until_inventory_is_updated():
    candidate = AccessPointObservation(
        "LAB-AUTORIZADO", "02:00:00:00:00:02", "WPA3", "CCMP", 40, 68
    )
    before = evaluate_suspicious_ap(baseline(), candidate, local_salt="test-only-salt-1234")
    after = evaluate_suspicious_ap(
        baseline({"02:00:00:00:00:01", "02:00:00:00:00:02"}),
        candidate,
        local_salt="test-only-salt-1234",
    )
    assert before.level == "review"
    assert before.indicators == ("unknownRadioForAuthorizedSsid",)
    assert after.level == "none"
    assert after.indicators == ()


def test_different_ssid_is_not_attributed_to_the_asset():
    result = evaluate_suspicious_ap(
        baseline(),
        AccessPointObservation("OTRO-SSID", "02:00:00:00:00:99", "OPEN", None, 1, 100),
        local_salt="test-only-salt-1234",
    )
    assert result.level == "none" and result.score == 0


def test_signal_change_alone_does_not_claim_spoofing():
    result = evaluate_suspicious_ap(
        baseline(),
        AccessPointObservation("LAB-AUTORIZADO", "02:00:00:00:00:01", "WPA3", "CCMP", 36, 20),
        local_salt="test-only-salt-1234",
    )
    assert result.level == "none"
    assert result.indicators == ("abruptSignalChange",)
    assert any("suplantación" in item for item in result.limitations)


def test_invalid_identifiers_and_ranges_are_rejected_before_scoring():
    import pytest

    with pytest.raises(ValueError):
        AccessPointObservation("LAB", "not-a-bssid", "WPA3", "CCMP", 36, 70)
    with pytest.raises(ValueError):
        AccessPointObservation("LAB", "02:00:00:00:00:01", "WPA3", "CCMP", 999, 70)
    with pytest.raises(ValueError):
        AccessPointObservation("LAB", "02:00:00:00:00:01", "WPA3", "CCMP", 36, 101)
