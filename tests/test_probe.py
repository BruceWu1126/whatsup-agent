import json

import pytest

from whatsup.probe import ASPECTS, TOOL_SCHEMA, system_probe


@pytest.mark.parametrize("aspect", ASPECTS)
def test_every_aspect_returns_json_serialisable_dict(aspect):
    result = system_probe(aspect)
    assert result["aspect"] == aspect
    json.dumps(result)  # must be sendable to the model


def test_memory_percentages_are_in_range():
    result = system_probe("memory")
    assert 0 <= result["used_percent"] <= 100
    assert result["available_gib"] <= result["total_gib"]


def test_unknown_aspect_is_rejected():
    with pytest.raises(ValueError, match="unknown aspect"):
        system_probe("gpu")


def test_tool_schema_lists_the_same_aspects():
    enum = TOOL_SCHEMA["function"]["parameters"]["properties"]["aspect"]["enum"]
    assert enum == list(ASPECTS)
