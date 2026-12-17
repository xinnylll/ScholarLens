"""Validated, canonical input to NetworkX. No dependence on renderer or topic."""

from dataclasses import dataclass
from math import isfinite

import networkx as nx

SEED = 42


@dataclass
class Graph:
    keys: list
    network: nx.Graph
    incident: list[list[int]]

    @classmethod
    def build(cls, nodes, edges, spec):
        keys = [row[spec["key"]] for row in nodes]
        if not keys or any(type(k) not in (int, str) or k == "" for k in keys):
            raise ValueError("Use nonempty string or integer node IDs")
        if len(set(map(type, keys))) > 1 or len(set(keys)) != len(keys):
            raise ValueError("Node IDs must have one type and be unique")
        # Canonical input order is essential: seeded shuffling alone is insufficient.
        ordered = sorted(keys)
        index = {k: i for i, k in enumerate(ordered)}
        pairs = {}
        incident = [[] for _ in keys]
        for i, row in enumerate(edges):
            a, b = row[spec["source"]], row[spec["target"]]
            if (type(a) is not type(keys[0]) or type(b) is not type(keys[0])
                    or a not in index or b not in index):
                raise ValueError("Unknown endpoint or inconsistent ID type")
            u, v = sorted((index[a], index[b]))
            if u == v or (u, v) in pairs:
                raise ValueError("Provide one edge per unordered pair, without self-loops")
            w = row[spec["weight"]] if "weight" in spec else 1
            if type(w) not in (int, float) or not 0 < w <= 1e100 or not isfinite(w):
                raise ValueError("Edge strength must be positive, finite and at most 1e100")
            pairs[u, v] = float(w)
            incident[u].append(i)
            incident[v].append(i)
        network = nx.Graph()
        network.add_nodes_from(range(len(keys)))
        network.add_weighted_edges_from((u, v, pairs[u, v]) for u, v in sorted(pairs))
        return cls(ordered, network, incident)


def _labels(partition):
    """Use the smallest canonical member to assign stable one-based labels."""
    members = sorted(partition, key=min)
    labels = [0] * sum(map(len, members))
    for label, nodes in enumerate(members, 1):
        for i in nodes:
            labels[i] = label
    return labels


def components(graph, check):
    check()
    groups = list(nx.connected_components(graph.network))
    return _labels(groups), {"count": len(groups), "networkx": nx.__version__}


def betweenness(graph, check):
    """Normalized betweenness with unit hop distances and fractional path ties.

    The subset algorithm sums the same source contributions as the full one.
    Splitting large jobs bounds the time between cancellation checks.
    """
    g = graph.network
    vertices = list(g)
    check()
    if len(g) <= 128:
        scores = nx.betweenness_centrality(g, normalized=True, weight=None)
    else:
        scores = dict.fromkeys(vertices, 0.0)
        for start in range(0, len(g), 32):
            check()
            part = nx.betweenness_centrality_subset(
                g, vertices[start:start + 32], vertices, normalized=True, weight=None
            )
            for i, contribution in part.items():
                scores[i] += contribution
    return [scores[i] for i in vertices], {
        "networkx": nx.__version__, "distance": "hops", "normalization": "global",
    }


def louvain(graph, check):
    """Weighted community detection. Isolates each have their own group."""
    g = graph.network
    groups = [{v} for v in g]
    levels = 0
    modularity = None
    if g.number_of_edges():
        for level in nx.community.louvain_partitions(g, weight="weight", resolution=1, seed=SEED):
            check()
            groups = level
            levels += 1
        modularity = nx.community.modularity(g, groups, weight="weight", resolution=1)
    return _labels(groups), {
        "networkx": nx.__version__, "seed": SEED, "levels": levels, "groups": len(groups),
        "modularity": modularity, "resolution": 1,
    }
