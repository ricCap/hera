"""An agent studies a codebase once, then forks into copies that each try a different fix; the original reviews them.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.
"""

from hera.workflows import DAG, Actor, Parameter, Workflow

ALPINE = "alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf"

with Workflow(generate_name="actor-parallel-attempts-", entrypoint="main") as w:
    study = Actor(
        name="study",
        key="repo",
        image=ALPINE,
        command=["sh", "-c", "mkdir -p /work && echo 'notes on the failing test' > /work/notes"],
    )
    # Each call starts in its own copy of the "repo" actor.
    attempt = Actor(
        name="attempt",
        fork_from="repo",
        inputs=[Parameter(name="approach")],
        # Results of a loop are aggregated as JSON, so each attempt prints a JSON object.
        command=[
            "sh",
            "-c",
            'printf \'{"approach": "%s", "used": "%s"}\' \'{{inputs.parameters.approach}}\' "$(cat /work/notes)"',
        ],
    )
    # Back in the original actor, which the attempts did not change.
    review = Actor(
        name="review",
        key="repo",
        inputs=[Parameter(name="attempts")],
        command=["sh", "-c", "echo 'Results: {{inputs.parameters.attempts}}'"],
    )
    with DAG(name="main"):
        s = study()
        a = attempt(
            arguments={"approach": "{{item}}"},
            with_items=["smallest-diff", "fastest", "most-readable"],
        )
        r = review(arguments={"attempts": a.result})
        s >> a >> r
