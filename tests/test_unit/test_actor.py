import pytest

from hera.workflows import Actor, ActorScript, Env, Resources, Steps, Workflow, actor
from hera.workflows.models import ActorGC, WorkflowStatus

IMAGE = "alpine@sha256:abc"


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({}, "needs `image`, `key` or `fork_from`"),
        ({"image": IMAGE, "fork_from": "k"}, "cannot set both `image` and `fork_from`"),
        ({"key": "k", "resources": Resources(cpu_limit=1)}, "`resources` only with `image`"),
        ({"key": "k", "env_from": []}, "cannot set `env_from`"),
    ],
)
def test_actor_refuses_invalid_fields(kwargs, message):
    with pytest.raises(ValueError, match=message):
        Actor(name="a", command=["sh"], **kwargs)


def test_actor_builds_actor_template():
    t = Actor(
        name="a",
        key="k",
        image=IMAGE,
        resources=Resources(cpu_limit=1, memory_limit="1Gi"),
        command=["sh"],
        args=["-c", "true"],
        working_dir="/work",
        source="echo hi",
        env=[Env(name="MODE", value="fast")],
    )._build_template()

    assert t.script is None and t.container is None
    assert t.actor is not None
    assert t.actor.key == "k"
    assert t.actor.image == IMAGE
    assert t.actor.command == ["sh"]
    assert t.actor.args == ["-c", "true"]
    assert t.actor.working_dir == "/work"
    assert t.actor.source == "echo hi"
    assert t.actor.env is not None and t.actor.env[0].value == "fast"
    assert t.actor.resources is not None and t.actor.resources.limits is not None
    assert t.actor.resources.limits["memory"].root == "1Gi"


def test_actor_passes_pod_fields_through_for_the_controller_to_refuse():
    t = Actor(name="a", key="k", command=["sh"], node_selector={"a": "b"})._build_template()

    assert t.node_selector == {"a": "b"}


def test_actor_script_keeps_image_unset_and_runs_the_function_source():
    @actor(key="session")
    def implement():
        print("hi")

    with Workflow(name="w", entrypoint="main") as w:
        with Steps(name="main"):
            implement()

    t = next(t for t in w.build().spec.templates if t.name == "implement")
    assert t.actor is not None
    assert t.actor.image is None
    assert t.actor.key == "session"
    assert t.actor.command == ["python"]
    assert t.actor.source is not None and 'print("hi")' in t.actor.source.replace("'", '"')


def test_actor_script_infers_inputs_from_the_function():
    @actor(key="session", image=IMAGE)
    def plan(task: str):
        print(task)

    with Workflow(name="w", entrypoint="main") as w:
        with Steps(name="main"):
            plan(arguments={"task": "x"})

    t = next(t for t in w.build().spec.templates if t.name == "plan")
    assert t.inputs is not None and t.inputs.parameters is not None
    assert [p.name for p in t.inputs.parameters] == ["task"]


@pytest.mark.parametrize("field,value", [("volume_mounts", []), ("image_pull_policy", "Always"), ("tty", True)])
def test_actor_script_refuses_pod_only_fields(field, value):
    with pytest.raises(ValueError, match=f"cannot set `{field}`"):
        ActorScript(name="a", key="k", source="print(1)", **{field: value})


def test_actor_script_refuses_the_runner_constructor():
    with pytest.raises(ValueError, match="only the inline constructor"):
        ActorScript(name="a", key="k", source="print(1)", constructor="runner")


def test_workflow_sets_actor_gc():
    w = Workflow(name="w", actor_gc=ActorGC(strategy="Retain")).build()

    assert w.spec.actor_gc is not None and w.spec.actor_gc.strategy == "Retain"


@pytest.mark.parametrize(
    "actor_status",
    [
        {"name": "a", "state": "Running", "key": "session"},
        {"name": "a", "state": "Suspended", "checkpoint": {"nodeID": "n", "generation": 2}},
        {"name": "a", "state": "Running", "checkpoint": {"nodeID": "n"}},
    ],
)
def test_workflow_status_reads_actors(actor_status):
    status = WorkflowStatus.model_validate({"actors": [actor_status]})
    assert status.model_dump(exclude_none=True, by_alias=True) == {"actors": [actor_status]}
