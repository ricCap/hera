"""Submits the actor examples to an Argo Workflows that supports actor templates (argoproj/argo-workflows#17931).

Run against the branch's dev stack with the fake Agent Substrate (`make start PROFILE=actors`):

    ARGO_SERVER=https://<host>:2746 pytest -m on_cluster tests/submissions/test_actors.py
"""

import importlib
import os
import time

import pytest

from hera.workflows import WorkflowsService
from hera.workflows.models import (
    Workflow as ModelWorkflow,
    WorkflowResumeRequest,
)

ARGO_SERVER = os.environ.get("ARGO_SERVER", "https://localhost:2746")
NAMESPACE = "argo"
TIMEOUT_SECONDS = 300

EXAMPLES = [
    "actor_agentic_step",
    "actor_human_approval",
    "actor_parallel_attempts",
    "actor_warm_environment",
    "actor_untrusted_code",
    "actor_script",
]


def _run(service: WorkflowsService, name: str) -> ModelWorkflow:
    """Waits for the workflow to complete, resuming it whenever it waits at a suspend step."""
    deadline = time.time() + TIMEOUT_SECONDS
    while time.time() < deadline:
        wf = service.get_workflow(name, namespace=NAMESPACE)
        if wf.status and wf.status.phase in ("Succeeded", "Failed", "Error"):
            return wf
        nodes = (wf.status.nodes or {}).values() if wf.status else []
        if any(n.type == "Suspend" and n.phase == "Running" for n in nodes):
            service.resume_workflow(name, WorkflowResumeRequest(), namespace=NAMESPACE)
        time.sleep(2)
    raise TimeoutError(f"workflow {name} did not complete in {TIMEOUT_SECONDS}s")


@pytest.mark.on_cluster
@pytest.mark.parametrize("example", EXAMPLES)
def test_actor_example(example):
    service = WorkflowsService(host=ARGO_SERVER, namespace=NAMESPACE, verify_ssl=False)
    workflow = importlib.import_module(f"examples.workflows.actors.{example}").w
    workflow.namespace = NAMESPACE
    workflow.workflows_service = service

    created = workflow.create()
    assert created.metadata.name
    wf = _run(service, created.metadata.name)

    messages = {n.display_name: (n.phase, n.message) for n in (wf.status.nodes or {}).values()}
    assert wf.status.phase == "Succeeded", f"{wf.status.phase}: {wf.status.message}; nodes: {messages}"
    actor_nodes = [n for n in wf.status.nodes.values() if n.type == "Actor"]
    assert actor_nodes, "the actor templates ran as Actor nodes"
    assert all(n.actor_task and n.actor_task.actor_name for n in actor_nodes), "each Actor node ran in an actor"
