"""Whole-design checks.  The slow ones build every part and assembly."""

import numpy as np
import pytest

from polemount import assembly as A
from polemount import base, checks, painter, phone, plates, stick, verify
from polemount.geom import cyl_x
from polemount.joint import JOINT
from polemount.params import Params


def _assert_all(results):
    failed = [r.line() for r in results if not r.ok]
    assert not failed, "\n".join(failed)


@pytest.mark.slow
def test_every_part_is_one_printable_watertight_solid(default_params):
    _assert_all(verify.check_parts(default_params))


@pytest.mark.slow
def test_assemblies_do_not_interfere(default_params):
    _assert_all(verify.check_fit(default_params))


@pytest.mark.slow
def test_clamp_travel(default_params):
    _assert_all(verify.check_clamp_travel(default_params))


@pytest.mark.slow
def test_tilt_range(default_params):
    _assert_all(verify.check_tilt(default_params))


@pytest.mark.slow
def test_camera_sees_no_mount(default_params):
    _assert_all(verify.check_camera(default_params))
    # and the margin is real, not a rounding accident
    for angle, _ in verify.camera_angles(default_params).values():
        assert angle > default_params.preview.camera_half_fov + 3.0


@pytest.mark.slow
def test_test_pieces_match_the_parts_they_stand_for(default_params):
    p = default_params
    _assert_all(verify.check_joint_test(p) + verify.check_cradle_test(p))
    ear = A.part(p, "fit_test_ear")
    assert checks.overlap_volume(ear, A.part(p, "pole_base")) == pytest.approx(ear.volume, rel=1e-3)
    # Around the tilt axis the test lug is the brush holder's lug.
    j = JOINT
    disc = cyl_x(j.lug_r, j.lug_x0 - 2.0, j.lug_x1)
    lug, holder = A.part(p, "fit_test_lug") & disc, A.part(p, "brush_holder") & disc
    assert checks.overlap_volume(lug, holder) == pytest.approx(lug.volume, rel=1e-3)
    assert lug.volume == pytest.approx(holder.volume, rel=1e-3)
    # The cradle test piece has room for the whole jaw on the hooked spine.
    c = phone.cradle(p)
    assert c.x_gap0 - c.x_test0 >= phone.JAW_BODY + c.lip


@pytest.mark.slow
@pytest.mark.parametrize("diameter", [10.0, 19.0, 32.0, 60.0])
def test_pole_clamp_scales_with_the_pole(diameter):
    p = Params()
    p.pole.diameter = diameter
    p.validate()
    _assert_all(verify.check_parts(p, ["pole_base", "collet_nut"]))
    _assert_all(verify.check_collet(p))
    assert not checks.interferences(A.base_group(p, 60.0))
    s = base.socket(p)
    assert s.r_bore - s.r_pole == pytest.approx(p.pole.clearance)
    assert s.wall >= 4.0 and s.depth >= 40.0


def test_collet_dimensions_grow_smoothly():
    """No jumps in the derived sizes anywhere in the supported range."""
    prev = None
    for d in np.arange(10.0, 60.01, 0.5):
        p = Params()
        p.pole.diameter = float(d)
        s = base.socket(p.validate())
        base.nut_length(s, p)  # raises if the nut geometry does not close
        row = np.array([s.wall, s.finger_len, s.finger_t, s.depth, s.r_neck, s.height])
        if prev is not None:
            assert np.all(np.abs(row - prev) < 2.5), f"jump at {d} mm: {prev} -> {row}"
            assert np.all(row >= prev - 1e-9), f"something shrinks as the pole grows at {d} mm"
        prev = row


@pytest.mark.slow
@pytest.mark.parametrize(
    "overrides",
    [
        {"phone": {"width_min": 45.0, "width_max": 70.0, "thickness_max": 8.0}},
        {"phone": {"width_min": 70.0, "width_max": 110.0, "thickness_max": 18.0, "jaw_width": 50.0}},
        {"phone": {"lugs": "landscape"}},
        {"phone": {"lugs": "portrait", "grip_ridges": False}},
        {"brush": {"handle_width": 12.0, "handle_thickness": 7.0, "grip_length": 50.0}},
        {"brush": {"handle_width": 40.0, "handle_thickness": 25.0, "grip_length": 90.0}},
        {"fit": {"thread_clearance": 0.2, "slide_clearance": 0.1, "hole_clearance": 0.3}},
    ],
)
def test_other_parameter_corners(overrides):
    p = Params()
    for section, values in overrides.items():
        for key, value in values.items():
            setattr(getattr(p, section), key, value)
    p.validate()
    names = ["phone_frame", "phone_jaw", "phone_screw", "fit_test_cradle"] if "phone" in overrides or "fit" in overrides else []
    names += ["brush_holder", "brush_screw"] if "brush" in overrides or "fit" in overrides else []
    _assert_all(verify.check_parts(p, names))
    if "phone" in overrides or "fit" in overrides:
        _assert_all(verify.check_clamp_travel(p))
        _assert_all(verify.check_cradle_test(p))
    if "brush" in overrides or "fit" in overrides:
        group = A.brush_group(p, 0.0, with_brush=False)
        assert not checks.interferences(group)
        thin = max(2.0, p.brush.handle_thickness - 8.0)
        from polemount import brush

        screws = [A.Placed(f"s{k}", brush.screw_pose(p, k, thin) * A.part(p, "brush_screw"), "screw") for k in (0, 1)]
        assert not checks.interferences([group[0]] + screws)


def test_phone_range_matches_parameters(default_params):
    c = phone.cradle(default_params)
    ph = default_params.phone
    assert c.opening(ph.width_min, 7.0) >= c.open_min
    assert c.opening(ph.width_max, ph.thickness_max) <= c.open_max
    # thickest phone still clears the spine behind it
    assert c.phone_back_y(ph.thickness_max) >= 2.0


@pytest.mark.slow
def test_stl_files_round_trip(default_params, tmp_path):
    for name in ("phone_jaw", "tilt_knob"):
        shape = A.print_pose(default_params, name)
        v, t = checks.print_mesh(shape)
        path = tmp_path / f"{name}.stl"
        checks.write_stl(path, v, t)
        v2, t2 = checks.welded(*checks.read_stl(path), tolerance=1e-4)
        assert checks.edge_counts(t2) == (0, 0)
        assert checks.mesh_volume(v2, t2) == pytest.approx(shape.volume, rel=0.01)
        assert v2[:, 2].min() == pytest.approx(0.0, abs=1e-4)  # sits on the bed


def _apart(beds):
    """Every rectangle on its bed and none overlapping (beds of (x0, y0, x1, y1))."""
    for rects in beds:
        for i, a in enumerate(rects):
            assert a[0] >= plates.MARGIN - 1e-9 and a[1] >= plates.MARGIN - 1e-9
            assert a[2] <= 250 - plates.MARGIN + 1e-9 and a[3] <= 210 - plates.MARGIN + 1e-9
            for b in rects[i + 1 :]:
                assert max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]) >= plates.GAP - 1e-9


def test_plate_packing():
    sizes = {"a": (200, 100), "b": (100, 80), "c": (30, 30), "d": (60, 60)}
    items = [(n, *sizes[n]) for n in "abcdd"]
    beds = plates.pack(items, 250, 210)
    assert len(beds) == 1 and sorted(n for n, _, _ in beds[0]) == sorted("abcdd")
    _apart([[(x - sizes[n][0] / 2, y - sizes[n][1] / 2, x + sizes[n][0] / 2, y + sizes[n][1] / 2) for n, x, y in bed] for bed in beds])
    # What does not fit goes on another bed.
    assert len(plates.pack([("big", 200, 150)] * 3, 250, 210)) == 3
    with pytest.raises(ValueError):
        plates.pack([("huge", 300, 50)], 250, 210)


def test_wall_count_gives_about_2_mm():
    assert plates.walls(0.6) == 3 and plates.walls(0.4) == 5


@pytest.mark.slow
def test_plates_hold_the_tests_and_the_kit(default_params, tmp_path):
    import zipfile
    from collections import Counter

    p = default_params
    pls = plates.plates(p)
    _assert_all(verify.check_plates(p))

    def count(group):
        return Counter(s.name for pl in pls if pl.group == group for s in pl.slots)

    assert count("tests") == Counter(plates.FIT_TESTS)
    assert count("kit") == Counter({n: A.QUANTITY[n] for n in A.KIT_PARTS})
    for group, _, parts in plates.ADAPTERS:
        assert count(group) == Counter(parts)
    assert all(pl.kit == (pl.group != "tests") for pl in pls)
    meshes = {n: checks.print_mesh(A.print_pose(p, n)) for n in A.PART_NAMES}
    files = plates.write(p, pls, meshes, tmp_path)
    d = p.pole.diameter
    assert [f.name for f in files] == [
        "plate_1_fit_tests.3mf",
        f"plate_2_kit_d{d:g}.3mf",
        "plate_3_painter.3mf",
        f"plate_4_stick_d{d:g}.3mf",
    ]
    with zipfile.ZipFile(files[1]) as z:
        model = z.read("3D/3dmodel.model").decode()
        config = z.read("Metadata/Slic3r_PE_model.config").decode()
    assert model.count("<item ") == sum(A.QUANTITY[n] for n in A.KIT_PARTS)
    assert config.count('key="layer_height" value="0.2"') == len(A.KIT_PARTS)
    assert config.count('key="perimeters" value="3"') == len(A.KIT_PARTS)
    assert 'key="brim_width" value="8"' in config


@pytest.mark.slow
def test_plates_for_the_biggest_pole():
    """A 60 mm pole's clamp crowds the kit onto two plates, all on the bed."""
    p = Params()
    p.pole.diameter = 60.0
    p.validate()
    _assert_all(verify.check_plates(p))
    assert sum(pl.group == "kit" for pl in plates.plates(p)) == 2



# ----------------------------------------------------------------------
# Other poles
# ----------------------------------------------------------------------
@pytest.mark.parametrize("pitch", [4.0, 5.08, 6.35])
@pytest.mark.parametrize("clearance", [0.2, 0.4, 0.6])
def test_painter_thread_profile_stays_printable(pitch, clearance):
    p = Params()
    p.painter.thread_pitch, p.painter.clearance = pitch, clearance
    s = painter.socket(p.validate())
    assert s.crest >= painter.MIN_CREST - 1e-9
    assert 0.5 <= s.depth <= painter.ENGAGE * pitch + 1e-9
    assert s.r_minor > s.r_tip - pitch / 2  # clear of the tip's thread root


def test_painter_thread_too_fine_is_rejected():
    p = Params()
    p.painter.thread_pitch, p.painter.clearance = 3.0, 1.0
    with pytest.raises(ValueError):
        painter.socket(p.validate())


@pytest.mark.slow
def test_painter_socket_fits_the_tip_with_the_clearance_asked_for(default_params):
    """Moved along the axis or made fatter by more than the clearance, a tip
    hits the socket's thread; by less, it does not."""
    from build123d import Pos

    p = default_params
    s = painter.socket(p)
    c = p.painter.clearance
    socket_part = A.part(p, "painter_base")
    tip = painter.tip_thread(s, s.z_mouth + 2.0, s.z_mouth + 20.0)
    assert checks.overlap_volume(tip, socket_part) == 0.0
    for dz in (c - 0.15, -(c - 0.15)):
        assert checks.overlap_volume(Pos(0, 0, dz) * tip, socket_part) == 0.0
    # Toward the closed end the Acme flank meets the socket's flat; toward
    # the mouth the tip's crest corner meets the 45 degree flank.
    assert checks.overlap_volume(Pos(0, 0, c + 0.1) * tip, socket_part) > 5.0
    assert checks.overlap_volume(Pos(0, 0, -(c + 0.1)) * tip, socket_part) > 0.05
    import dataclasses

    fat = painter.tip_thread(dataclasses.replace(s, r_tip=s.r_tip + c + 0.1), s.z_mouth + 2.0, s.z_mouth + 20.0)
    assert checks.overlap_volume(fat, socket_part) > 1.0


@pytest.mark.slow
def test_painter_base_on_its_pole(default_params):
    _assert_all(verify.check_painter(default_params))


@pytest.mark.slow
def test_stick_clamp_beside_the_clip_head(default_params):
    _assert_all(verify.check_stick(default_params))


def test_stick_clamp_range_and_screws(default_params):
    p = default_params
    k = stick.clamp_dims(p, 60.0)
    lo, hi = k.tube_range
    assert lo <= p.stick.tube_diameter - 2.0 and hi >= p.stick.tube_diameter + 0.4
    # At the nominal tube the screw has all its thread in the clamp half...
    engaged = k.screw_len - (k.y_back - k.y_main)
    assert engaged >= stick.TAP_LEN
    # ...and on the thinnest it still has room past the thread.
    assert engaged + stick.GAP <= stick.TAP_LEN + stick.OVERTRAVEL


@pytest.mark.slow
def test_stick_clamp_for_another_stick_and_pole():
    p = Params()
    p.pole.diameter, p.stick.tube_diameter, p.stick.head_width = 32.0, 28.0, 60.0
    p.validate()
    _assert_all(verify.check_parts(p, list(A.STICK_PARTS)))
    _assert_all(verify.check_stick(p))
    assert A.stick_offset(p) >= 60.0 / 2 + base.nut_radius(base.socket(p), p)
