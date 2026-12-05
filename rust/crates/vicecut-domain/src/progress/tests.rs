//! Translated from `python/tests/unit/domain/test_progress.py`. The JSON round trip waits for
//! `progress_codec` (wave 2); the hypothesis property becomes a loop over seeded random runs.

use super::*;

fn t0() -> Timestamp {
    "2026-11-22T12:00:00Z".parse().expect("a valid time")
}

fn fresh() -> JobProgress {
    let plan = [plan("a", 1.0), plan("b", 3.0), plan("c", 6.0)];
    JobProgress::planned(&plan, t0()).expect("distinct keys")
}

fn plan(key: &str, weight: f64) -> StagePlan {
    StagePlan::new(key, weight).expect("a valid plan")
}

fn stage(progress: &JobProgress, key: &str) -> StageProgress {
    progress.stage(key).expect("a known stage").clone()
}

fn running() -> StageProgress {
    StageProgress::new("x", 1.0)
        .expect("valid")
        .started("")
        .expect("pending")
}

#[test]
fn overall_is_the_weighted_mean() -> Result<(), DomainError> {
    let progress = fresh().entering("a", "x", t0())?;
    let progress = progress.with_stage(stage(&progress, "a").finished(), t0());
    let progress = progress.entering("b", "", t0())?;
    let b = stage(&progress, "b").advanced(Some(0.5), None, None);
    let progress = progress.with_stage(b, t0());
    assert!((progress.overall() - (1.0 * 1.0 + 3.0 * 0.5) / 10.0).abs() < 1e-12);
    Ok(())
}

#[test]
fn skipping_a_stage_shares_its_weight_out_again() -> Result<(), DomainError> {
    let progress = fresh();
    let progress = progress.with_stage(stage(&progress, "c").skipped()?, t0());
    let progress = progress.with_stage(stage(&progress, "a").finished(), t0());
    assert!(
        (progress.overall() - 0.25).abs() < 1e-12,
        "a (1) of a + b (1 + 3)"
    );
    assert_eq!(stage(&progress, "c").status(), StageStatus::Skipped);
    Ok(())
}

#[test]
fn only_a_pending_stage_can_be_skipped() -> Result<(), DomainError> {
    let progress = fresh().entering("a", "", t0())?;
    let error = stage(&progress, "a").skipped().err();
    let message = "only a pending stage can be skipped, a is running";
    assert_eq!(error, Some(DomainError::Invariant(message.into())));
    Ok(())
}

#[test]
fn a_stage_never_goes_backwards() {
    let stage = running()
        .advanced(Some(0.6), None, None)
        .advanced(Some(0.2), None, None);
    assert_eq!(stage.fraction(), 0.6);
    assert_eq!(
        stage.advanced(Some(5.0), None, None).fraction(),
        1.0,
        "clamped"
    );
    assert_eq!(stage.advanced(Some(f64::NAN), None, None).fraction(), 0.6);
}

#[test]
fn items_set_the_fraction_and_total_never_drops_below_done() -> Result<(), DomainError> {
    let stage = running().with_items(2, Some(5))?;
    assert!((stage.fraction() - 0.4).abs() < 1e-12);
    assert_eq!(stage.with_items(6, Some(5))?.items_total(), Some(6));
    assert!(
        stage.with_items(-1, None).is_err(),
        "a negative count is refused"
    );
    Ok(())
}

#[test]
fn a_finished_stage_cannot_start_again() {
    let done = running().finished();
    let error = done.started("").err();
    assert_eq!(
        error,
        Some(DomainError::Invariant("stage x is already done".into()))
    );
}

#[test]
fn completed_settles_every_stage() -> Result<(), DomainError> {
    let progress = fresh().entering("a", "", t0())?.entering("b", "", t0())?;
    let done = progress.completed(t0());
    let statuses: Vec<StageStatus> = done.stages().iter().map(StageProgress::status).collect();
    let expected = [StageStatus::Done, StageStatus::Done, StageStatus::Skipped];
    assert_eq!(statuses, expected);
    assert_eq!(done.overall(), 1.0);
    assert_eq!(done.current_stage(), None);
    assert_eq!(done.eta_s(), Some(0.0));
    Ok(())
}

#[test]
fn failing_marks_the_current_stage_or_the_first_pending_one() -> Result<(), DomainError> {
    let failed = fresh()
        .entering("b", "", t0())?
        .failing("interrupted", t0());
    assert_eq!(stage(&failed, "b").status(), StageStatus::Failed);
    assert_eq!(stage(&failed, "b").error(), Some("interrupted"));
    let never_started = fresh().failing("boom", t0());
    assert_eq!(stage(&never_started, "a").status(), StageStatus::Failed);
    Ok(())
}

#[test]
fn duplicate_keys_and_unknown_current_stage_are_rejected() -> Result<(), DomainError> {
    let twice = JobProgress::planned(&[plan("a", 1.0), plan("a", 1.0)], t0()).err();
    assert_eq!(
        twice,
        Some(DomainError::Invariant("duplicate stage key".into()))
    );
    let unknown = JobProgress::try_from(JobProgressFields {
        current_stage: Some("zzz".into()),
        ..JobProgressFields::new(vec![StageProgress::new("a", 1.0)?], t0(), t0())
    })
    .err();
    let message = "unknown current stage zzz";
    assert_eq!(unknown, Some(DomainError::Invariant(message.into())));
    Ok(())
}

#[test]
fn progress_time_fields_are_kept_as_given() -> Result<(), DomainError> {
    let later = t0() + jiff::SignedDuration::from_secs(3);
    let progress = fresh().entering("a", "", later)?;
    assert_eq!(
        (progress.started_at(), progress.updated_at()),
        (t0(), later)
    );
    Ok(())
}

#[test]
fn metrics_compare_like_a_python_dict() {
    let pairs = |p: &[(&str, f64)]| Metrics::from_pairs(p.iter().map(|&(k, v)| (k.into(), v)));
    let a = pairs(&[("bytes_done", 3.0), ("speed_x", 2.5)]);
    assert_eq!(
        a,
        pairs(&[("speed_x", 2.5), ("bytes_done", 3.0)]),
        "order does not matter"
    );
    let repeated = pairs(&[("a", 1.0), ("b", 2.0), ("a", 3.0)]);
    let kept: Vec<(&str, f64)> = repeated.iter().collect();
    assert_eq!(
        kept,
        [("a", 3.0), ("b", 2.0)],
        "the first place, the last value"
    );
}

/// A small seeded generator, so the random runs are the same on every machine.
struct Runs(u64);

impl Runs {
    fn next(&mut self, below: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0 % below
    }
}

fn apply(
    progress: &JobProgress,
    key: &str,
    op: u64,
    value: f64,
) -> Result<JobProgress, DomainError> {
    let stage = stage(progress, key);
    let at = t0();
    Ok(match op {
        0 if stage.status() == StageStatus::Running => {
            progress.with_stage(stage.advanced(Some(value), None, None), at)
        }
        1 if stage.status() != StageStatus::Skipped => progress.with_stage(stage.finished(), at),
        2 => progress.with_stage(stage.skipped()?, at),
        3 => progress.entering(key, "", at)?,
        _ => progress.clone(),
    })
}

#[test]
fn overall_stays_in_range_and_never_decreases() {
    let mut runs = Runs(2026);
    for _ in 0..500 {
        let (mut progress, mut last) = (fresh(), 0.0);
        for _ in 0..runs.next(41) {
            let key = ["a", "b", "c"][usize::try_from(runs.next(3)).unwrap_or(0)];
            let value = -0.5 + f64::from(u32::try_from(runs.next(2001)).unwrap_or(0)) / 1000.0;
            // An invalid transition is refused; the state is unchanged.
            progress = apply(&progress, key, runs.next(4), value).unwrap_or(progress);
            let overall = progress.overall();
            assert!((0.0..=1.0).contains(&overall));
            assert!(overall >= last - 1e-9);
            last = overall;
        }
    }
}
