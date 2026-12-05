//! Posting cadence rules per TikTok account (`domain/cadence.py`).

use std::num::NonZeroU32;

use jiff::{SignedDuration, Timestamp};

/// Python's `timedelta(days=1)`: exactly 24 hours, whatever the calendar says.
const DAY: SignedDuration = SignedDuration::from_hours(24);

/// At most `max_per_day` posts in any rolling 24 h, spaced `min_spacing` apart.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CadencePolicy {
    max_per_day: NonZeroU32,
    min_spacing: SignedDuration,
}

impl Default for CadencePolicy {
    fn default() -> Self {
        Self {
            max_per_day: NonZeroU32::MIN.saturating_add(5),
            min_spacing: SignedDuration::from_mins(90),
        }
    }
}

impl CadencePolicy {
    /// `max_per_day` is at least 1: the settings refuse 0 (`publishing.max_per_day`, 1 to 50).
    #[must_use]
    pub fn new(max_per_day: NonZeroU32, min_spacing: SignedDuration) -> Self {
        Self {
            max_per_day,
            min_spacing,
        }
    }

    /// Earliest time a new post is allowed, given previous publish times.
    #[must_use]
    pub fn next_allowed_at(&self, published_at: &[Timestamp], now: Timestamp) -> Timestamp {
        let day_ago = now - DAY;
        let mut recent: Vec<Timestamp> = published_at
            .iter()
            .copied()
            .filter(|t| *t > day_ago)
            .collect();
        recent.sort_unstable();
        let mut allowed = now;
        if let Some(last) = recent.last() {
            allowed = allowed.max(*last + self.min_spacing);
        }
        let cap = usize::try_from(self.max_per_day.get()).unwrap_or(usize::MAX);
        if recent.len() >= cap {
            // Python's `recent[-max_per_day]`: the oldest post that still counts against the cap.
            allowed = allowed.max(recent[recent.len() - cap] + DAY);
        }
        allowed
    }

    #[must_use]
    pub fn can_post(&self, published_at: &[Timestamp], now: Timestamp) -> bool {
        self.next_allowed_at(published_at, now) <= now
    }
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/test_domain.py::TestCadence`.
    use super::*;

    fn now() -> Timestamp {
        "2026-01-01T12:00:00Z".parse().expect("a valid time")
    }

    fn per_day(n: u32) -> NonZeroU32 {
        NonZeroU32::new(n).expect("at least one post a day")
    }

    #[test]
    fn spacing_blocks_until_elapsed() {
        let policy = CadencePolicy::new(per_day(6), SignedDuration::from_mins(90));
        let last = [now() - SignedDuration::from_mins(30)];
        assert!(!policy.can_post(&last, now()));
        assert_eq!(
            policy.next_allowed_at(&last, now()),
            now() + SignedDuration::from_mins(60)
        );
    }

    #[test]
    fn daily_cap_uses_rolling_24h() {
        let policy = CadencePolicy::new(per_day(2), SignedDuration::from_mins(1));
        let times = [
            now() - SignedDuration::from_hours(20),
            now() - SignedDuration::from_hours(2),
        ];
        assert_eq!(policy.next_allowed_at(&times, now()), times[0] + DAY);
    }

    #[test]
    fn old_posts_are_ignored() {
        let policy = CadencePolicy::new(per_day(1), SignedDuration::from_mins(90));
        assert!(policy.can_post(&[now() - SignedDuration::from_hours(48)], now()));
    }

    #[test]
    fn unsorted_input_counts_the_oldest_recent_post_against_the_cap() {
        let policy = CadencePolicy::new(per_day(2), SignedDuration::from_mins(1));
        let times = [
            now() - SignedDuration::from_hours(2),
            now() - SignedDuration::from_hours(30),
            now() - SignedDuration::from_hours(20),
        ];
        assert_eq!(
            policy.next_allowed_at(&times, now()),
            now() - SignedDuration::from_hours(20) + DAY
        );
    }

    #[test]
    fn the_default_matches_python() {
        assert_eq!(
            CadencePolicy::default(),
            CadencePolicy::new(per_day(6), SignedDuration::from_mins(90))
        );
    }
}
