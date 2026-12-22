# Actor Opencode



A coding agent (opencode) plans a fix, waits for approval, then applies it, in one actor, through OpenRouter.

The actor keeps the repository and opencode's session between the steps, so `implement` continues the conversation
`plan` started (`opencode run --continue`), and it uses no compute while the workflow waits at `approve`.

The OpenRouter key never enters the actor: opencode calls an LLM gateway that holds it, as in `actor_openrouter`, whose
host the admin lists in `actors.substrate.egress`. The gateway must forward every path under /api/v1, not only
/chat/completions: opencode also reads the list of models, and stops if the model is not in it.

Prototype: actor templates need argoproj/argo-workflows#17931 and a real Agent Substrate. Build and push the image
yourself: `npm install -g @opencode/cli@2.5.1` on node:22-bookworm-slim, with git, ca-certificates and python3.


=== "Hera"

    ```python linenums="1"
    import json

    from hera.workflows import Env, Steps, Suspend, Workflow, actor

    # Replace with your image, pinned by digest, and your gateway.
    OPENCODE = "registry.example/opencode-agent@sha256:19cf6bc0536c1c5fd7ebc6116b65244ea5451962b817d1464664e30f048a9fe9"
    GATEWAY = "https://llm-gateway.example/api/v1"

    ENV = [
        Env(name="HOME", value="/root"),
        # opencode needs a key to turn the provider on. The gateway ignores it and uses the real one.
        Env(name="OPENROUTER_API_KEY", value="unused"),
        Env(
            name="OPENCODE_CONFIG_CONTENT",
            value=json.dumps({"provider": {"openrouter": {"options": {"baseURL": GATEWAY}}}}),
        ),
    ]


    @actor(key="coder", image=OPENCODE, command=["python3"], env=ENV, timeout="20m")
    def plan(model: str):
        import subprocess
        from pathlib import Path

        # A small repository with a failing test.
        repo = Path("/work")
        repo.mkdir(exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        (repo / "calc.py").write_text("def average(xs):\n    return sum(xs) / len(xs) + 1\n")
        (repo / "test_calc.py").write_text(
            "import unittest\n"
            "from calc import average\n"
            "class T(unittest.TestCase):\n"
            "    def test_average(self):\n"
            "        self.assertEqual(average([2, 4]), 3)\n"
        )

        prompt = (
            "The test in test_calc.py fails. Find the cause and describe the fix in two sentences. Do not edit any file."
        )
        subprocess.run(
            ["opencode", "run", "--standalone", "--auto", "-m", f"openrouter/{model}", prompt],
            cwd=repo,
            check=True,
        )


    @actor(key="coder", command=["python3"], env=ENV, timeout="20m")
    def implement(model: str):
        import subprocess

        # Same actor: the repository and opencode's session are as `plan` left them.
        prompt = "Approved. Apply the fix you described, then run python3 -m unittest."
        subprocess.run(
            ["opencode", "run", "--standalone", "--auto", "--continue", "-m", f"openrouter/{model}", prompt],
            cwd="/work",
            check=True,
        )
        print(open("/work/calc.py").read())
        subprocess.run(["python3", "-m", "unittest"], cwd="/work", check=True)


    with Workflow(
        generate_name="actor-opencode-",
        entrypoint="main",
        arguments={"model": "nvidia/nemotron-3.5-super-vl:free"},
    ) as w:
        # The actor is suspended while a person reads the plan: no compute.
        approve = Suspend(name="approve")
        with Steps(name="main"):
            plan(arguments={"model": "{{workflow.parameters.model}}"})
            approve()
            implement(arguments={"model": "{{workflow.parameters.model}}"})
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-opencode-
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
              - name: model
                value: '{{workflow.parameters.model}}'
        - - name: approve
            template: approve
        - - name: implement
            template: implement
            arguments:
              parameters:
              - name: model
                value: '{{workflow.parameters.model}}'
      - name: plan
        timeout: 20m
        actor:
          image: registry.example/opencode-agent@sha256:19cf6bc0536c1c5fd7ebc6116b65244ea5451962b817d1464664e30f048a9fe9
          key: coder
          source: |-
            import os
            import sys
            sys.path.append(os.getcwd())
            import json
            try: model = json.loads(r'''{{inputs.parameters.model}}''')
            except: model = r'''{{inputs.parameters.model}}'''

            import subprocess
            from pathlib import Path
            repo = Path('/work')
            repo.mkdir(exist_ok=True)
            subprocess.run(['git', 'init', '-q'], cwd=repo, check=True)
            (repo / 'calc.py').write_text('def average(xs):\n    return sum(xs) / len(xs) + 1\n')
            (repo / 'test_calc.py').write_text('import unittest\nfrom calc import average\nclass T(unittest.TestCase):\n    def test_average(self):\n        self.assertEqual(average([2, 4]), 3)\n')
            prompt = 'The test in test_calc.py fails. Find the cause and describe the fix in two sentences. Do not edit any file.'
            subprocess.run(['opencode', 'run', '--standalone', '--auto', '-m', f'openrouter/{model}', prompt], cwd=repo, check=True)
          command:
          - python3
          env:
          - name: HOME
            value: /root
          - name: OPENROUTER_API_KEY
            value: unused
          - name: OPENCODE_CONFIG_CONTENT
            value: '{"provider": {"openrouter": {"options": {"baseURL": "https://llm-gateway.example/api/v1"}}}}'
        inputs:
          parameters:
          - name: model
      - name: implement
        timeout: 20m
        actor:
          key: coder
          source: |-
            import os
            import sys
            sys.path.append(os.getcwd())
            import json
            try: model = json.loads(r'''{{inputs.parameters.model}}''')
            except: model = r'''{{inputs.parameters.model}}'''

            import subprocess
            prompt = 'Approved. Apply the fix you described, then run python3 -m unittest.'
            subprocess.run(['opencode', 'run', '--standalone', '--auto', '--continue', '-m', f'openrouter/{model}', prompt], cwd='/work', check=True)
            print(open('/work/calc.py').read())
            subprocess.run(['python3', '-m', 'unittest'], cwd='/work', check=True)
          command:
          - python3
          env:
          - name: HOME
            value: /root
          - name: OPENROUTER_API_KEY
            value: unused
          - name: OPENCODE_CONFIG_CONTENT
            value: '{"provider": {"openrouter": {"options": {"baseURL": "https://llm-gateway.example/api/v1"}}}}'
        inputs:
          parameters:
          - name: model
      arguments:
        parameters:
        - name: model
          value: nvidia/nemotron-3.5-super-vl:free
    ```

