"""Weighted financial-network diagnostics and systemic-structure measures."""

from __future__ import annotations

from collections import deque

from .models import FinancialNetwork


def _hhi(values: list[float]) -> float:
    total = sum(values)
    if total <= 0.0:
        return 0.0
    return sum((value / total) ** 2 for value in values if value > 0.0)


def _pagerank(adjacency: list[list[int]], weights: tuple[tuple[float, ...], ...]) -> list[float]:
    count = len(adjacency)
    scores = [1.0 / count] * count
    damping = 0.85
    for _ in range(250):
        next_scores = [(1.0 - damping) / count] * count
        dangling_mass = sum(
            scores[index] for index, neighbours in enumerate(adjacency) if not neighbours
        )
        shared_dangling = damping * dangling_mass / count
        next_scores = [value + shared_dangling for value in next_scores]
        for lender, borrowers in enumerate(adjacency):
            strength = sum(weights[lender][borrower] for borrower in borrowers)
            if strength <= 0.0:
                continue
            contribution = damping * scores[lender] / strength
            for borrower in borrowers:
                next_scores[borrower] += contribution * weights[lender][borrower]
        difference = sum(abs(next_scores[i] - scores[i]) for i in range(count))
        scores = next_scores
        if difference < 1e-12:
            break
    total = sum(scores)
    return [value / total for value in scores] if total else [1.0 / count] * count


def _betweenness(adjacency: list[list[int]]) -> list[float]:
    """Compute normalized directed, unweighted betweenness with Brandes' algorithm."""
    count = len(adjacency)
    centrality = [0.0] * count
    if count < 3:
        return centrality

    for source in range(count):
        stack: list[int] = []
        predecessors: list[list[int]] = [[] for _ in range(count)]
        paths = [0.0] * count
        distance = [-1] * count
        paths[source] = 1.0
        distance[source] = 0
        queue = deque([source])

        while queue:
            vertex = queue.popleft()
            stack.append(vertex)
            for neighbour in adjacency[vertex]:
                if distance[neighbour] < 0:
                    distance[neighbour] = distance[vertex] + 1
                    queue.append(neighbour)
                if distance[neighbour] == distance[vertex] + 1:
                    paths[neighbour] += paths[vertex]
                    predecessors[neighbour].append(vertex)

        dependency = [0.0] * count
        while stack:
            vertex = stack.pop()
            for predecessor in predecessors[vertex]:
                if paths[vertex] > 0.0:
                    dependency[predecessor] += (
                        paths[predecessor] / paths[vertex]
                    ) * (1.0 + dependency[vertex])
            if vertex != source:
                centrality[vertex] += dependency[vertex]

    scale = 1.0 / ((count - 1) * (count - 2))
    return [value * scale for value in centrality]


def analyze_network(network: FinancialNetwork) -> dict:
    """Return transparent connectivity, concentration, and centrality diagnostics.

    Arcs point from a lender to the borrower to whom it is exposed. Weighted
    PageRank therefore highlights borrowers receiving exposure from important
    lenders. Betweenness uses the directed positive-exposure topology.
    """
    banks = network.banks
    exposures = network.exposures
    count = len(banks)
    adjacency = [
        [borrower for borrower, amount in enumerate(row) if amount > 0.0]
        for row in exposures
    ]
    edge_count = sum(len(neighbours) for neighbours in adjacency)
    total_exposure = sum(sum(row) for row in exposures)
    incoming = [
        sum(exposures[lender][borrower] for lender in range(count))
        for borrower in range(count)
    ]
    outgoing = [sum(row) for row in exposures]
    in_degree = [
        sum(1 for lender in range(count) if exposures[lender][borrower] > 0.0)
        for borrower in range(count)
    ]
    pagerank = _pagerank(adjacency, exposures)
    betweenness = _betweenness(adjacency)

    institutions = []
    for index, bank in enumerate(banks):
        institutions.append(
            {
                "id": bank.id,
                "name": bank.name,
                "outgoing_exposure": round(outgoing[index], 8),
                "incoming_exposure": round(incoming[index], 8),
                "out_degree": len(adjacency[index]),
                "in_degree": in_degree[index],
                "outgoing_concentration_hhi": round(_hhi(list(exposures[index])), 8),
                "incoming_concentration_hhi": round(
                    _hhi([exposures[lender][index] for lender in range(count)]), 8
                ),
                "incoming_exposure_share": round(
                    incoming[index] / total_exposure if total_exposure else 0.0, 8
                ),
                "pagerank": round(pagerank[index], 10),
                "betweenness_centrality": round(betweenness[index], 10),
            }
        )

    institutions.sort(
        key=lambda item: (
            item["pagerank"],
            item["incoming_exposure_share"],
            item["betweenness_centrality"],
        ),
        reverse=True,
    )
    return {
        "network": {
            "institution_count": count,
            "directed_edges": edge_count,
            "density": round(edge_count / (count * (count - 1)), 8),
            "total_interbank_exposure": round(total_exposure, 8),
            "average_positive_exposure": round(
                total_exposure / edge_count if edge_count else 0.0, 8
            ),
            "borrower_concentration_hhi": round(_hhi(incoming), 8),
            "maximum_borrower_exposure": round(max(incoming, default=0.0), 8),
        },
        "institutions": institutions,
        "methodology": {
            "edge_direction": "lender_to_borrower",
            "pagerank": "weighted PageRank; damping=0.85; converged or 250 iterations",
            "betweenness": "normalized directed unweighted Brandes centrality",
            "concentration": "Herfindahl-Hirschman Index on exposure shares; range 0 to 1",
        },
    }
