//! Posting cadence rules per TikTok account (`domain/cadence.py`).

use std::num::NonZeroU32;

use chrono::{DateTime, TimeDelta, Utc};

/// At most `max_per_day` posts in any rolling 24 h, spaced `min_spacing` apart.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CadencePolicy {
    max_per_day: NonZeroU32,
    min_spacing: TimeDelta,
}

impl Default for CadencePolicy {
    fn default() -> Self {
        Self {
            max_per_day: NonZeroU32::MIN.saturating_add(5),
            min_spacing: TimeDelta::minutes(90),
        }
    }
}

impl CadencePolicy {
    /// `max_per_day` is at least 1: the settings refuse 0 (`publishing.max_per_day`, 1 to 50).
    #[must_use]
    pub fn new(max_per_day: NonZeroU32, min_spacing: TimeDelta) -> Self {
        Self {
            max_per_day,
            min_spacing,
        }
    }

    /// Earliest time a new post is allowed, given previous publish times.
    #[must_use]
    pub fn next_allowed_at(
        &self,
        published_at: &[DateTime<Utc>],
        now: DateTime<Utc>,
    ) -> DateTime<Utc> {
        let day_ago = now - TimeDelta::days(1);
        let mut recent: Vec<DateTime<Utc>> = published_at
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
            allowed = allowed.max(recent[recent.len() - cap] + TimeDelta::days(1));
        }
        allowed
    }

    #[must_use]
    pub fn can_post(&self, published_at: &[DateTime<Utc>], now: DateTime<Utc>) -> bool {
        self.next_allowed_at(published_at, now) <= now
    }
}

#[cfg(test)]
mod tests {
    //! Translated from `tests/unit/test_domain.py::TestCadence`.
    use super::*;
    use chrono::TimeZone;

    fn now() -> DateTime<Utc> {
        Utc.with_ymd_and_hms(2026, 1, 1, 12, 0, 0)
            .single()
            .expect("a valid time")
    }

    fn per_day(n: u32) -> NonZeroU32 {
        NonZeroU32::new(n).expect("at least one post a day")
    }

    #[test]
    fn spacing_blocks_until_elapsed() {
        let policy = CadencePolicy::new(per_day(6), TimeDelta::minutes(90));
        let last = [now() - TimeDelta::minutes(30)];
        assert!(!policy.can_post(&last, now()));
        assert_eq!(
            policy.next_allowed_at(&last, now()),
            now() + TimeDelta::minutes(60)
        );
    }

    #[test]
    fn daily_cap_uses_rolling_24h() {
        let policy = CadencePolicy::new(per_day(2), TimeDelta::minutes(1));
        let times = [now() - TimeDelta::hours(20), now() - TimeDelta::hours(2)];
        assert_eq!(
            policy.next_allowed_at(&times, now()),
            times[0] + TimeDelta::days(1)
        );
    }

    #[test]
    fn old_posts_are_ignored() {
        let policy = CadencePolicy::new(per_day(1), TimeDelta::minutes(90));
        assert!(policy.can_post(&[now() - TimeDelta::days(2)], now()));
    }

    #[test]
    fn unsorted_input_counts_the_oldest_recent_post_against_the_cap() {
        let policy = CadencePolicy::new(per_day(2), TimeDelta::minutes(1));
        let times = [
            now() - TimeDelta::hours(2),
            now() - TimeDelta::hours(30),
            now() - TimeDelta::hours(20),
        ];
        assert_eq!(
            policy.next_allowed_at(&times, now()),
            now() - TimeDelta::hours(20) + TimeDelta::days(1)
        );
    }

    #[test]
    fn the_default_matches_python() {
        assert_eq!(
            CadencePolicy::default(),
            CadencePolicy::new(per_day(6), TimeDelta::minutes(90))
        );
    }
}
