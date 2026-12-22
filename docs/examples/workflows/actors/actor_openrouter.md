# Actor Openrouter



An agent calls a model on OpenRouter from an actor without the API key ever entering it.

An actor reaches only the hosts the admin lists in the workflow controller's ConfigMap, and nothing adds a credential
to its requests. So the key lives in an LLM gateway: an OpenAI-compatible proxy that the admin runs, which holds the
OpenRouter key and forwards to https://openrouter.ai/api/v1. The actor calls the gateway, without a key:

    actors:
      substrate:
        egress:
        - host: llm-gateway.example

The gateway needs a DNS name outside the cluster domain, and HTTPS on port 443. It decides who may use the key, so
don't leave it open to callers other than the actors.

Prototype: actor templates need argoproj/argo-workflows#17931 and a real Agent Substrate.


=== "Hera"

    ```python linenums="1"
    from hera.workflows import Env, Steps, Workflow, actor

    PYTHON = "python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d"

    # Replace with your gateway.
    GATEWAY = "https://llm-gateway.example/api/v1"


    @actor(image=PYTHON, env=[Env(name="GATEWAY", value=GATEWAY)])
    def ask(model: str, prompt: str):
        import json
        import os
        import urllib.request

        body = {"model": model, "max_tokens": 30, "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request(
            os.environ["GATEWAY"] + "/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "hera-actor-prototype"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            print(json.load(resp)["choices"][0]["message"]["content"])


    with Workflow(
        generate_name="actor-openrouter-",
        entrypoint="main",
        arguments={"model": "nvidia/nemotron-3.5-super-vl:free", "prompt": "Reply with one word: ready"},
    ) as w:
        with Steps(name="main"):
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
        - - name: ask
            template: ask
            arguments:
              parameters:
              - name: model
                value: '{{workflow.parameters.model}}'
              - name: prompt
                value: '{{workflow.parameters.prompt}}'
      - name: ask
        actor:
          image: python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d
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
            import os
            import urllib.request
            body = {'model': model, 'max_tokens': 30, 'messages': [{'role': 'user', 'content': prompt}]}
            req = urllib.request.Request(os.environ['GATEWAY'] + '/chat/completions', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'hera-actor-prototype'})
            with urllib.request.urlopen(req, timeout=60) as resp:
                print(json.load(resp)['choices'][0]['message']['content'])
          command:
          - python
          env:
          - name: GATEWAY
            value: https://llm-gateway.example/api/v1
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

