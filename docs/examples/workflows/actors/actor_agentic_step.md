# Actor Agentic Step



An agent checks a nightly data load for anomalies in a sandboxed actor of its own.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.


=== "Hera"

    ```python linenums="1"
    from hera.workflows import Actor, Artifact, Container, Steps, Workflow

    ALPINE = "alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf"

    with Workflow(generate_name="actor-agentic-step-", entrypoint="main") as w:
        load = Container(
            name="load",
            image=ALPINE,
            command=["sh", "-c", "printf 'day,sales\\nmon,100\\ntue,9000\\n' > /tmp/sales.csv"],
            outputs=[Artifact(name="sales", path="/tmp/sales.csv")],
        )
        # No key: the step gets its own actor, deleted when the step ends.
        check = Actor(
            name="check",
            image=ALPINE,
            command=["sh", "-c", "echo 'Flag anomalies in /data/sales.csv:'; cat /data/sales.csv"],
            inputs=[Artifact(name="sales", path="/data/sales.csv")],
        )
        with Steps(name="main"):
            loaded = load()
            check(arguments=[loaded.get_artifact("sales")])
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-agentic-step-
    spec:
      entrypoint: main
      templates:
      - name: load
        container:
          image: alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
          command:
          - sh
          - -c
          - printf 'day,sales\nmon,100\ntue,9000\n' > /tmp/sales.csv
        outputs:
          artifacts:
          - name: sales
            path: /tmp/sales.csv
      - name: check
        actor:
          image: alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
          command:
          - sh
          - -c
          - echo 'Flag anomalies in /data/sales.csv:'; cat /data/sales.csv
        inputs:
          artifacts:
          - name: sales
            path: /data/sales.csv
      - name: main
        steps:
        - - name: load
            template: load
        - - name: check
            template: check
            arguments:
              artifacts:
              - name: sales
                from: '{{steps.load.outputs.artifacts.sales}}'
    ```

