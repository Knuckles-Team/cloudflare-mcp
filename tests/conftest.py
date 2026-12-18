"""Puts this directory on the import path so every test module can import edge_fixture."""

import pytest


@pytest.fixture(autouse=True)
def _sdk_approval(approval_verifier):
    """Every test serves through the SDK's real approval check, with its test verifier."""
    return approval_verifier
