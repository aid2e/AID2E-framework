# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

import pytest


# FIXME this is unused. Probably should
# remove this file
@pytest.fixture
def sample_integration_fixture():
    """Example fixture for integration tests."""
    # Setup code here
    yield "integration_test_data"
    # Teardown code here
