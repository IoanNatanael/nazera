"""Immutable deterministic catalog of caller-supplied descriptors only."""
from dataclasses import dataclass
from .contracts import (ResourceDescriptor, ResourceKey, ResourceKind, RouteMapping,
                        ContractError, tuple_of, require, digest, VERSION)


@dataclass(frozen=True, slots=True)
class Catalog:
    resources: tuple[ResourceDescriptor, ...]

    def __post_init__(self):
        tuple_of(self.resources, ResourceDescriptor, 'catalog entries')
        by_key = {}
        by_route = {}
        for entry in self.resources:
            if entry.key in by_key and by_key[entry.key] != entry:
                raise ContractError('conflicting descriptor for exact resource key')
            by_key[entry.key] = entry
            if type(entry.route_mapping) is RouteMapping:
                destination = entry.route_mapping.destination
                prior = by_route.get(destination)
                if prior is not None and prior.key != entry.key:
                    # The existing local destination is shared only by exact local
                    # model identities; their versions/settings remain distinct.
                    if not (destination == 'local' and prior.key.kind is ResourceKind.MODEL_LOCAL
                            and entry.key.kind is ResourceKind.MODEL_LOCAL
                            and prior.key.provider_id == entry.key.provider_id == 'ollama'
                            and prior.route_mapping == entry.route_mapping):
                        raise ContractError('conflicting route mapping')
                by_route[destination] = entry
        object.__setattr__(self, 'resources', tuple(by_key[k] for k in sorted(by_key, key=ResourceKey.sort_key)))

    def get(self, key):
        require(key, ResourceKey, 'resource key')
        return next((entry for entry in self.resources if entry.key == key), None)

    def fingerprint(self):
        return digest({'version': VERSION, 'resources': self.resources})
