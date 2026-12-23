import pytest

from app.config import validate_db_schema


def test_validate_db_schema_accepts_empty_and_snake_case():
    assert validate_db_schema("") == ""
    assert validate_db_schema(" kingdom ") == "kingdom"
    assert validate_db_schema("kingdom_survivors2") == "kingdom_survivors2"


@pytest.mark.parametrize(
    "schema",
    ["Kingdom", "kingdom-survivors", "kingdom;drop", "1kingdom", "kingdom public"],
)
def test_validate_db_schema_rejects_unsafe_names(schema):
    with pytest.raises(ValueError):
        validate_db_schema(schema)
