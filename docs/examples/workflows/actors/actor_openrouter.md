# Actor Openrouter



An agent calls OpenRouter from an actor without the API key ever entering it.

The workflow controller's ConfigMap holds the key's egress rule (admin):

    actors:
      substrate:
        egress:
        - host: openrouter.ai
          credential:
            prefix: "Bearer "
            secretKeyRef: {name: openrouter, key: api-key}

Agent Substrate's egress gateway replaces the `Authorization` header of each request to openrouter.ai with the key
from the Secret, so the code sends a placeholder. A request without the header goes out without a key.

Agent Substrate needs its Kubernetes Secrets credential provider, and a policy that lets the namespace use the Secret:
see "Egress credentials" in the Argo Workflows branch's docs/configure-actor-templates.md.

Prototype: actor templates need argoproj/argo-workflows#17931 and a real Agent Substrate.


=== "Hera"

    ```python linenums="1"
    from hera.workflows import Steps, Workflow, actor

    PYTHON = "python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d"


    @actor(key="agent", image=PYTHON)
    def check_key():
        import json
        import os
        import urllib.request

        # The key is not in the actor: only the gateway has it.
        assert not any("sk-or-" in v for v in os.environ.values())
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/key",
            headers={"Authorization": "Bearer placeholder", "User-Agent": "hera-actor-prototype"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(json.dumps({"status": resp.status, "key_accepted": "data" in json.load(resp)}))


    @actor(key="agent")
    def ask(model: str, prompt: str):
        import json
        import urllib.request

        body = {"model": model, "max_tokens": 1000, "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={
                "Authorization": "Bearer placeholder",
                "Content-Type": "application/json",
                "User-Agent": "hera-actor-prototype",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            print(json.load(resp)["choices"][0]["message"]["content"])


    with Workflow(
        generate_name="actor-openrouter-",
        entrypoint="main",
        arguments={"model": "nvidia/nemotron-3.5-super-vl:free", "prompt": "Reply with one word: ready"},
    ) as w:
        with Steps(name="main"):
            check_key()
            ask(arguments={"model": "{{workflow.parameters.model}}", "prompt": "{{workflow.parameters.prompt}}"})
    ```

=== "YAML"

    ```yaml linenums="1"
    apiVersion: argoproj.io/v1alpha1
    kind: Workflow
    metadata:
      generateName: actor-openrouter-
    spec:
      entrypoint: main
      templates:
      - name: main
        steps:
        - - name: check-key
            template: check-key
        - - name: ask
            template: ask
            arguments:
              parameters:
              - name: model
                value: '{{workflow.parameters.model}}'
              - name: prompt
                value: '{{workflow.parameters.prompt}}'
      - name: check-key
        actor:
          image: python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d
          key: agent
          source: |-
            import os
            import sys
            sys.path.append(os.getcwd())
            import json
            import os
            import urllib.request
            assert not any(('sk-or-' in v for v in os.environ.values()))
            req = urllib.request.Request('https://openrouter.ai/api/v1/key', headers={'Authorization': 'Bearer placeholder', 'User-Agent': 'hera-actor-prototype'})
            with urllib.request.urlopen(req, timeout=30) as resp:
                print(json.dumps({'status': resp.status, 'key_accepted': 'data' in json.load(resp)}))
          command:
          - python
      - name: ask
        actor:
          key: agent
          source: |-
            import os
            import sys
            sys.path.append(os.getcwd())
            import json
            try: model = json.loads(r'''{{inputs.parameters.model}}''')
            except: model = r'''{{inputs.parameters.model}}'''
            try: prompt = json.loads(r'''{{inputs.parameters.prompt}}''')
            except: prompt = r'''{{inputs.parameters.prompt}}'''

            import json
            import urllib.request
            body = {'model': model, 'max_tokens': 1000, 'messages': [{'role': 'user', 'content': prompt}]}
            req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', data=json.dumps(body).encode(), headers={'Authorization': 'Bearer placeholder', 'Content-Type': 'application/json', 'User-Agent': 'hera-actor-prototype'})
            with urllib.request.urlopen(req, timeout=60) as resp:
                print(json.load(resp)['choices'][0]['message']['content'])
          command:
          - python
        inputs:
          parameters:
          - name: model
          - name: prompt
      arguments:
        parameters:
        - name: model
          value: nvidia/nemotron-3.5-super-vl:free
        - name: prompt
          value: 'Reply with one word: ready'
    ```

