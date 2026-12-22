# Actor Parallel Attempts



An agent studies a codebase once, then forks into copies that each try a different fix; the original reviews them.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.


=== "Hera"

    ```python linenums="1"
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
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-parallel-attempts-
    spec:
      entrypoint: main
      templates:
      - name: study
        actor:
          image: alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
          key: repo
          command:
          - sh
          - -c
          - mkdir -p /work && echo 'notes on the failing test' > /work/notes
      - name: attempt
        actor:
          forkFrom: repo
          command:
          - sh
          - -c
          - 'printf ''{"approach": "%s", "used": "%s"}'' ''{{inputs.parameters.approach}}''
            "$(cat /work/notes)"'
        inputs:
          parameters:
          - name: approach
      - name: review
        actor:
          key: repo
          command:
          - sh
          - -c
          - 'echo ''Results: {{inputs.parameters.attempts}}'''
        inputs:
          parameters:
          - name: attempts
      - name: main
        dag:
          tasks:
          - name: study
            template: study
          - name: attempt
            depends: study
            template: attempt
            withItems:
            - smallest-diff
            - fastest
            - most-readable
            arguments:
              parameters:
              - name: approach
                value: '{{item}}'
          - name: review
            depends: attempt
            template: review
            arguments:
              parameters:
              - name: attempts
                value: '{{tasks.attempt.outputs.result}}'
    ```

