"""Exact clearance between a mast body and a keep-out volume.

A body is an oriented box: the boom's chord, the rigid head, and the tip
envelope all reduce to one. A volume is an oriented box inflated by the
clearance its class keeps. The signed clearance between them is the distance
between two convex boxes, so it is exact rather than sampled: sampling a box at
a handful of points under-reports the distance where two nearly parallel faces
pass each other, and a clearance that is under-reported is a clearance that can
be spent twice.

`numpy` throughout (general-architecture ADR 09): one call tests one body
against every volume of the set.
"""

from __future__ import annotations

import numpy as np

_CORNER_SIGNS = np.array(
    [
        (-1.0, -1.0, -1.0),
        (-1.0, -1.0, 1.0),
        (-1.0, 1.0, -1.0),
        (-1.0, 1.0, 1.0),
        (1.0, -1.0, -1.0),
        (1.0, -1.0, 1.0),
        (1.0, 1.0, -1.0),
        (1.0, 1.0, 1.0),
    ],
    dtype=float,
)
# The twelve edges of a box, as pairs of corner indices above.
_EDGE_INDICES = np.array(
    [
        (0, 1),
        (0, 2),
        (0, 4),
        (1, 3),
        (1, 5),
        (2, 3),
        (2, 6),
        (3, 7),
        (4, 5),
        (4, 6),
        (5, 7),
        (6, 7),
    ],
    dtype=int,
)
_EPSILON = 1.0e-12
# The edge-pair test is the only feature pair a vertex test cannot see, and it
# costs a hundred and forty-four segment distances per volume. It runs only
# inside this distance; a set of distant volumes pays for the vertices alone.
_NEAR_FIELD_M = 0.5


def quaternion_to_matrix(quaternions: np.ndarray) -> np.ndarray:
    """Return rotations from a body frame to the world frame, for `(..., 4)` unit quaternions in w, x, y, z order."""
    array = np.asarray(quaternions, dtype=float)
    w, x, y, z = (array[..., index] for index in range(4))
    rows = (
        (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
        (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
        (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)),
    )
    return np.stack([np.stack(row, axis=-1) for row in rows], axis=-2)


def box_corners(
    center: np.ndarray, rotation: np.ndarray, half_extents: np.ndarray
) -> np.ndarray:
    """Return the eight corners of one oriented box in the world frame, `(8, 3)`."""
    local = _CORNER_SIGNS * np.asarray(half_extents, dtype=float)
    return np.asarray(center, dtype=float) + local @ np.asarray(rotation, dtype=float).T


def segment_segment_distance(
    first_start: np.ndarray,
    first_end: np.ndarray,
    second_start: np.ndarray,
    second_end: np.ndarray,
) -> np.ndarray:
    """Return the distance between two segments, broadcast over leading dimensions."""
    p1 = np.asarray(first_start, dtype=float)
    q1 = np.asarray(first_end, dtype=float)
    p2 = np.asarray(second_start, dtype=float)
    q2 = np.asarray(second_end, dtype=float)
    d1 = q1 - p1
    d2 = q2 - p2
    offset = p1 - p2
    a = np.sum(d1 * d1, axis=-1)
    e = np.sum(d2 * d2, axis=-1)
    f = np.sum(d2 * offset, axis=-1)
    c = np.sum(d1 * offset, axis=-1)
    b = np.sum(d1 * d2, axis=-1)
    spread = a * e - b * b
    with np.errstate(divide="ignore", invalid="ignore"):
        first = np.where(
            spread > _EPSILON,
            np.clip((b * f - c * e) / spread, 0.0, 1.0),
            np.zeros_like(spread),
        )
        second = np.where(e > _EPSILON, np.clip((b * first + f) / e, 0.0, 1.0), 0.0)
        first = np.where(
            a > _EPSILON,
            np.clip((b * second - c) / a, 0.0, 1.0),
            np.zeros_like(spread),
        )
    closest = (p1 + first[..., None] * d1) - (p2 + second[..., None] * d2)
    return np.linalg.norm(closest, axis=-1)


def _overlap_depth(
    body_center: np.ndarray,
    body_rotation: np.ndarray,
    body_half_extents: np.ndarray,
    centers: np.ndarray,
    rotations: np.ndarray,
    half_extents: np.ndarray,
) -> np.ndarray:
    """Return how deep each volume overlaps the body, by the fifteen box axes."""
    rotation = np.asarray(body_rotation, dtype=float)
    half = np.asarray(body_half_extents, dtype=float)
    relative = centers - np.asarray(body_center, dtype=float)
    local_rotation = np.einsum("ij,njk->nik", rotation.T, rotations)
    local_offset = relative @ rotation
    absolute = np.abs(local_rotation) + _EPSILON
    extents = np.asarray(half_extents, dtype=float)

    overlaps = [
        half[index]
        + np.einsum("nj,nj->n", absolute[:, index, :], extents)
        - np.abs(local_offset[:, index])
        for index in range(3)
    ]
    overlaps.extend(
        np.einsum("nj,nj->n", absolute[:, :, index], half[None, :])
        + extents[:, index]
        - np.abs(np.einsum("nj,nj->n", local_rotation[:, :, index], local_offset))
        for index in range(3)
    )
    for first in range(3):
        for second in range(3):
            first_next, first_last = (first + 1) % 3, (first + 2) % 3
            second_next, second_last = (second + 1) % 3, (second + 2) % 3
            radius_body = (
                half[first_next] * absolute[:, first_last, second]
                + half[first_last] * absolute[:, first_next, second]
            )
            radius_volume = (
                extents[:, second_next] * absolute[:, first, second_last]
                + extents[:, second_last] * absolute[:, first, second_next]
            )
            offset_along = np.abs(
                local_offset[:, first_last] * local_rotation[:, first_next, second]
                - local_offset[:, first_next] * local_rotation[:, first_last, second]
            )
            # A cross axis exists only where the two axes are not parallel; a
            # parallel pair makes the cross product zero, and a zero-length
            # axis has no projection to measure.
            axis_exists = 1.0 - local_rotation[:, first, second] ** 2
            overlaps.append(
                np.where(
                    axis_exists > 1.0e-8,
                    radius_body + radius_volume - offset_along,
                    np.inf,
                )
            )
    return np.min(np.stack(overlaps, axis=1), axis=1)


def body_volume_clearance(
    body_center: np.ndarray,
    body_rotation: np.ndarray,
    body_half_extents: np.ndarray,
    volume_centers: np.ndarray,
    volume_rotations: np.ndarray,
    volume_half_extents: np.ndarray,
    volume_clearances: np.ndarray,
) -> np.ndarray:
    """Return the signed clearance from one body to every volume, shaped `(N,)`.

    A positive value is the gap between the body and the volume's inflated box;
    zero is the body exactly on it; a negative value is a body inside
    the clearance, and its magnitude is how far. Each volume is inflated by its
    own clearance, so the caller compares the result with zero and nothing else.
    """
    centers = np.asarray(volume_centers, dtype=float)
    if centers.shape[0] == 0:
        return np.zeros((0,), dtype=float)
    rotations = np.asarray(volume_rotations, dtype=float)
    half_extents = (
        np.asarray(volume_half_extents, dtype=float)
        + np.asarray(volume_clearances, dtype=float)[:, None]
    )

    rotation = np.asarray(body_rotation, dtype=float)
    half = np.asarray(body_half_extents, dtype=float)
    body_corners = box_corners(body_center, rotation, half)

    # Every vertex of either box against the other: exact whenever they are
    # separated, and the closest pair is a vertex and a face.
    body_points = body_corners[None, :, :] - centers[:, None, :]
    body_points_local = np.einsum("nkj,nji->nki", body_points, rotations)
    body_to_volume = np.maximum(
        np.abs(body_points_local) - half_extents[:, None, :], 0.0
    )
    clearance = np.linalg.norm(body_to_volume, axis=-1).min(axis=1)

    volume_corners_local = _CORNER_SIGNS[None, :, :] * half_extents[:, None, :]
    volume_corners = (
        np.einsum("nij,nkj->nki", rotations, volume_corners_local) + centers[:, None, :]
    )
    volume_points = volume_corners - np.asarray(body_center, dtype=float)
    volume_points_local = np.einsum("nkj,ji->nki", volume_points, rotation)
    volume_to_body = np.maximum(np.abs(volume_points_local) - half[None, None, :], 0.0)
    clearance = np.minimum(
        clearance, np.linalg.norm(volume_to_body, axis=-1).min(axis=1)
    )

    near = np.flatnonzero(clearance < _NEAR_FIELD_M)
    if near.size:
        body_edges = body_corners[_EDGE_INDICES]
        volume_edges = volume_corners[near][:, _EDGE_INDICES]
        pairs = segment_segment_distance(
            body_edges[None, :, None, 0, :],
            body_edges[None, :, None, 1, :],
            volume_edges[:, None, :, 0, :],
            volume_edges[:, None, :, 1, :],
        )
        clearance[near] = np.minimum(clearance[near], pairs.min(axis=(1, 2)))

    touching = np.flatnonzero(clearance <= 0.0)
    if touching.size:
        clearance[touching] = -_overlap_depth(
            body_center,
            rotation,
            half,
            centers[touching],
            rotations[touching],
            half_extents[touching],
        )
        clearance[touching] = np.minimum(clearance[touching], 0.0)
    return clearance
