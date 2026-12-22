"""Python functions run in one actor with the `actor` decorator: the second step finds the file the first wrote.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.
"""

from hera.workflows import Steps, Suspend, Workflow, actor

PYTHON = "python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d"


@actor(key="session", image=PYTHON)
def plan(task: str):
    import os

    os.makedirs("/work", exist_ok=True)
    with open("/work/plan.md", "w") as f:
        f.write(f"plan for: {task}")
    print(open("/work/plan.md").read())


@actor(key="session")
def implement():
    print("implementing", open("/work/plan.md").read())


with Workflow(
    generate_name="actor-script-",
    entrypoint="main",
    arguments={"task": "add a health check endpoint"},
) as w:
    approve = Suspend(name="approve")
    with Steps(name="main"):
        plan(arguments={"task": "{{workflow.parameters.task}}"})
        approve()
        implement()
