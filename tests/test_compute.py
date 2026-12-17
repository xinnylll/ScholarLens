"""Small exact cases and independent checks. No providers or chart templates."""

import json
import math
import unittest
from copy import deepcopy
from itertools import combinations
from pathlib import Path

from engine.compute import catalog, execute, hierarchy, require_outputs
from engine.compute.stats import cochran_armitage, newcombe, wilson


PROPORTIONS = [
    dict(op="proportion.wilson", table="counts", success="k", total="n"),
    dict(op="proportion.newcombe", table="counts", success="k", total="n", order="t", output="delta"),
    dict(op="proportion.cochran_armitage", table="counts", success="k", total="n", order="t", output="trend"),
]
GRAPH = [
    dict(op="graph." + op, table="points", key="id", edges="ties", source="a", target="b", weight="w")
    for op in ("components", "louvain", "betweenness")
]


def network(n, edges):
    return {"points": [{"id": i} for i in range(n)],
            "ties": [{"a": i, "b": j, "w": w} for i, j, w in edges]}


def triangles():
    return network(7, [(i, j, 4) for start in (0, 3)
                       for i, j in combinations(range(start, start + 3), 2)] + [(2, 3, 1)])


class ProportionTests(unittest.TestCase):
    def test_boundary_and_invalid_counts(self):
        self.assertEqual(wilson(0, 10)[0], 0)
        self.assertEqual(wilson(10, 10)[1], 1)
        self.assertAlmostEqual(wilson(0, 10)[1], 0.2775327998628892)
        for pair in ((0, 0), (11, 10), (-1, 2), (False, 2), (3.5, 6), (1, None)):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                wilson(*pair)

    def test_newcombe_signed_endpoints_and_symmetry(self):
        d, low, high = newcombe(225, 319, 385, 573)
        self.assertAlmostEqual(d, -0.03342688484410816)
        self.assertAlmostEqual(low, -0.0950724539006696)
        self.assertAlmostEqual(high, 0.030692005716765697)
        self.assertEqual(newcombe(385, 573, 225, 319), (-d, -high, -low))

    def test_score_test_and_undefined(self):
        # Centered scores -1,0,1. U = 2, variance = 20 * .2 * .8 = 3.2.
        values = [(1, 1, 10), (2, 2, 10), (3, 3, 10)]
        z, p = cochran_armitage(values)
        self.assertAlmostEqual(z, 2 / math.sqrt(3.2))
        self.assertAlmostEqual(p, 0.2635524772829727)
        self.assertAlmostEqual(cochran_armitage([(-t, x, n) for t, x, n in values])[0], -z)
        self.assertEqual(cochran_armitage([(1, 0, 2), (2, 0, 5)]), (None, None))
        for bad in (values[:1], [values[0]] * 2, [(math.inf, 1, 2), values[0]]):
            with self.assertRaises(ValueError):
                cochran_armitage(bad)

    def test_lineage_uses_original_indices_after_sort(self):
        raw = {"counts": [{"t": t, "k": t, "n": 10} for t in (2, 3, 1)]}
        original = deepcopy(raw)
        result = execute(raw, PROPORTIONS)
        self.assertEqual(raw, original)
        self.assertEqual([r["t"] for r in result.tables["counts"]], [2, 3, 1])
        self.assertEqual(result.lineage[0]["rows"][2]["indexes"], [2])
        self.assertEqual(result.lineage[1]["rows"][0]["indexes"], [2, 1])
        self.assertEqual(result.lineage[2]["rows"][0]["indexes"], [2, 0, 1])
        self.assertAlmostEqual(result.tables["delta"][0]["difference"], 0.2)
        self.assertAlmostEqual(result.tables["trend"][0]["z"], math.sqrt(1.25))
        self.assertEqual(result.tables["counts"][0]["rate"], 0.2)

    def test_registry_and_declaration_validation(self):
        self.assertEqual(len(catalog()), 6)
        raw = {"counts": [{"t": 1, "k": 1, "n": 10}, {"t": 2, "k": 4, "n": 10}]}
        for invalid in (None, 5, [5], [{}], [{"op": "unregistered"}],
                        [dict(PROPORTIONS[0], success="unknown")],
                        [dict(PROPORTIONS[1], output="counts")],
                        [dict(PROPORTIONS[0], extra="unexpected")],
                        [PROPORTIONS[0]] * 2):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                execute(raw, invalid)
        with self.assertRaisesRegex(ValueError, "time limit"):
            execute(raw, PROPORTIONS, seconds=0)


class GraphTests(unittest.TestCase):
    def test_isolates_disconnected_and_bridging_vertices(self):
        data = triangles()
        result = execute(data, GRAPH)
        rows = result.tables["points"]
        self.assertEqual([r["component"] for r in rows], [1] * 6 + [2])
        self.assertEqual([r["community"] for r in rows], [1, 1, 1, 2, 2, 2, 3])
        # Each endpoint lies on six unordered pairs out of C(6,2) = 15.
        self.assertEqual([r["betweenness"] for r in rows], [0, 0, .4, .4, 0, 0, 0])
        self.assertEqual(result.trace[1]["seed"], 42)
        self.assertAlmostEqual(result.trace[1]["modularity"], 24 / 25 - .5)
        self.assertEqual(result.lineage[1]["rows"][2], {"indexes": [2], "id": 2, "incident": [1, 2, 6]})
        self.assertEqual(result.lineage[2]["context"], "whole graph")
        self.assertEqual(data["points"][2], {"id": 2})
        require_outputs(["groups", "bridges"], result.lineage)
        with self.assertRaisesRegex(ValueError, "bridges"):
            require_outputs(["groups", "bridges"], result.lineage[:2])

    def test_multiple_shortest_paths_and_edgeless_graph(self):
        square = network(4, [(0, 1, 10), (1, 2, 2), (2, 3, 1), (3, 0, 1)])
        for row in execute(square, GRAPH).tables["points"]:
            self.assertAlmostEqual(row["betweenness"], 1 / 6)
        result = execute(network(3, []), GRAPH)
        self.assertIsNone(result.trace[1]["modularity"])
        self.assertEqual([r["community"] for r in result.tables["points"]], [1, 2, 3])

    def test_contraction_reproducibility_and_row_order(self):
        data = network(24, [(i, (i + 1) % 24, 1) for i in range(24)])
        a = execute(data, GRAPH)
        self.assertGreaterEqual(a.trace[1]["levels"], 2)
        self.assertGreater(a.trace[1]["modularity"], .5)
        data["ties"].reverse()
        data["points"].reverse()
        b = execute(data, GRAPH)
        self.assertEqual(a.tables["points"], b.tables["points"][::-1])
        self.assertEqual(a.trace[1]["modularity"], b.trace[1]["modularity"])

    def test_brute_force_shortest_path_enumeration(self):
        # Enumerate every vertex-simple path, using no network library or BFS.
        # Two weighted cliques connected by two equal-hop bridges plus an isolate.
        data = triangles()
        data["ties"].append(dict(a=1, b=4, w=1))
        vertices = range(len(data["points"]))
        adj = {i: set() for i in vertices}
        for edge in data["ties"]:
            a, b = edge["a"], edge["b"]
            adj[a].add(b)
            adj[b].add(a)

        def paths(path, end):
            if path[-1] == end:
                yield path
            else:
                for node in adj[path[-1]] - set(path):
                    yield from paths(path + [node], end)

        centrality = [0.0] * len(vertices)
        for a, b in combinations(vertices, 2):
            simple = list(paths([a], b))
            if not simple:
                continue
            shortest = min(map(len, simple))
            winners = [path for path in simple if len(path) == shortest]
            for path in winners:
                for v in path[1:-1]:
                    centrality[v] += 1 / len(winners)
        result = execute(data, GRAPH)
        for v, row in enumerate(result.tables["points"]):
            self.assertAlmostEqual(row["betweenness"], centrality[v] / math.comb(len(vertices) - 1, 2))

    def test_batched_centrality_exact_on_long_path(self):
        n = 135
        result = execute(network(n, [(i, i+1, 1) for i in range(n - 1)]), [GRAPH[2]])
        for i, row in enumerate(result.tables["points"]):
            self.assertAlmostEqual(row["betweenness"], i * (n - 1 - i) / math.comb(n - 1, 2))

    def test_invalid_edges_and_spoofed_measurements(self):
        for edges in ([(0, 1, 1), (1, 0, 2)], [(1, 1, 1)], [(0, 3, 1)],
                      [(0, True, 1)], [(0, 1, 0)], [(0, 1, -1)], [(0, 1, math.nan)]):
            with self.subTest(edges=edges), self.assertRaises(ValueError):
                execute(network(3, edges), GRAPH)
        raw = triangles()
        raw["points"][0]["community"] = 100
        with self.assertRaisesRegex(ValueError, "overwrite"):
            execute(raw, GRAPH)
        with self.assertRaises(ValueError):
            execute(triangles(), [dict(GRAPH[1], seed="123")])
        with self.assertRaisesRegex(ValueError, "computed grouping"):
            hierarchy({"tables": raw}, {"table": "points", "field": "community"})

    def test_parent_tree_has_exactly_one_leaf_per_source_row(self):
        result = execute(triangles(), GRAPH)
        parent = dict(tables=result.tables, lineage=result.lineage, operators=GRAPH, id="abc")
        binding = {"table": "points", "field": "community"}
        tree = hierarchy(parent, binding)
        self.assertEqual(tree["operator"], "graph.louvain")
        self.assertEqual(tree["parent"], "abc")
        self.assertEqual([x["index"] for g in tree["children"] for x in g["children"]], list(range(7)))
        with self.assertRaises(ValueError):
            hierarchy(parent, dict(binding, field="betweenness"))
        parent["tables"]["points"].reverse()
        with self.assertRaisesRegex(ValueError, "provenance"):
            hierarchy(parent, binding)

    def test_snapshot_graph_against_independent_all_pairs_reference(self):
        saved = json.loads(Path("evidence/gallery/network.json").read_text("utf8"))["tables"]
        ids = [r["author_id"] for r in saved["top_authors"]]
        edges = [(ids.index(r["source_id"]), ids.index(r["target_id"]), r["weight"])
                 for r in saved["coauthor_links"]]
        n = len(ids)
        result = execute(network(n, edges), GRAPH)
        # Independent Floyd-Warshall distances and shortest-path multiplicities.
        d = [[0 if i == j else math.inf for j in range(n)] for i in range(n)]
        paths = [[0] * n for _ in range(n)]
        for i, j, _ in edges:
            d[i][j] = d[j][i] = paths[i][j] = paths[j][i] = 1
        for k in range(n):
            for i, j in combinations(range(n), 2):
                length = d[i][k] + d[k][j]
                if k not in (i, j) and math.isfinite(length) and length <= d[i][j]:
                    count = paths[i][k] * paths[k][j]
                    if length == d[i][j]:
                        count += paths[i][j]
                    d[i][j] = d[j][i] = length
                    paths[i][j] = paths[j][i] = count
        rows = result.tables["points"]
        for k, row in enumerate(rows):
            actual = sum(paths[i][k] * paths[k][j] / paths[i][j]
                         for i, j in combinations(range(n), 2)
                         if paths[i][j] and d[i][k] + d[k][j] == d[i][j])
            self.assertAlmostEqual(row["betweenness"], actual / math.comb(n - 1, 2))
            for j in range(n):
                self.assertEqual(row["component"] == rows[j]["component"], math.isfinite(d[k][j]))
