import pytest

from forge3d.agents.schemas import AgentCommand, AgentPlan
from forge3d.agents.service import CommandService
from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import CreateProjectRequest


def test_local_sword_plan_creates_independent_components_transactionally(tmp_path) -> None:
    store = ProjectStore(tmp_path)
    project = store.create(CreateProjectRequest(name="Agent sword"))
    service = CommandService(store)
    result = service.run_plan(project.id, service.plan_prompt("Build a fantasy sword"))
    components = result["project"].components
    assert len(components) == 4
    assert {component.semantic_type for component in components.values()} == {
        "weapon.sword.blade",
        "weapon.sword.guard",
        "weapon.sword.grip",
        "weapon.sword.pommel",
    }


def test_failed_agent_plan_rolls_back_all_prior_commands(tmp_path) -> None:
    store = ProjectStore(tmp_path)
    project = store.create(CreateProjectRequest())
    service = CommandService(store)
    bad_plan = AgentPlan(
        summary="Intentional invalid plan",
        commands=[
            AgentCommand(name="create_primitive", arguments={"name": "Temporary", "primitive": {"kind": "cube"}}),
            AgentCommand(name="update_transform", arguments={"component_id": "missing", "position": [1, 2, 3]}),
        ],
    )
    with pytest.raises(ForgeError, match="rolled back") as error:
        service.run_plan(project.id, bad_plan)
    assert error.value.code == "AGENT_RUN_FAILED"
    assert store.get(project.id).components == {}
