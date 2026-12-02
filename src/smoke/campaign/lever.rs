//! Optional first-person audit around the real rearm interaction.
use crate::{
    app::{LocalPlayer, Session},
    presence::observer::Campaign,
};
use bevy::math::Vec3Swizzles;
use std::fmt::Write;

const CLIP_LENGTH: f32 = 9.0;
const CLIP_FPS: f32 = 15.0;

pub(super) struct Check {
    pub muted: bool,
    pub pumps: bool,
    start: Option<f32>,
    frame: u32,
}

impl Check {
    pub(super) fn for_profile(profile: &str) -> Option<Self> {
        let (muted, pumps) = match profile {
            "alavanca" => (true, false),
            "alavanca-audio" => (false, false),
            "alavanca-retorno" => (true, true),
            "alavanca-retorno-audio" => (false, true),
            _ => return None,
        };
        Some(Self {
            muted,
            pumps,
            start: None,
            frame: 0,
        })
    }

    pub(super) fn start(&mut self, when: f32) {
        self.start = Some(when);
        self.frame = 0;
    }

    pub(super) fn sample(
        &mut self,
        actor: &Campaign,
        player: &LocalPlayer,
        session: &Session,
        report: &mut String,
        mut photo: impl FnMut(&str),
    ) {
        let Some(start) = self.start else { return };
        let time = session.elapsed - start;
        if time >= CLIP_LENGTH || time < self.frame as f32 / CLIP_FPS {
            return;
        }
        let _ = writeln!(
            report,
            "ALAVANCA frame={:04} t={time:.3}s game={:.3}s mute={} operator={:?} {}",
            self.frame,
            session.elapsed,
            self.muted,
            player.body.feet.xz(),
            actor.trace_encounter(player, session),
        );
        photo(&format!("alavanca-{:04}", self.frame));
        self.frame += 1;
    }
}
