# Actor Warm Environment



A CI pipeline sets up its environment once, then forks it for each test suite.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.


=== "Hera"

    ```python linenums="1"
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
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-warm-environment-
    spec:
      entrypoint: main
      templates:
      - name: warm
        actor:
          image: alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
          key: toolchain
          command:
          - sh
          - -c
          - mkdir -p /work/api /work/storage && echo built > /work/build.log
      - name: test
        actor:
          forkFrom: toolchain
          command:
          - sh
          - -c
          - cat /work/build.log && echo testing {{inputs.parameters.packages}}
        inputs:
          parameters:
          - name: packages
      - name: main
        dag:
          tasks:
          - name: warm
            template: warm
          - name: test-api
            depends: warm
            template: test
            arguments:
              parameters:
              - name: packages
                value: ./api/...
          - name: test-storage
            depends: warm
            template: test
            arguments:
              parameters:
              - name: packages
                value: ./storage/...
    ```

