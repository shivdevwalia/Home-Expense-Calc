import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import app


def test_production_rejects_insecure_development_defaults():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production")


@pytest.mark.parametrize(
    "values", [{"environment": "prodution"}, {"ai_timeout_seconds": 0}, {"ai_timeout_seconds": 121}]
)
def test_mistyped_environment_and_unbounded_workflow_timeouts_are_rejected(values):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def test_postgres_only_and_secret_representation():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="sqlite:///not-supported")
    config = Settings(_env_file=None, openai_api_key="test-key-not-real")
    assert "test-key-not-real" not in repr(config)


def test_oversize_json_is_rejected_before_parsing():
    with TestClient(app) as client:
        result = client.post(
            "/api/auth/login",
            headers={"origin": "http://localhost:3000", "content-type": "application/json"},
            content="x" * (3 * 1024 * 1024 + 1),
        )
        assert result.status_code == 413
