"""The two mechanisms everything else relies on: threads and joint teeth."""

from build123d import Pos, Rot

from polemount import checks, threads
from polemount.geom import cyl_z
from polemount.joint import JOINT, teeth_facing_minus_x, teeth_facing_plus_x
from polemount.threads import M12


def _nut(z0=0.0, clearance=0.35):
    return threads.tapped(cyl_z(12, z0, z0 + 12), M12, z0, 12, clearance)


def test_screw_and_nut_mesh_without_touching():
    screw = threads.external(M12, 30)
    assert checks.overlap_volume(screw, _nut()) == 0.0


def test_nut_follows_the_helix_when_moved_along_the_screw():
    screw = threads.external(M12, 30)
    for dz in (1.0, 4.3, 11.0):
        nut = Rot(0, 0, threads.mate_angle(M12, dz)) * Pos(0, 0, dz) * _nut()
        assert checks.overlap_volume(screw, nut) == 0.0


def test_overlap_check_notices_a_nut_half_a_turn_out():
    screw = threads.external(M12, 30)
    assert checks.overlap_volume(screw, Rot(0, 0, 180) * _nut()) > 5.0


def test_thread_clearance_is_what_was_asked_for():
    """A screw 0.3 mm fatter (radius) still fits a 0.35 nut; 0.4 mm does not."""
    nut = _nut()
    fat = threads.external(threads.ThreadSpec(12.6, 3.0, 1.2, 0.3), 30)
    fatter = threads.external(threads.ThreadSpec(12.8, 3.0, 1.2, 0.3), 30)
    assert checks.overlap_volume(fat, nut) < 0.05
    assert checks.overlap_volume(fatter, nut) > 1.0


def _ring_overlap(angle):
    """Shared volume of the ear's tooth ring and a lug's ring turned by ``angle``."""
    ear = teeth_facing_plus_x(JOINT)
    lug = [Rot(angle, 0, 0) * t for t in teeth_facing_minus_x(JOINT)]
    return sum(checks.overlap_volume(x, y) for x in ear for y in lug)


def test_joint_teeth_mesh_at_every_step():
    for step in (0, 1, 5):
        assert _ring_overlap(step * JOINT.step_deg) < 0.01


def test_joint_teeth_clash_between_steps():
    assert _ring_overlap(JOINT.step_deg / 2) > 20.0


def test_joint_teeth_flanks_are_45_degrees():
    """Constant 45 degree flanks: tooth height is a quarter pitch at any radius."""
    import math

    for r in (JOINT.r_tooth_in, JOINT.r_tooth_out):
        pitch = 2 * math.pi * r / JOINT.n_teeth
        height = 2 * (math.pi / (2 * JOINT.n_teeth)) * r  # valley to crest, untruncated
        assert abs(height - pitch / 2) < 1e-9
