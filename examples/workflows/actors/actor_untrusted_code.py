"""Generated or third-party code runs in a sandboxed actor of its own, with no credentials and only allowed egress.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.
"""

from hera.workflows import Actor, Artifact, Container, Steps, Workflow

ALPINE = "alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf"

with Workflow(generate_name="actor-untrusted-code-", entrypoint="main") as w:
    generate = Container(
        name="generate",
        image=ALPINE,
        command=["sh", "-c", "echo 'echo hello from generated code' > /tmp/main.sh"],
        outputs=[Artifact(name="code", path="/tmp/main.sh")],
    )
    run_generated = Actor(
        name="run-generated",
        image=ALPINE,
        command=["sh", "/work/main.sh"],
        inputs=[Artifact(name="code", path="/work/main.sh")],
    )
    with Steps(name="main"):
        generated = generate()
        run_generated(arguments=[generated.get_artifact("code")])
