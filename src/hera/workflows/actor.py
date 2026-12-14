"""The `hera.workflows.actor` module provides actor templates, which run in Agent Substrate actors instead of pods.

Prototype: actor templates come from pipekit/argo-workflows#42 and are not in any Argo Workflows release.

See <https://github.com/argoproj/argo-workflows/issues/17931> for the proposal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Union

from hera.shared import BaseMixin
from hera.workflows._meta_mixins import CallableTemplateMixin
from hera.workflows._mixins import EnvIOMixin, TemplateMixin
from hera.workflows.models import (
    ActorTemplate as _ModelActorTemplate,
    ResourceRequirements,
    Template as _ModelTemplate,
)
from hera.workflows.models.io.k8s.apimachinery.pkg.util.intstr import IntOrString
from hera.workflows.resources import Resources
from hera.workflows.script import InlineScriptConstructor, Script, _add_type_hints, _decorator


@dataclass(kw_only=True)
class _ActorMixin(BaseMixin):
    """The fields of an actor template that say which actor a step runs in."""

    key: Optional[str] = None
    fork_from: Optional[str] = None
    image: Optional[str] = None
    resources: Optional[Union[ResourceRequirements, Resources]] = None
    command: Optional[List[str]] = None
    args: Optional[List[str]] = None
    working_dir: Optional[str] = None

    def _validate_actor(self) -> None:
        if self.image is None and self.key is None and self.fork_from is None:
            raise ValueError("an actor template needs `image`, `key` or `fork_from`")
        if self.image is not None and self.fork_from is not None:
            raise ValueError("an actor template cannot set both `image` and `fork_from`")
        if self.resources is not None and self.image is None:
            raise ValueError("an actor template can set `resources` only with `image`")
        if getattr(self, "env_from", None) is not None:
            raise ValueError("an actor template cannot set `env_from`: only literal `env` values are allowed")

    def _build_actor_resources(self) -> Optional[ResourceRequirements]:
        if self.resources is None or isinstance(self.resources, ResourceRequirements):
            return self.resources
        return self.resources.build()

    def _build_actor(self, source: Optional[str]) -> _ModelActorTemplate:
        assert self.command, "an actor template needs `command`"
        return _ModelActorTemplate(
            key=self.key,
            fork_from=self.fork_from,
            image=self.image,
            resources=self._build_actor_resources(),
            command=self.command,
            args=self.args,
            working_dir=self.working_dir,
            source=source,
            env=self._build_env(),  # type: ignore[attr-defined]
        )

    def _build_actor_template(self, actor: _ModelActorTemplate) -> _ModelTemplate:
        """Builds the `Template`.

        Pod fields of the template are passed through, so the workflow controller refuses them with its own message
        instead of Hera dropping them.
        """
        t: TemplateMixin = self  # type: ignore[assignment]
        return _ModelTemplate(
            active_deadline_seconds=IntOrString(root=t.active_deadline_seconds) if t.active_deadline_seconds else None,
            actor=actor,
            affinity=t.affinity,
            archive_location=t.archive_location,
            automount_service_account_token=t.automount_service_account_token,
            daemon=t.daemon,
            executor=t.executor,
            fail_fast=t.fail_fast,
            host_aliases=t.host_aliases,
            init_containers=t._build_init_containers(),
            inputs=self._build_inputs(),  # type: ignore[attr-defined]
            memoize=t.memoize,
            metadata=t._build_metadata(),
            metrics=t._build_metrics(),
            name=t.name,
            node_selector=t.node_selector,
            outputs=self._build_outputs(),  # type: ignore[attr-defined]
            parallelism=t.parallelism,
            plugin=t.plugin,
            pod_spec_patch=t.pod_spec_patch,
            priority_class_name=t.priority_class_name,
            retry_strategy=t._build_retry_strategy(),
            scheduler_name=t.scheduler_name,
            security_context=t.pod_security_context,
            service_account_name=t.service_account_name,
            sidecars=t._build_sidecars(),
            synchronization=t.synchronization,
            timeout=t.timeout,
            tolerations=t.tolerations,
        )


@dataclass(kw_only=True)
class Actor(EnvIOMixin, _ActorMixin, TemplateMixin, CallableTemplateMixin):
    """`Actor` runs a command, or a script in `source`, in an Agent Substrate actor instead of a pod.

    Steps that name the same `key` run in one actor, one after another, and find the memory, files and processes
    the earlier ones left. `fork_from` starts the step in a copy of another key's actor.

    ```py
    Actor(name="plan", key="session", image="alpine@sha256:...", command=["sh", "-c", "echo plan > /work/plan"])
    ```
    """

    source: Optional[str] = None

    def __post_init__(self) -> None:
        """Validates the actor fields."""
        super().__post_init__()
        self._validate_actor()

    def _build_template(self) -> _ModelTemplate:
        return self._build_actor_template(self._build_actor(self.source))


# Fields of `Script` that only make sense in a pod. `ActorScript` refuses them rather than dropping them.
_POD_ONLY_SCRIPT_FIELDS = (
    "container_name",
    "image_pull_policy",
    "lifecycle",
    "liveness_probe",
    "ports",
    "readiness_probe",
    "resize_policy",
    "restart_policy",
    "security_context",
    "startup_probe",
    "stdin",
    "stdin_once",
    "termination_message_path",
    "termination_message_policy",
    "tty",
    "volume_devices",
    "volume_mounts",
    "volumes",
)


@dataclass(kw_only=True)
class ActorScript(_ActorMixin, Script):
    """`ActorScript` runs a Python function in an Agent Substrate actor, as `Script` runs one in a pod.

    Use it through the `actor` decorator. Inputs and outputs are taken from the function as for `script`.
    Only the inline constructor is supported.
    """

    def __post_init__(self) -> None:
        """Validates the actor fields, and keeps `image` unset unless it was given."""
        image = self.image
        super().__post_init__()  # sets `image` to the global default image when it is None
        self.image = image
        if not isinstance(self.constructor, InlineScriptConstructor):
            raise ValueError("an actor script supports only the inline constructor")
        for field in _POD_ONLY_SCRIPT_FIELDS:
            if getattr(self, field, None) is not None:
                raise ValueError(f"an actor template cannot set `{field}`: an actor has no pod")
        self._validate_actor()

    def _build_template(self) -> _ModelTemplate:
        assert isinstance(self.constructor, InlineScriptConstructor)
        return self._build_actor_template(self._build_actor(self.constructor.generate_source(self)))


@_add_type_hints(ActorScript)  # type: ignore[arg-type]
def actor(**actor_kwargs) -> Callable:
    """A decorator that wraps a function into an `ActorScript`, as `script` wraps one into a `Script`.

    ```py
    @actor(key="session", image="python:3.12@sha256:...")
    def plan(task: str) -> str:
        ...
    ```
    """
    return _decorator(ActorScript, actor_kwargs)


__all__ = ["Actor", "ActorScript", "actor"]
