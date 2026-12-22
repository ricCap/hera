"""A CI pipeline sets up its environment once, then forks it for each test suite.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.
"""

from hera.workflows import DAG, Actor, Parameter, Workflow

ALPINE = "alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf"

with Workflow(generate_name="actor-warm-environment-", entrypoint="main") as w:
    warm = Actor(
        name="warm",
        key="toolchain",
        image=ALPINE,
        command=["sh", "-c", "mkdir -p /work/api /work/storage && echo built > /work/build.log"],
    )
    # Each call runs in its own copy of the warm environment.
    test = Actor(
        name="test",
        fork_from="toolchain",
        inputs=[Parameter(name="packages")],
        command=["sh", "-c", "cat /work/build.log && echo testing {{inputs.parameters.packages}}"],
    )
    with DAG(name="main"):
        warm() >> [
            test(name="test-api", arguments={"packages": "./api/..."}),
            test(name="test-storage", arguments={"packages": "./storage/..."}),
        ]
