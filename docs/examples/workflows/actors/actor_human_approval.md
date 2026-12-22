# Actor Human Approval



An agent proposes a fix, its actor is suspended while a person reviews it, then the same agent applies it.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.


=== "Hera"

    ```python linenums="1"
    from hera.workflows import Actor, Steps, Suspend, Workflow

    ALPINE = "alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf"

    with Workflow(generate_name="actor-human-approval-", entrypoint="main") as w:
        # With an image, the step creates the actor of key "ops", or reuses it if it exists.
        propose = Actor(
            name="propose",
            key="ops",
            image=ALPINE,
            command=["sh", "-c", "mkdir -p /work && echo 'scale the deployment to 3' > /work/fix && cat /work/fix"],
        )
        # The actor is suspended while the workflow waits: no compute.
        approve = Suspend(name="approve")
        # Same actor, same files: the diagnosis is not redone.
        apply = Actor(name="apply", key="ops", command=["sh", "-c", "echo applying: $(cat /work/fix)"])
        with Steps(name="main"):
            propose()
            approve()
            apply()
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-human-approval-
    spec:
      entrypoint: main
      templates:
      - name: propose
        actor:
          image: alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
          key: ops
          command:
          - sh
          - -c
          - mkdir -p /work && echo 'scale the deployment to 3' > /work/fix && cat /work/fix
      - name: approve
        suspend: {}
      - name: apply
        actor:
          key: ops
          command:
          - sh
          - -c
          - 'echo applying: $(cat /work/fix)'
      - name: main
        steps:
        - - name: propose
            template: propose
        - - name: approve
            template: approve
        - - name: apply
            template: apply
    ```

