use super::{
    Campaign, HUMAN, HuntCommand, Pose, State,
    hunt::{self, Contact, Cue, End, Hunt, Phase, Signal},
    point,
};
use crate::{
    app::{Comfort, LocalPlayer, Screen, Session, VERSION, awaken, restart},
    lab::{Action, Lab, Options, library::Catalog},
    presence::observer::Command,
    presence::{
        motion::{self, Limb},
        rig,
    },
};
use ainda_vivo_core::{
    reality::Reality,
    story::{Action as Mission, Phase as Progress},
};
use bevy::{
    animation::AnimatedBy,
    app::AppExit,
    prelude::*,
    render::view::screenshot::{Screenshot, save_to_disk},
};
use std::{fmt::Write as _, path::PathBuf};

#[derive(Resource)]
pub(crate) struct Check {
    frames: u32,
    ticks: u32,
    report: Option<PathBuf>,
    errors: Vec<&'static str>,
    captured: bool,
    captured_pose: Option<(Vec3, f32, f32, bool)>,
    clip: bool,
    labpeak: f32,
    feet: u32,
    hands: u32,
    contact_cue: u32,
    photo: bool,
    labphoto: bool,
    recorded: u32,
    supports: String,
}

impl Check {
    pub fn new() -> Self {
        let a: Vec<_> = std::env::args_os().collect();
        Self {
            frames: 0,
            ticks: 0,
            report: a
                .windows(2)
                .find(|p| p[0] == "--smoke-report")
                .map(|p| PathBuf::from(&p[1])),
            errors: vec![],
            captured: false,
            captured_pose: None,
            clip: false,
            labpeak: 0.,
            feet: 0,
            hands: 0,
            contact_cue: 0,
            photo: false,
            labphoto: false,
            recorded: 0,
            supports: String::from(
                "frame,clip,phase,limb,planted,root_x,root_z,yaw,bone_x,bone_y,bone_z\n",
            ),
        }
    }
    fn need(&mut self, ok: bool, label: &'static str) {
        if !ok {
            self.errors.push(label);
            error!("Caçada: {label}");
        }
    }
}

pub(crate) fn keys(check: Option<Res<Check>>, mut keys: ResMut<ButtonInput<KeyCode>>) {
    if let Some(check) = check {
        if matches!(check.frames, 518 | 2042) {
            keys.press(KeyCode::ControlLeft);
            keys.press(KeyCode::KeyI);
        } else if matches!(check.frames, 519 | 2043) {
            keys.release(KeyCode::ControlLeft);
            keys.release(KeyCode::KeyI);
        }
    }
}

fn capture(options: &Options, commands: &mut Commands, name: &str) {
    if let Some(dir) = &options.captures
        && std::fs::create_dir_all(dir).is_ok()
    {
        commands
            .spawn(Screenshot::primary_window())
            .observe(save_to_disk(dir.join(name)));
    }
}

#[derive(bevy::ecs::system::SystemParam)]
pub(crate) struct Scene<'w, 's> {
    session: ResMut<'w, Session>,
    player: ResMut<'w, LocalPlayer>,
    comfort: ResMut<'w, Comfort>,
    poses: Query<'w, 's, (&'static Pose, &'static Visibility)>,
    animators: Query<'w, 's, (Entity, &'static rig::Player)>,
    bones: Query<'w, 's, (&'static AnimatedBy, &'static Name, &'static GlobalTransform)>,
    signals: MessageReader<'w, 's, Signal>,
}

pub(crate) fn verify(
    check: ResMut<Check>,
    options: Res<Options>,
    catalog: Res<Catalog>,
    lab: Res<Lab>,
    mut campaign: ResMut<Campaign>,
    mut scene: Scene,
    (mut commands, mut actions, mut exit): (
        Commands,
        MessageWriter<Action>,
        MessageWriter<AppExit>,
    ),
) {
    let c = check.into_inner();
    c.ticks += 1;
    if catalog.number(28).is_none() && c.ticks < 900 {
        return;
    }
    if catalog.number(28).is_none() {
        c.need(false, "importação dos clipes");
        c.frames = 2054;
    }
    c.frames += 1;
    let f = c.frames;
    for signal in scene.signals.read() {
        if signal.lab {
            continue;
        }
        match signal.cue {
            Cue::Hand => c.hands += 1,
            Cue::Foot => c.feet += 1,
            Cue::Contact => c.contact_cue += 1,
            _ => {}
        }
    }
    c.clip |= scene
        .poses
        .iter()
        .any(|(pose, shown)| pose.clip == 28 && *shown != Visibility::Hidden);
    if f == 10 {
        restart(&mut scene.session, &mut scene.player, &mut scene.comfort);
        for action in [
            Mission::TakeFuse,
            Mission::InspectPump,
            Mission::RestorePower,
        ] {
            scene.session.act(action);
        }
    }
    if f == 42 {
        if let Some(nav) = &campaign.nav {
            let area = [0., 2.55, -2.55, 5.]
                .into_iter()
                .map(|x| (Vec2::new(x, -23.5), Vec2::new(x, -15.3)))
                .find(|&(a, b)| {
                    nav.clear_body(a, b, hunt::half_at(0.), true)
                        && nav.clear_body(a, b, HUMAN, true)
                });
            if let Some((from, to)) = area {
                let start = point(to).with_y(0.022);
                scene.player.body.feet = start;
                scene.player.body.previous_feet = start;
                scene.player.yaw = 0.;
                scene.player.pitch = -0.10;
                campaign.brain.spawn(from, 0.);
                campaign
                    .brain
                    .change(State::Threaten, "ensaio de navegação", 2.0, None);
                campaign.brain.hunt = Hunt::start(hunt::Tuning::default(), to, false);
                campaign.brain.hunt.guided = true;
            } else {
                c.need(false, "corredor real para contato");
            }
        } else {
            c.need(false, "mapa da Estação");
        }
    }
    if (48..485).contains(&f) {
        if options.record_motion && campaign.brain.hunt.active() {
            if f.is_multiple_of(4)
                && let Some(dir) = &options.captures
            {
                let dir = dir.join("estacao");
                if std::fs::create_dir_all(&dir).is_ok() {
                    commands
                        .spawn(Screenshot::primary_window())
                        .observe(save_to_disk(dir.join(format!("{:04}.png", c.recorded))));
                    c.recorded += 1;
                }
            }
            if let Some((entity, playback)) = scene.animators.iter().find(|(_, playback)| {
                scene
                    .poses
                    .get(playback.owner)
                    .is_ok_and(|(pose, visibility)| {
                        !pose.lab
                            && *visibility != Visibility::Hidden
                            && (23..=32).contains(&pose.clip)
                    })
            }) && let Some(clip) = catalog.clips().get(playback.clip)
            {
                let phase = motion::phase(playback.clock.time, clip.duration);
                let center = campaign.brain.pos;
                let yaw = campaign.brain.yaw;
                for (by, name, transform) in &scene.bones {
                    if by.0 == entity
                        && let Some(limb) = Limb::ALL
                            .into_iter()
                            .find(|limb| name.as_str() == limb.joint())
                    {
                        let anchor = transform.translation();
                        let clip_id = &clip.label[..2];
                        let planted = u8::from(clip.motion.grounded(limb, phase));
                        let _ = writeln!(
                            c.supports,
                            "{f},{clip_id},{phase:.5},{limb:?},{planted},{:.5},{:.5},{yaw:.5},{:.5},{:.5},{:.5}",
                            center.x, center.y, anchor.x, anchor.y, anchor.z
                        );
                    }
                }
            }
        }
        let body = &scene.player;
        let current = (
            body.body.feet,
            body.yaw,
            body.pitch,
            scene.comfort.flashlight,
        );
        if scene.session.expedition.observer().reality() == Reality::False && !c.captured {
            c.need(
                c.captured_pose.is_some_and(|old| {
                    old.0.distance(current.0) < 0.004
                        && old.1 == current.1
                        && old.2 == current.2
                        && old.3 == current.3
                }),
                "captura mantém posição, câmera e lanterna",
            );
            c.need(
                scene.session.expedition.truth().phase() == Progress::Return
                    && scene.session.expedition.view().phase() == Progress::Return
                    && scene.session.screen == Screen::Playing
                    && scene.session.hunt_effect.tape(scene.session.elapsed) == 0.0,
                "captura em jogo mantém missão e apresentação",
            );
            c.captured = true;
        }
        c.captured_pose = Some(current);
        if campaign.brain.hunt.phase == Phase::Run && campaign.brain.hunt.age > 0.85 && !c.photo {
            capture(&options, &mut commands, "01-cacada-na-estacao.png");
            c.photo = true;
        }
    }
    if let Some(active) = &lab.active {
        let b = &active.observer.brain;
        if (540..900).contains(&f) {
            c.labpeak = c.labpeak.max(b.hunt.peak);
            if b.hunt.phase == Phase::Run && b.hunt.age > 1.05 && !c.labphoto {
                capture(&options, &mut commands, "02-cacada-livre.png");
                c.labphoto = true;
            }
        }
    }
    match f {
        485 => {
            c.need(
                c.captured && c.feet > 0 && c.hands > 0 && c.contact_cue == 0 && c.clip,
                "contato silencioso e marcadores da corrida real",
            );
            scene.session.screen = Screen::Paused;
            scene.session.wake_confirmation = true;
            awaken(&mut scene.session, &mut scene.player);
            c.need(
                scene.session.screen == Screen::Playing
                    && scene.session.expedition.observer().reality() == Reality::Real
                    && !scene.session.expedition.can_capture()
                    && scene.session.expedition.truth().phase() == Progress::Return,
                "Despertar retorna ao ponto real e impede nova captura",
            );
        }
        540 => {
            c.need(lab.active.is_some(), "Ctrl+I");
            actions.write(Action::Hunt(HuntCommand::Result(Some(
                Contact::Disorientation,
            ))));
            actions.write(Action::Hunt(HuntCommand::Start));
        }
        885 => {
            c.need(
                lab.active
                    .as_ref()
                    .is_some_and(|a| a.observer.hunt.last == Some(Contact::Disorientation)),
                "Caçada livre chega ao contato configurado",
            );
            c.need(
                c.labpeak > 4.5,
                "passada intensa supera corrida humana no trecho reto",
            );
            actions.write(Action::Hunt(HuntCommand::Bluff));
        }
        1020 => {
            c.need(
                lab.active
                    .as_ref()
                    .is_some_and(|a| a.observer.brain.hunt.end == Some(End::Bluff)),
                "ameaça desiste após a preparação",
            );
            actions.write(Action::Hunt(HuntCommand::DoorTrial));
        }
        1172 => {
            actions.write(Action::Observer(Command::Door));
        }
        1324 => {
            c.need(
                lab.active.as_ref().is_some_and(|a| {
                    let hunt = &a.observer.brain.hunt;
                    a.observer.closed
                        && a.observer.brain.pos.y < -9.75
                        && hunt.result.is_none()
                        && (matches!(hunt.end, Some(End::Lost | End::Route))
                            || matches!(
                                hunt.strategy,
                                hunt::Strategy::LocalSearch | hunt::Strategy::SectorSearch
                            ))
                }),
                "porta bloqueia contato e permite busca localizada",
            );
            capture(&options, &mut commands, "03-busca-com-porta-fechada.png");
        }
        1980 => {
            c.need(
                lab.active.as_ref().is_some_and(|a| {
                    let hunt = &a.observer.brain.hunt;
                    a.observer.closed
                        && hunt.finished
                        && matches!(hunt.end, Some(End::Lost | End::Route | End::Time))
                        && hunt.result.is_none()
                }),
                "a busca diante da porta fechada termina dentro do orçamento",
            );
            actions.write(Action::Hunt(HuntCommand::Result(Some(Contact::Capture))));
            actions.write(Action::Hunt(HuntCommand::Rehearse));
        }
        2016 => {
            c.need(
                lab.active.as_ref().is_some_and(|a| {
                    a.observer.hunt.session.expedition.observer().reality() == Reality::False
                }) && scene.session.expedition.observer().reality() == Reality::Real,
                "captura do Lab isolada",
            );
        }
        2055 => {
            c.need(
                lab.active.is_none()
                    && scene.session.expedition.truth().phase() == Progress::Return,
                "retorno do Lab preservou missão",
            );
            if options.record_motion
                && let Some(path) = &c.report
            {
                let supports =
                    std::fs::write(path.with_extension("apoios.csv"), &c.supports).is_ok();
                c.need(
                    supports && c.recorded > 30 && c.supports.lines().count() > 100,
                    "gravação em primeira pessoa e amostras de apoios reais",
                );
            }
            let pass = c.errors.is_empty();
            let report = format!(
                "AINDA VIVO v{VERSION}\nCaçada Windows: {}\nQuadros: {f}\nPico no Lab: {:.3} m/s\nMarcadores em campanha: {} mãos, {} pés\nFalhas: {:?}\n",
                if pass { "PASS" } else { "FAIL" },
                c.labpeak,
                c.hands,
                c.feet,
                c.errors
            );
            info!("{report}");
            if let Some(path) = &c.report
                && let Err(error) = std::fs::write(path, report)
            {
                error!("{error}");
                exit.write(AppExit::error());
                return;
            }
            exit.write(if pass {
                AppExit::Success
            } else {
                AppExit::error()
            });
        }
        _ => {}
    }
}
