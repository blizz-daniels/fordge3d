import pytest
from pydantic import ValidationError

from forge3d.models import Component, PrimitiveRecipe, Project


def test_project_rejects_parent_cycle() -> None:
    first = Component(id="first", name="First", parent_id="second", children_ids=["second"], primitive=PrimitiveRecipe(kind="cube"))
    second = Component(id="second", name="Second", parent_id="first", children_ids=["first"], primitive=PrimitiveRecipe(kind="cube"))
    with pytest.raises(ValidationError, match="cycle"):
        Project(name="Invalid", components={"first": first, "second": second})
