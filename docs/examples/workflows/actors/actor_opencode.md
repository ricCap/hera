# Actor Opencode



A coding agent (opencode) plans a fix, waits for approval, then applies it, in one actor, through OpenRouter.

The actor keeps the repository and opencode's session between the steps, so `implement` continues the conversation
`plan` started (`opencode run --continue`), and it uses no compute while the workflow waits at `approve`.

The OpenRouter key never enters the actor: the workflow controller's ConfigMap has an egress rule (admin) for
openrouter.ai that puts the key from a Secret in the `Authorization` header, so opencode gets a placeholder key.

Prototype: actor templates need pipekit/argo-workflows#42 and a real Agent Substrate. The image has opencode 2.5.1
installed (`npm install -g @opencode/cli@2.5.1` on node:22-bookworm-slim, with git and python3).


=== "Hera"

    ```python linenums="1"
    from hera.workflows import Actor, Env, Steps, Suspend, Workflow

    OPENCODE = "localhost:5000/opencode-agent@sha256:19cf6bc0536c1c5fd7ebc6116b65244ea5451962b817d1464664e30f048a9fe9"

    # Literal values only: the gateway replaces the placeholder key on its way to openrouter.ai.
    ENV = [Env(name="OPENROUTER_API_KEY", value="placeholder"), Env(name="HOME", value="/root")]
    OPENCODE_RUN = "opencode run --standalone --auto -m openrouter/{{workflow.parameters.model}}"

    with Workflow(
        generate_name="actor-opencode-",
        entrypoint="main",
        arguments={"model": "nvidia/nemotron-3.5-super-vl:free"},
    ) as w:
        plan = Actor(
            name="plan",
            key="coder",
            image=OPENCODE,
            env=ENV,
            timeout="20m",
            command=["sh", "-c"],
            args=[
                "set -e; mkdir -p /work && cd /work && git init -q\n"
                "cat > calc.py <<'EOF'\n"
                "def average(xs):\n"
                "    return sum(xs) / len(xs) + 1\n"
                "EOF\n"
                "cat > test_calc.py <<'EOF'\n"
                "import unittest\n"
                "from calc import average\n"
                "class T(unittest.TestCase):\n"
                "    def test_average(self):\n"
                "        self.assertEqual(average([2, 4]), 3)\n"
                "EOF\n"
                f"{OPENCODE_RUN} 'The test in test_calc.py fails. Find the cause and describe the fix in two sentences. "
                "Do not edit any file yet.'"
            ],
        )
        # The actor is suspended while a person reads the plan: no compute.
        approve = Suspend(name="approve")
        implement = Actor(
            name="implement",
            key="coder",
            env=ENV,
            timeout="20m",
            command=["sh", "-c"],
            args=[
                "set -e; cd /work\n"
                f"{OPENCODE_RUN} --continue 'Approved. Apply the fix you described, then run python3 -m unittest.'\n"
                "echo '--- after the agent ---'; cat calc.py; python3 -m unittest"
            ],
        )
        with Steps(name="main"):
            plan()
            approve()
            implement()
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
      - name: plan
        timeout: 20m
        actor:
          image: localhost:5000/opencode-agent@sha256:19cf6bc0536c1c5fd7ebc6116b65244ea5451962b817d1464664e30f048a9fe9
          key: coder
          args:
          - |-
            set -e; mkdir -p /work && cd /work && git init -q
            cat > calc.py <<'EOF'
            def average(xs):
                return sum(xs) / len(xs) + 1
            EOF
            cat > test_calc.py <<'EOF'
            import unittest
            from calc import average
            class T(unittest.TestCase):
                def test_average(self):
                    self.assertEqual(average([2, 4]), 3)
            EOF
            opencode run --standalone --auto -m openrouter/{{workflow.parameters.model}} 'The test in test_calc.py fails. Find the cause and describe the fix in two sentences. Do not edit any file yet.'
          command:
          - sh
          - -c
          env:
          - name: OPENROUTER_API_KEY
            value: placeholder
          - name: HOME
            value: /root
      - name: approve
        suspend: {}
      - name: implement
        timeout: 20m
        actor:
          key: coder
          args:
          - |-
            set -e; cd /work
            opencode run --standalone --auto -m openrouter/{{workflow.parameters.model}} --continue 'Approved. Apply the fix you described, then run python3 -m unittest.'
            echo '--- after the agent ---'; cat calc.py; python3 -m unittest
          command:
          - sh
          - -c
          env:
          - name: OPENROUTER_API_KEY
            value: placeholder
          - name: HOME
            value: /root
      - name: main
        steps:
        - - name: plan
            template: plan
        - - name: approve
            template: approve
        - - name: implement
            template: implement
      arguments:
        parameters:
        - name: model
          value: nvidia/nemotron-3.5-super-vl:free
    ```

