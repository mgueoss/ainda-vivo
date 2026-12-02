//! Native motion capture using dynamic Instinct presets in the existing lab.
use super::{
    Lab, Options,
    library::Catalog,
    settings::{Config, Preset},
};
use crate::presence::observer::{self, Command, InstinctCase, State};
use bevy::{
    app::AppExit,
    prelude::*,
    render::view::screenshot::{Screenshot, save_to_disk},
};
use std::fmt::Write;

const TAKE: u32 = 300;
const SAMPLES: [(InstinctCase, f32, Preset, f32); 6] = [
    (InstinctCase::Facing, 7., Preset::Station, 0.),
    (InstinctCase::Closing, 7., Preset::Torch, 0.),
    (InstinctCase::Withdraw, 2., Preset::Torch, 0.),
    (InstinctCase::Withdraw, 5., Preset::Station, 0.),
    (InstinctCase::Withdraw, 10., Preset::Torch, 0.),
    (InstinctCase::Withdraw, 15., Preset::Station, 0.39),
];

#[derive(Default, Resource)]
pub(super) struct Check {
    frames: u32,
    began: bool,
    saw_watch: bool,
    saw_withdraw: bool,
    last: Option<(State, bool, u8, &'static str)>,
    trace: String,
}

pub(super) fn keys(check: Res<Check>, mut keys: ResMut<ButtonInput<KeyCode>>) {
    match check.frames {
        1 => {
            keys.press(KeyCode::ControlLeft);
            keys.press(KeyCode::KeyI);
        }
        2 => {
            keys.release(KeyCode::ControlLeft);
            keys.release(KeyCode::KeyI);
        }
        _ => {}
    }
}

#[allow(
    clippy::too_many_arguments,
    reason = "Native test observes isolated resources"
)]
pub(super) fn verify(
    mut check: ResMut<Check>,
    catalog: Res<Catalog>,
    options: Res<Options>,
    mut comfort: ResMut<crate::app::Comfort>,
    mut lab: ResMut<Lab>,
    mut config: ResMut<Config>,
    mut commands: Commands,
    mut exit: MessageWriter<AppExit>,
) {
    comfort.vsync = false;

    if !check.began && catalog.number(18).is_some() && check.frames > 12 {
        check.began = true;
        check.frames = 24;
    }
    check.frames += 1;
    if check.frames >= 900 && !check.began {
        exit.write(AppExit::error());
        return;
    }
    if !check.began || check.frames < 25 {
        return;
    }
    let n = check.frames - 25;
    let take = (n / TAKE) as usize;
    let within = n % TAKE;
    let Some((case, distance, light, yaw)) = SAMPLES.get(take).copied() else {
        let passed = check.saw_watch && check.saw_withdraw;
        let report = format!(
            "AINDA VIVO {}\nInstinto gráfico: {}\n{}",
            crate::app::VERSION,
            if passed { "PASS" } else { "FAIL" },
            check.trace
        );
        let args: Vec<_> = std::env::args_os().collect();
        let saved = args
            .windows(2)
            .find(|pair| pair[0] == "--smoke-report")
            .is_none_or(|pair| std::fs::write(&pair[1], &report).is_ok());
        info!("{report}");
        exit.write(if passed && saved {
            AppExit::Success
        } else {
            AppExit::error()
        });
        return;
    };
    let Some(active) = &mut lab.active else {
        error!("Instinto: Dev Lab indisponível");
        exit.write(AppExit::error());
        return;
    };
    if within == 0 {
        observer::command(active, &mut config, Command::Instinct(case));
        config.hidden = true;
        active.observer.guides = false;
        config.lighting = light.into();
        config.lens.position[2] = -12.4 + distance;
        config.lens.yaw = yaw;
        active.reset_view(&config.lens);
        check.last = None;
    }
    let sample = active.observer.instinct_sample();
    if check.last != Some(sample) {
        check.last = Some(sample);
        let _ = writeln!(
            check.trace,
            "take={} caso={case:?} m={distance:.1} frame={within} {sample:?}",
            take + 1
        );
    }
    check.saw_watch |= take < 2 && sample.0 == State::Watch && sample.1 && sample.2 == 12;
    check.saw_withdraw |= take >= 2 && sample.0 == State::Retreat && sample.2 == 18;
    if within.is_multiple_of(4)
        && (4..=296).contains(&within)
        && let Some(path) = &options.captures
        && std::fs::create_dir_all(path).is_ok()
    {
        commands
            .spawn(Screenshot::primary_window())
            .observe(save_to_disk(path.join(format!(
                "t{}-{:04}.png",
                take + 1,
                within / 4 - 1
            ))));
    }
}
