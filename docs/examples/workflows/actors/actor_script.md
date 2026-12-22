# Actor Script



Python functions run in one actor with the `actor` decorator: the second step finds the file the first wrote.

Prototype: actor templates need argoproj/argo-workflows#17931 and Agent Substrate.


=== "Hera"

    ```python linenums="1"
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
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-script-
    spec:
      entrypoint: main
      templates:
      - name: approve
        suspend: {}
      - name: main
        steps:
        - - name: plan
            template: plan
            arguments:
              parameters:
              - name: task
                value: '{{workflow.parameters.task}}'
        - - name: approve
            template: approve
        - - name: implement
            template: implement
      - name: plan
        actor:
          image: python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d
          key: session
          source: |-
            import os
            import sys
            sys.path.append(os.getcwd())
            import json
            try: task = json.loads(r'''{{inputs.parameters.task}}''')
            except: task = r'''{{inputs.parameters.task}}'''

            import os
            os.makedirs('/work', exist_ok=True)
            with open('/work/plan.md', 'w') as f:
                f.write(f'plan for: {task}')
            print(open('/work/plan.md').read())
          command:
          - python
        inputs:
          parameters:
          - name: task
      - name: implement
        actor:
          key: session
          source: |-
            import os
            import sys
            sys.path.append(os.getcwd())
            print('implementing', open('/work/plan.md').read())
          command:
          - python
      arguments:
        parameters:
        - name: task
          value: add a health check endpoint
    ```

