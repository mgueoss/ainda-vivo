use super::brain::{Brain, State, WithdrawalLook};
use crate::presence::motion;

/// Read-only interpretation of the action actually being performed.
#[derive(Clone, Copy, Debug)]
pub(super) enum Expression {
    Rest,
    Explore,
    Observe,
    Inspect,
    Search,
    Approach,
    Peek,
    Threaten,
    Brake,
    Acknowledge,
    Backstep,
    Withdraw,
    Hunt,
}

pub(super) fn action(brain: &Brain) -> Expression {
    if brain.hunt.active() {
        return Expression::Hunt;
    }
    match brain.state {
        State::Explore => Expression::Explore,
        State::Watch => Expression::Observe,
        State::Investigate => Expression::Inspect,
        State::Follow => Expression::Search,
        State::Approach => Expression::Approach,
        State::Peek => Expression::Peek,
        State::Threaten => Expression::Threaten,
        State::Retreat => match brain.withdrawal_look {
            WithdrawalLook::Brake(_) => Expression::Brake,
            WithdrawalLook::Holding(_) => Expression::Acknowledge,
            WithdrawalLook::Backstep(_) => Expression::Backstep,
            WithdrawalLook::Ready | WithdrawalLook::Leaving(_) => Expression::Withdraw,
        },
        State::Absent | State::Rest => Expression::Rest,
    }
}

pub(super) fn resolve(brain: &Brain) -> (u8, Option<f32>, f32) {
    use Expression::*;
    let expression = action(brain);
    let elapsed = brain.clock - brain.entered;
    let tracking = ((brain.head + 0.471) / 0.978).clamp(0.0, 1.0);
    let watch = (12, Some(tracking), 1.0);

    match expression {
        Hunt => brain.hunt.animation(brain.moving),
        Backstep if brain.moving > 0.01 => stride(brain.moving, 18, 0.42),
        Acknowledge | Backstep | Observe => watch,
        Withdraw
            if matches!(brain.withdrawal_look, WithdrawalLook::Leaving(_))
                && brain.moving <= 0.01 =>
        {
            watch
        }
        Peek if brain.goal.is_none() => (17, Some((elapsed * 0.44).min(0.51)), 1.0),
        Threaten if elapsed < 1.14 => (23, Some((elapsed / 1.14).min(1.0)), 1.0),
        Threaten if elapsed < 2.16 => (37, None, 1.0),
        Threaten => (32, Some(((elapsed - 2.16) / 1.22).clamp(0.0, 1.0)), 1.0),
        Approach if brain.moving > 0.01 => stride(brain.moving, 19, 0.31),
        Brake | Withdraw if brain.moving > 0.01 => stride(brain.moving, 13, 0.43),
        Search | Inspect | Explore | Peek if brain.moving > 0.01 => {
            if brain.moving > 0.66 {
                stride(brain.moving, 14, 1.12)
            } else {
                stride(brain.moving, 13, 0.43)
            }
        }
        Inspect | Search if brain.head.abs() > 0.1 => watch,
        _ => (motion::State::Idle.preferred_clip(), None, 1.0),
    }
}

fn stride(speed: f32, clip: u8, nominal: f32) -> (u8, Option<f32>, f32) {
    (clip, None, (speed / nominal).clamp(0.15, 2.4))
}

#[cfg(feature = "dev-lab")]
pub(super) fn legacy(brain: &Brain) -> (u8, Option<f32>, f32) {
    if brain.hunt.active() {
        return resolve(brain);
    }
    if brain.moving > 0.01 {
        let (clip, nominal) = if brain.state == State::Approach {
            (19, 0.31)
        } else if brain.moving > 0.66 {
            (14, 1.12)
        } else {
            (13, 0.43)
        };
        return stride(brain.moving, clip, nominal);
    }
    if matches!(brain.state, State::Watch)
        || matches!(brain.withdrawal_look, WithdrawalLook::Holding(_))
    {
        return (
            12,
            Some(((brain.head + 0.471) / 0.978).clamp(0.0, 1.0)),
            1.0,
        );
    }
    if matches!(brain.state, State::Peek | State::Threaten) {
        return resolve(brain);
    }
    (motion::State::Idle.preferred_clip(), None, 1.0)
}
