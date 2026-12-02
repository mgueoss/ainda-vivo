use super::{
    Brain, Campaign, Footstep, Frame, HUMAN, Nav, Noise, Portal, Pose, State, Tuning, View, Zone,
    forward, point, presentation,
};
use super::{
    hunt,
    hunt_lab::{HuntCommand, HuntLab, hunt_command},
    scenario::{self, Bot, BotStyle},
    strategy::{Delivery, Illusion, Kind},
};
use crate::{
    app::Session,
    atmosphere::{
        director::Director,
        sound::presence_audio::{Category, Family, Request},
    },
    lab::{
        Active, Lab, Options,
        library::Catalog,
        room,
        settings::{Config, Tab},
    },
};
use ainda_vivo_core::collision::Aabb;
use bevy::{
    camera::visibility::{NoFrustumCulling, RenderLayers},
    prelude::*,
};

const HOME: Vec2 = Vec2::new(4.55, -12.55);
const TARGETS: [Vec2; 6] = [
    Vec2::new(4.63, -6.55),
    Vec2::new(4.75, -11.4),
    Vec2::new(6.88, -4.9),
    Vec2::new(-3.4, -1.8),
    Vec2::new(-6.6, -10.0),
    Vec2::new(7.15, -16.0),
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Knob {
    Fov,
    Range,
    Hearing,
    Speed,
    Watch,
    Investigate,
    Approach,
}

impl Knob {
    pub const ALL: [(Self, &'static str, f32); 7] = [
        (Self::Fov, "Campo de visão", 10.0),
        (Self::Range, "Alcance visual", 2.0),
        (Self::Hearing, "Audição", 0.2),
        (Self::Speed, "Movimento", 0.2),
        (Self::Watch, "Observar", 1.0),
        (Self::Investigate, "Investigar", 1.0),
        (Self::Approach, "Distância mínima", 0.5),
    ];

    fn setting(self, tuning: &mut Tuning) -> (&mut f32, f32, f32, &'static str) {
        match self {
            Self::Fov => (&mut tuning.fov, 35., 165., "°"),
            Self::Range => (&mut tuning.range, 4., 32., " m"),
            Self::Hearing => (&mut tuning.hearing, 0., 2.5, "×"),
            Self::Speed => (&mut tuning.speed, 0.2, 2.5, "×"),
            Self::Watch => (&mut tuning.watching, 1.0, 20.0, " s"),
            Self::Investigate => (&mut tuning.investigation, 2.0, 22.0, " s"),
            Self::Approach => (&mut tuning.approach, 3.0, 12.0, " m"),
        }
    }

    pub fn value(self, mut current: Tuning) -> String {
        let (v, _, _, unit) = self.setting(&mut current);
        format!("{v:.1}{unit}")
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Command {
    Enable,
    Pause,
    Reset,
    Automatic,
    Door,
    Guides,
    Target,
    Noise,
    Select(State),
    Adjust(Knob, f32),
    Step,
    ClearMemory,
    NextSeed,
    Replay,
    Obstacle,
    Bot(BotStyle),
    StopBot,
    Strategic,
    Force(Kind),
    StrategyDirector,
    Reaction,
    Instinct(InstinctCase),
    LegacyPose,
    Matrix,
    Export,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum InstinctCase {
    Facing,
    Closing,
    Watching,
    Withdraw,
    LookAway,
    Revisit,
    Reencounter,
}

impl InstinctCase {
    pub const ALL: [(Self, &'static str); 7] = [
        (Self::Facing, "Frontal"),
        (Self::Closing, "Aproximação"),
        (Self::Watching, "Olhar prolongado"),
        (Self::Withdraw, "Retirada"),
        (Self::LookAway, "Virar de costas"),
        (Self::Revisit, "Investigação"),
        (Self::Reencounter, "Reencontro"),
    ];
}

#[derive(Default, Clone, Copy, Debug)]
enum Reaction {
    #[default]
    Live,
    Toward,
    Ignore,
    Away,
}

#[derive(Default)]
pub struct TestLab {
    pub enabled: bool,
    pub paused: bool,
    pub automatic: bool,
    pub closed: bool,
    pub guides: bool,
    pub target: usize,
    pub brain: Brain,
    pub tuning: Tuning,
    pub hunt: HuntLab,
    pub(super) seed: Option<u32>,
    pub(super) bot: Option<Bot>,
    pub(crate) obstacle: bool,
    pub(crate) result: Option<String>,
    stage: Option<Stage>,
    nav: Option<Nav>,
    pulse: Option<Noise>,
    footstep: Footstep,
    blocked_door: bool,
    single_step: bool,
    export: bool,
    report: String,
    pub(crate) block_director: bool,
    reaction: Reaction,
    simulated: Option<(Vec2, Vec2)>,
    instinct: Option<InstinctCase>,
    instinct_started: bool,
    pub(crate) legacy_pose: bool,
}

struct Stage {
    root: Entity,
    actor: Entity,
    gate: Entity,
    crate_model: Entity,
    guides: Entity,
    lines: [Handle<Mesh>; 2],
    revision: u32,
}

fn gate() -> Aabb {
    Aabb::from_center_size(Vec3::new(4.60, 1.275, -9.0), Vec3::new(2.50, 2.55, 0.22))
}

fn movable_crate() -> Aabb {
    Aabb::from_center_size(Vec3::new(-6.18, 0.92, -7.12), Vec3::new(1.28, 1.84, 0.84))
}

fn reset_brain(brain: &mut Brain, seed: Option<u32>) {
    *brain = Brain::seeded(seed.unwrap_or(70146));
    brain.spawn(HOME, 0.0);
}

impl TestLab {
    pub(crate) fn instinct_sample(&self) -> (State, bool, u8, &'static str) {
        let b = &self.brain;
        (
            b.state,
            b.visible,
            presentation(b, true, false).clip,
            b.reason,
        )
    }

    pub(crate) fn strategic_enabled(&self) -> bool {
        self.brain.mind.enabled
    }
    pub(crate) fn with_seed(seed: Option<u32>) -> Self {
        Self { seed, ..default() }
    }

    pub(crate) fn bot_running(&self) -> bool {
        self.bot.is_some()
    }

    pub(crate) fn remove_obstacle(&mut self, solids: &mut Vec<Aabb>) {
        if self.obstacle {
            remove_obstacle(solids);
            self.obstacle = false;
            self.nav = None;
        }
    }

    pub fn dispose(&mut self, commands: &mut Commands) {
        if let Some(stage) = self.stage.take() {
            commands.entity(stage.root).despawn();
        }
    }

    pub fn solid(&self) -> Option<Aabb> {
        (self.enabled && self.closed).then(gate)
    }

    pub fn diagnostics(&self) -> String {
        let b = &self.brain;
        if !self.enabled {
            return "Ative o cenário no corredor leste.".into();
        }
        let describe =
            |at: Option<Vec2>| at.map_or("—".into(), |p| format!("{:.1}, {:.1}", p.x, p.y));
        let memory = |item: Option<super::brain::Memory>| {
            item.map_or("—".into(), |m| {
                format!(
                    "{} · {:.1}s",
                    describe(Some(m.at)),
                    (m.expires - b.clock).max(0.0)
                )
            })
        };
        format!(
            "{} · {} · seed {}\n{}\nDestino {} · rota {}\nÚlt. visão {}\nÚlt. ruído {}\nSetores {:?} · encontro {:?}\nAlvo {} · porta {}{}\nBot {} · caixa {}\n\n{}{}",
            b.state.label(),
            if self.paused {
                "pausada"
            } else if self.automatic {
                "automática"
            } else {
                "manual"
            },
            self.seed
                .unwrap_or(if b.hunt.active() { 4141 } else { 70146 }),
            b.reason,
            describe(b.goal),
            b.path.len().saturating_sub(b.waypoint),
            memory(b.seen),
            memory(b.heard),
            b.visited,
            b.hit_sector,
            describe(Some(TARGETS[self.target])),
            if self.closed { "fechada" } else { "aberta" },
            if self.blocked_door {
                " · área ocupada"
            } else {
                ""
            },
            self.bot.as_ref().map_or("—", |bot| bot.style.label()),
            if self.obstacle {
                "colocada"
            } else {
                "retirada"
            },
            b.diagnosis(),
            self.result
                .as_ref()
                .map_or(String::new(), |report| format!("\n\n{report}"))
                + &format!(
                    "\n\nReação {:?} · diretor {}\n{}",
                    self.reaction,
                    if self.block_director {
                        "inativo"
                    } else {
                        "local"
                    },
                    self.brain.mind.report(b.clock)
                )
        )
    }
}

pub fn command(active: &mut Active, config: &mut Config, action: Command) {
    if matches!(
        action,
        Command::Strategic | Command::Force(_) | Command::Instinct(_)
    ) && !active.observer.enabled
    {
        command(active, config, Command::Enable);
    }
    let action = match (action, &active.observer.bot) {
        (Command::Replay, Some(bot)) => Command::Bot(bot.style),
        _ => action,
    };
    if let Command::Instinct(case) = action {
        config.lens.free = true;
        config.lens.position = [-6.9, 1.62, -5.4];
        config.lens.yaw = 0.0;
        config.lens.pitch = 0.0;
        active.reset_view(&config.lens);
        let lab = &mut active.observer;
        lab.brain = Brain::campaign(lab.seed.unwrap_or(70146));
        let at = Vec2::new(-6.9, -12.4);
        lab.brain.spawn(at, 0.0);
        match case {
            InstinctCase::Reencounter => {
                lab.brain.change(
                    State::Retreat,
                    "ensaio de reencontro em deslocamento",
                    12.0,
                    Some(at + Vec2::new(2.9, 2.45)),
                );
            }
            InstinctCase::Revisit => {
                lab.brain.change(
                    State::Investigate,
                    "ensaio de investigação",
                    9.0,
                    Some(at + Vec2::Y * 3.3),
                );
            }
            _ => {}
        }
        lab.hunt.reset();
        lab.bot = None;
        lab.simulated = None;
        lab.closed = false;
        lab.automatic = true;
        lab.paused = false;
        lab.instinct = Some(case);
        lab.instinct_started = false;
        return;
    }
    if let Command::Bot(style) = action {
        active.observer.instinct = None;
        hunt_command(active, config, HuntCommand::Start);
        config.tab = Tab::Observer;
        let start = active.camera_transform(config).translation.xz();
        let lab = &mut active.observer;
        lab.bot = Some(Bot::new(style, start, lab.seed.unwrap_or(4141)));
        return;
    }
    if action == Command::Enable && !active.observer.enabled {
        config.tab = crate::lab::settings::Tab::Observer;
        config.lens.free = false;
        config.lens.position = [4.60, 1.622, -4.55];
        config.lens.yaw = 0.0;
        config.lens.pitch = -0.045;
        active.reset_view(&config.lens);
        active.cancel_demonstration();
    }
    let lab = &mut active.observer;
    match action {
        Command::Instinct(_) => unreachable!("ensaio já configurado"),
        Command::LegacyPose => lab.legacy_pose = !lab.legacy_pose,
        Command::Enable => {
            lab.instinct = None;
            lab.enabled = !lab.enabled;
            if lab.enabled {
                lab.automatic = true;
                lab.paused = false;
                lab.guides = true;
                reset_brain(&mut lab.brain, lab.seed);
            } else {
                lab.bot = None;
                lab.remove_obstacle(&mut active.room.solids);
            }
        }
        Command::Pause => lab.paused = !lab.paused,
        Command::Reset | Command::Replay => {
            lab.instinct = None;
            let strategic = lab.brain.mind.enabled;
            reset_brain(&mut lab.brain, lab.seed);
            lab.brain.mind.enabled = strategic;
            lab.simulated = None;
            lab.footstep = Footstep::default();
            lab.pulse = None;
            lab.paused = false;
            if action == Command::Replay {
                lab.automatic = true;
            }
            lab.bot = None;
            lab.hunt.reset();
        }
        Command::NextSeed => {
            lab.seed = Some(lab.seed.unwrap_or(70146).wrapping_add(1));
        }
        Command::Step => {
            lab.paused = true;
            lab.single_step = true;
        }
        Command::ClearMemory => lab.brain.forget(),
        Command::Strategic => {
            let was = lab.brain.mind.enabled;
            lab.brain.mind.clear();
            lab.brain.mind.enabled = !was;
            lab.automatic = true;
        }
        Command::Force(kind) => {
            lab.brain.mind.force(kind);
            lab.brain.hunt.stop(hunt::End::Interrupted);
            lab.automatic = true;
            lab.paused = false;
        }
        Command::StrategyDirector => lab.block_director = !lab.block_director,
        Command::Reaction => {
            lab.reaction = match lab.reaction {
                Reaction::Live => Reaction::Toward,
                Reaction::Toward => Reaction::Ignore,
                Reaction::Ignore => Reaction::Away,
                Reaction::Away => Reaction::Live,
            };
            lab.simulated = None;
        }
        Command::StopBot => lab.bot = None,
        Command::Bot(_) => unreachable!("início do bot já processado"),
        Command::Matrix => {
            let (ok, report) = scenario::matrix(lab.seed);
            lab.result = report
                .lines()
                .find(|line| line.starts_with("Resultado"))
                .map(str::to_owned);
            lab.report = report;
            if !ok {
                lab.result = Some("Matriz com falhas. Exporte o diagnóstico para detalhes.".into());
            }
        }
        Command::Export => lab.export = true,
        Command::Obstacle => {
            let bounds = movable_crate();
            if lab.obstacle {
                remove_obstacle(&mut active.room.solids);
            } else if !lab.enabled
                || [
                    (
                        point(lab.brain.pos).with_y(0.8),
                        hunt::half_at(lab.brain.yaw),
                    ),
                    (active.walker.feet + Vec3::Y * 0.75, Vec3::splat(0.35)),
                    (
                        lab.bot
                            .as_ref()
                            .map_or(Vec3::splat(-100.), |bot| point(bot.at).with_y(0.8)),
                        Vec3::splat(0.3),
                    ),
                ]
                .into_iter()
                .any(|(p, half)| {
                    let solid = bounds.expanded(half);
                    p.cmpge(solid.min).all() && p.cmple(solid.max).all()
                })
            {
                lab.result = Some("Espere a área da caixa ficar livre.".into());
                return;
            } else {
                active.room.solids.push(bounds);
            }
            lab.obstacle = !lab.obstacle;
            lab.nav = None;
            lab.brain.path.clear();
        }
        Command::Automatic => {
            lab.automatic = !lab.automatic;
            if lab.automatic && lab.brain.state == State::Absent {
                reset_brain(&mut lab.brain, lab.seed);
            }
        }
        Command::Door => {
            let occupied = gate()
                .expanded(if lab.brain.hunt.low() {
                    hunt::half_at(lab.brain.yaw)
                } else {
                    HUMAN
                })
                .ray(point(lab.brain.pos).with_y(1.14), Vec3::X, 0.0)
                .is_some()
                || gate()
                    .expanded(Vec3::splat(0.29))
                    .ray(active.walker.feet + Vec3::Y * 0.8, Vec3::X, 0.0)
                    .is_some();
            lab.blocked_door = !lab.closed && occupied;
            if !lab.blocked_door {
                lab.closed = !lab.closed;
            }
        }
        Command::Guides => lab.guides = !lab.guides,
        Command::Target => lab.target = (lab.target + 1) % TARGETS.len(),
        Command::Noise => {
            lab.pulse = Some(Noise {
                at: TARGETS[lab.target],
                power: 3.1,
            })
        }
        Command::Select(state) => {
            lab.automatic = false;
            lab.bot = None;
            if lab.brain.state == State::Absent && state != State::Absent {
                reset_brain(&mut lab.brain, lab.seed);
            }
            let mut target = TARGETS[lab.target];
            if state == State::Approach {
                let offset = lab.brain.pos - target;
                target += offset.normalize_or_zero() * lab.tuning.approach.min(offset.length());
            }
            if state == State::Threaten
                && lab.nav.as_ref().is_some_and(|nav| {
                    !nav.clear_body(
                        lab.brain.pos,
                        lab.brain.pos,
                        Vec3::new(1.24, 1.12, 1.24),
                        lab.closed,
                    )
                })
            {
                lab.brain.reason = "sem área para a ruptura";
            } else {
                lab.brain.direct(state, target, lab.tuning);
            }
        }
        Command::Adjust(what, delta) => {
            let (value, min, max, _) = what.setting(&mut lab.tuning);
            *value = (*value + delta).clamp(min, max);
        }
    }
}

fn remove_obstacle(solids: &mut Vec<Aabb>) {
    let bounds = movable_crate();
    solids.retain(|s| s.min != bounds.min || s.max != bounds.max);
}

fn spawn(
    active: &mut Active,
    catalog: &Catalog,
    commands: &mut Commands,
    meshes: &mut Assets<Mesh>,
    materials: &mut Assets<StandardMaterial>,
) {
    let root = commands
        .spawn((
            ChildOf(active.root),
            Name::new("Corredor de teste da IA"),
            Transform::default(),
            Visibility::Inherited,
        ))
        .id();
    let Some(actor) = catalog.spawn_observer(
        commands,
        Pose::new(true),
        Transform::from_translation(point(HOME)),
        Some(root),
    ) else {
        commands.entity(root).despawn();
        return;
    };
    let gate = commands
        .spawn((
            ChildOf(root),
            Name::new("Porta de ensaio"),
            Mesh3d(meshes.add(Cuboid::new(2.50, 2.55, 0.22))),
            MeshMaterial3d(materials.add(Color::srgb(0.28, 0.22, 0.11))),
            Transform::from_xyz(4.60, 1.275, -9.0),
            Visibility::Hidden,
            RenderLayers::layer(room::LAYER),
        ))
        .id();
    let guides = commands
        .spawn((ChildOf(root), Transform::default(), Visibility::Inherited))
        .id();
    let obstacle = movable_crate();
    let crate_model = commands
        .spawn((
            ChildOf(root),
            Name::new("Obstáculo móvel"),
            Mesh3d(meshes.add(Cuboid::from_size(obstacle.max - obstacle.min))),
            MeshMaterial3d(materials.add(Color::srgb(0.32, 0.24, 0.15))),
            Transform::from_translation((obstacle.min + obstacle.max) * 0.5),
            Visibility::Hidden,
            RenderLayers::layer(room::LAYER),
        ))
        .id();
    let lines = [Color::srgb(0.33, 0.96, 0.70), Color::srgb(1.0, 0.65, 0.26)].map(|base_color| {
        let mesh = meshes.add(room::line_mesh(vec![[0.; 3]; 2]));
        let material = materials.add(StandardMaterial {
            base_color,
            unlit: true,
            ..default()
        });
        commands.spawn((
            ChildOf(guides),
            Mesh3d(mesh.clone()),
            MeshMaterial3d(material),
            NoFrustumCulling,
            RenderLayers::layer(room::LAYER),
            Transform::default(),
        ));
        mesh
    });
    active.observer.stage = Some(Stage {
        root,
        actor,
        gate,
        crate_model,
        guides,
        lines,
        revision: catalog.revision(),
    });
}

fn lab_nav(solids: &[Aabb]) -> Nav {
    let boundary = -9.0;
    Nav::new(
        vec![
            Zone {
                min: Vec2::new(-8.22, boundary),
                max: Vec2::new(8.22, 6.30),
            },
            Zone {
                min: Vec2::new(-8.22, -17.28),
                max: Vec2::new(8.22, boundary),
            },
        ],
        [(-5.8, 4.8), (0.0, 5.0), (4.60, 2.55), (7.1, 2.10)]
            .map(|(x, width)| Portal {
                rooms: [0, 1],
                at: Vec2::new(x, boundary),
                width,
                height: 2.65,
            })
            .into(),
        solids.to_vec(),
        Some(gate()),
    )
}

pub fn update_lab(
    mut commands: Commands,
    mut lab: ResMut<Lab>,
    (config, catalog, options): (Res<Config>, Res<Catalog>, Res<Options>),
    (director, campaign, actor_campaign): (Res<Director>, Res<Session>, Res<Campaign>),
    time: Res<Time>,
    (mut meshes, mut materials): (ResMut<Assets<Mesh>>, ResMut<Assets<StandardMaterial>>),
    (mut signals, mut audio): (MessageWriter<hunt::Signal>, MessageWriter<Request>),
) {
    let Some(active) = &mut lab.active else {
        return;
    };
    if !active.observer.enabled
        || active
            .observer
            .stage
            .as_ref()
            .is_some_and(|s| s.revision != catalog.revision())
    {
        active.observer.dispose(&mut commands);
    }
    if !active.observer.enabled || catalog.number(12).is_none() {
        return;
    }
    if active.observer.stage.is_none() {
        spawn(active, &catalog, &mut commands, &mut meshes, &mut materials);
    }
    let eye = active.camera_transform(&config);
    let mut view = View {
        eye: eye.translation,
        facing: *eye.forward(),
        protected: false,
        scene_hush_only: false,
        refuge: false,
    };
    let lab = &mut active.observer;
    let Some(stage) = &lab.stage else { return };
    let nav = lab.nav.get_or_insert_with(|| lab_nav(&active.room.solids));
    let stepped = std::mem::take(&mut lab.single_step);
    let dt = if stepped {
        super::brain::STEP
    } else {
        time.delta_secs()
    };
    if !lab.paused || stepped {
        if let Some((position, target)) = &mut lab.simulated {
            let next = *position + (*target - *position).clamp_length_max(dt * 2.25);
            if nav.clear_body(*position, next, Vec3::new(0.28, 0.9, 0.28), lab.closed) {
                *position = next;
            }
            view.eye = point(*position).with_y(1.62);
        }
        if let Some(bot) = &mut lab.bot {
            bot.tick(
                dt,
                nav,
                lab.closed,
                lab.brain.hunt.phase == hunt::Phase::Run,
            );
            view.eye = point(bot.at).with_y(1.62);
            view.facing = (point(lab.brain.pos) - view.eye).normalize_or_zero();
        }
        lab.hunt.session.elapsed += dt;
        lab.hunt
            .session
            .psychology
            .step(dt, ainda_vivo_core::psychology::Recovery::None);
        let footstep = lab.footstep.sample(
            active.walker.feet.xz(),
            active.walker.velocity.xz().length(),
            active.walker.crouched,
        );
        let noises = lab.pulse.take().or(footstep);
        if let Some(case) = lab.instinct {
            let elapsed = lab.brain.clock;
            if case == InstinctCase::Withdraw && !lab.instinct_started && elapsed >= 0.70 {
                let at = lab.brain.pos;
                lab.brain.change(
                    State::Retreat,
                    "ensaio de retirada",
                    12.0,
                    Some(at - Vec2::Y * 3.6),
                );
                lab.instinct_started = true;
            }
            if case == InstinctCase::Closing {
                view.eye.z -= ((elapsed - 0.40).max(0.0) * 1.26).min(4.5);
            }
            if case == InstinctCase::LookAway && elapsed > 1.75
                || case == InstinctCase::Reencounter && elapsed < 0.70
            {
                view.facing = Vec3::Z;
            }
        }
        let frame = Frame {
            nav,
            door_closed: lab.closed,
            view,
            noises: noises.as_slice(),
            points: &TARGETS,
        };
        if lab.automatic
            && lab.brain.state == State::Absent
            && lab.brain.clock >= lab.brain.next_manifest
        {
            lab.brain.spawn(HOME, 0.);
        }
        lab.brain.step(dt, &frame, lab.tuning, lab.automatic);
        if let Some(order) = lab.brain.mind.request() {
            let source = (!lab.block_director)
                .then(|| nav.sector(view.eye.xz()))
                .flatten()
                .and_then(|sector| {
                    nav.exits(sector, lab.closed)
                        .find(|(s, _)| *s == order.sector)
                })
                .map(|(_, at)| at);
            if let Some(source) = source {
                let family = match order.kind {
                    Illusion::Diversion => Family::Walk,
                    Illusion::Rush => Family::Launch,
                };
                let mut request =
                    Request::new(family, Category::Illusion, point(source).with_y(0.2), true);
                request.gain = order.intensity;
                audio.write(request);
                let here = view.eye.xz();
                let toward = (source - here).normalize_or_zero();
                lab.simulated = match lab.reaction {
                    Reaction::Live => None,
                    Reaction::Toward => Some((here, source)),
                    Reaction::Ignore => Some((here, here)),
                    Reaction::Away => Some((here, here - toward * 5.0)),
                };
            }
            lab.brain.mind.feedback(
                order.id,
                if source.is_some() {
                    Delivery::Played
                } else {
                    Delivery::Rejected
                },
                lab.brain.clock,
            );
        }
        if let Some(cue) = lab.brain.hunt.cue.take() {
            signals.write(hunt::Signal {
                cue,
                at: point(lab.brain.pos).with_y(0.45),
                lab: true,
            });
        }
        if std::mem::take(&mut lab.brain.hunt.pending) {
            lab.brain.hunt.result = Some(lab.hunt.contact());
        }
    }
    if let Some(bot) = &lab.bot {
        view.eye = point(bot.at).with_y(1.62);
    }
    lab.hunt.distance = lab.brain.pos.distance(view.eye.xz());
    if std::mem::take(&mut lab.export) {
        let report = format!(
            "AINDA VIVO v{}\n{}\n\n{}\n\n{}\n\nCampanha pausada\n{}",
            crate::app::VERSION,
            director.acoustic_status(campaign.elapsed),
            lab.diagnostics(),
            lab.report,
            actor_campaign.report(),
        );
        let result = options
            .captures
            .as_ref()
            .map_or_else(std::env::current_dir, |p| Ok(p.clone()))
            .and_then(|dir| {
                std::fs::create_dir_all(&dir)?;
                let file = dir.join("inteligencia-presenca.txt");
                std::fs::write(&file, report)?;
                Ok(file)
            });
        lab.result = Some(match result {
            Ok(path) => format!("Diagnóstico salvo em {}", path.display()),
            Err(err) => format!("Falha ao exportar diagnóstico. {err}"),
        });
    }
    let b = &lab.brain;
    let visibility = |v| {
        if v {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        }
    };
    commands.entity(stage.gate).insert(visibility(lab.closed));
    commands
        .entity(stage.crate_model)
        .insert(visibility(lab.obstacle));
    commands.entity(stage.guides).insert(visibility(lab.guides));
    let mut pose = presentation(b, true, lab.paused && !stepped);
    if lab.legacy_pose {
        (pose.clip, pose.sample, pose.speed) = super::expression::legacy(b);
    }
    commands.entity(stage.actor).insert((
        pose,
        Transform::from_translation(point(b.pos).with_y(0.022))
            .with_rotation(Quat::from_rotation_y(b.yaw)),
        visibility(b.state != State::Absent && !b.hunt.hidden()),
    ));
    if lab.guides {
        draw(lab, &mut meshes);
    }
}

fn draw(lab: &TestLab, meshes: &mut Assets<Mesh>) {
    let stage = lab.stage.as_ref().unwrap();
    let b = &lab.brain;
    let mut planned = Vec::with_capacity(2 * b.path.len() + 24);
    let mut sight = Vec::with_capacity(40);
    let mut line = |a: Vec3, b: Vec3| planned.extend([a.to_array(), b.to_array()]);
    let base = |p| point(p).with_y(0.05);
    let route = b.path.get(b.waypoint..).unwrap_or_default();
    let mut previous = base(b.pos);
    for &p in route {
        let next = base(p);
        line(previous, next);
        previous = next;
    }
    for p in [b.goal, b.seen.map(|m| m.at), Some(TARGETS[lab.target])]
        .into_iter()
        .flatten()
    {
        let p = base(p);
        line(p - Vec3::X * 0.24, p + Vec3::X * 0.24);
        line(p - Vec3::Z * 0.24, p + Vec3::Z * 0.24);
        line(p, p + Vec3::Y * 0.47);
    }
    if let Some(bot) = &lab.bot {
        let p = base(bot.at);
        line(p, p + Vec3::Y * 1.62);
        line(p - Vec3::X * 0.45, p + Vec3::X * 0.45);
    }
    if let Some(clue) = b.knowledge().1 {
        let radius = clue.radius(b.clock);
        for n in 0..16 {
            let ring = |i: usize| {
                base(clue.at + Vec2::from_angle(i as f32 * std::f32::consts::TAU / 16.) * radius)
            };
            line(ring(n), ring(n + 1));
        }
    }
    let mut guide = |a: Vec3, b: Vec3| sight.extend([a.to_array(), b.to_array()]);
    if b.state != State::Absent {
        let eye = b.eye();
        let angle = b.yaw + b.head;
        let half = lab.tuning.fov.to_radians() * 0.5;
        let edge = |i: f32| eye + point(forward(angle + i * half)) * lab.tuning.range;
        guide(eye, edge(-1.0));
        guide(eye, edge(1.0));
        for n in 0..8 {
            guide(edge(n as f32 / 4.0 - 1.0), edge((n + 1) as f32 / 4.0 - 1.0));
        }
        if let Some((a, b, clear)) = b.ray {
            if clear {
                line(a, b);
            } else {
                guide(a, b);
            }
        }
        let half = if b.low() { super::nav::LOW } else { HUMAN };
        let rotation = Quat::from_rotation_y(b.yaw);
        let corners = std::array::from_fn::<_, 8, _>(|i| {
            let signs = Vec3::new(
                if i & 1 == 0 { -1. } else { 1. },
                if i & 2 == 0 { -1. } else { 1. },
                if i & 4 == 0 { -1. } else { 1. },
            );
            point(b.pos) + Vec3::Y * (half.y + 0.022) + rotation * (half * signs)
        });
        for i in 0..8 {
            for bit in [1, 2, 4] {
                if i & bit == 0 {
                    guide(corners[i], corners[i | bit]);
                }
            }
        }
    }
    for (id, vertices) in stage.lines.iter().zip([planned, sight]) {
        if let Some(mesh) = meshes.get_mut(id) {
            mesh.insert_attribute(
                Mesh::ATTRIBUTE_POSITION,
                if vertices.is_empty() {
                    vec![[0.; 3]; 2]
                } else {
                    vertices
                },
            );
        }
    }
}
