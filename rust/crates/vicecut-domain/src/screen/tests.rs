//! Translated from `python/tests/unit/domain/test_screen.py`.

use super::*;

fn area(x: f64, y: f64, w: f64, h: f64) -> ScreenArea {
    ScreenArea::new(x, y, w, h).expect("inside the frame")
}

fn report(confidence: f64, is_target_game: bool, action: Option<i64>) -> SceneReportFields {
    SceneReportFields {
        game: "GTA 6".into(),
        is_target_game,
        confidence,
        description: String::new(),
        action,
    }
}

const FULL_HD: FrameSize = FrameSize {
    width: 1920,
    height: 1080,
};

#[test]
fn an_area_is_a_share_of_the_frame() {
    let pixels = Pixels {
        x: 480,
        y: 270,
        w: 960,
        h: 540,
    };
    let shared = ScreenArea::of_pixels(pixels, FULL_HD).expect("inside the frame");
    assert_eq!(shared, area(0.25, 0.25, 0.5, 0.5));
    assert_eq!(shared.centre(), (0.5, 0.5));
}

#[test]
fn it_maps_back_onto_any_frame_size() {
    let hd = FrameSize {
        width: 1280,
        height: 720,
    };
    let expected = Pixels {
        x: 320,
        y: 180,
        w: 640,
        h: 360,
    };
    assert_eq!(area(0.25, 0.25, 0.5, 0.5).pixels(hd), expected);
}

#[test]
fn it_stays_inside_the_frame() {
    for (x, y, w, h) in [
        (-0.1, 0.0, 0.5, 0.5),
        (0.6, 0.0, 0.5, 0.5),
        (0.0, 0.0, 0.0, 0.5),
        (0.0, 0.8, 0.1, 0.3),
    ] {
        assert!(ScreenArea::new(x, y, w, h).is_err(), "{x} {y} {w} {h}");
    }
}

#[test]
fn a_frame_without_pixels_is_refused() {
    let empty = FrameSize {
        width: 0,
        height: 1080,
    };
    let pixels = Pixels {
        x: 0,
        y: 0,
        w: 1,
        h: 1,
    };
    assert!(ScreenArea::of_pixels(pixels, empty).is_err());
}

#[test]
fn it_knows_what_it_holds() {
    let bounds = area(0.0, 0.3, 0.2, 0.3);
    assert!(bounds.holds((0.1, 0.4)) && !bounds.holds((0.5, 0.4)));
}

#[test]
fn the_face_is_inside_the_webcam() {
    let bounds = area(0.0, 0.3, 0.2, 0.3);
    let webcam = Webcam::new(bounds, area(0.05, 0.35, 0.05, 0.08)).expect("a face inside");
    assert_eq!(webcam.bounds(), bounds);
    assert!(Webcam::new(bounds, area(0.6, 0.35, 0.05, 0.08)).is_err());
}

#[test]
fn only_a_confident_no_counts_as_another_game() {
    let shows = |fields| {
        SceneReport::try_from(fields)
            .expect("valid")
            .shows_other_game()
    };
    assert!(shows(report(0.95, false, None)));
    assert!(!shows(report(MIN_GAME_CONFIDENCE - 0.1, false, None)));
    assert!(!shows(report(0.9, true, None)));
}

#[test]
fn the_confidence_is_a_share_and_the_action_is_on_a_ten_point_scale() {
    assert!(SceneReport::try_from(report(1.5, true, None)).is_err());
    let rated = SceneReport::try_from(report(0.9, true, Some(9))).expect("valid");
    assert_eq!(rated.fields().action, Some(9));
    assert!(SceneReport::try_from(report(0.9, true, Some(11))).is_err());
}
