//! Overlay 2 ("Bease"): configuration, palettes, Spanish/English
//! translation, geometry and the rasterizer for the Bease-styled cards.
//!
//! Active only when `LARP_OVERLAY_STYLE` selects Bease (`bease`, `overlay2`,
//! `2`). The classic overlay path in [`super`] never enters this module
//! except for the style-selection check and the colour helpers.

use std::collections::HashMap;
use std::sync::OnceLock;

use super::{Band, Look, Panel, Picture, Tone, CELL_W, GLYPH_H, MARGIN, ROW_H};

/// Outer padding, in base pixels, between the picture edge and the card.
/// The soft shadow lives in this padding. Also the content offset used by
/// hit-testing.
pub(crate) const BEASE_PAD: u32 = 8;
/// Height of the Bease header (wordmark, page title, accent rule).
pub(crate) const BEASE_HEADER: u32 = 22;
/// Minimum distance in output pixels between a card picture and the output
/// edge when the Bease position places it at a corner.
pub(crate) const EDGE_MARGIN: u32 = 8;
/// Width at which the settings menu wraps its description paragraphs.
const MENU_WRAP: usize = 74;
const FORBIDDEN_ORANGE: [u8; 3] = [249, 115, 22];

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Theme {
    Light,
    Dark,
    Bubblegum,
    Lime,
}

impl Theme {
    /// Overlay 2 theme parsing: aliases `bease` -> light, `bease-dark` ->
    /// dark; absent, blank or unknown falls back to dark.
    pub(crate) fn parse(value: Option<&str>) -> Theme {
        let Some(value) = value.map(str::trim).filter(|s| !s.is_empty()) else {
            return Theme::Dark;
        };
        match value.to_ascii_lowercase().as_str() {
            "light" | "bease" | "bease-light" => Theme::Light,
            "dark" | "bease-dark" => Theme::Dark,
            "bubblegum" => Theme::Bubblegum,
            "lime" => Theme::Lime,
            _ => Theme::Dark,
        }
    }

    pub(crate) fn is_dark(self) -> bool {
        matches!(self, Theme::Dark)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Lang {
    Es,
    En,
}

impl Lang {
    /// Default for overlay 2 is Spanish; only `en` selects English.
    pub(crate) fn parse(value: Option<&str>) -> Lang {
        match value.map(str::trim).filter(|s| !s.is_empty()) {
            Some(v) if v.eq_ignore_ascii_case("en") => Lang::En,
            _ => Lang::Es,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Position {
    Center,
    TopLeft,
    TopRight,
    BottomLeft,
    BottomRight,
}

impl Position {
    pub(crate) fn parse(value: Option<&str>) -> Position {
        let Some(value) = value.map(str::trim).filter(|s| !s.is_empty()) else {
            return Position::Center;
        };
        match value.to_ascii_lowercase().as_str() {
            "top-left" => Position::TopLeft,
            "top-right" => Position::TopRight,
            "bottom-left" => Position::BottomLeft,
            "bottom-right" => Position::BottomRight,
            _ => Position::Center,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Accent {
    Auto,
    Blue,
    Pink,
    Green,
    Custom([u8; 3]),
}

impl Accent {
    pub(crate) fn parse(value: Option<&str>) -> Accent {
        let Some(value) = value.map(str::trim).filter(|s| !s.is_empty()) else {
            return Accent::Auto;
        };
        let lower = value.to_ascii_lowercase();
        match lower.as_str() {
            "blue" => return Accent::Blue,
            "pink" => return Accent::Pink,
            "green" => return Accent::Green,
            "auto" => return Accent::Auto,
            _ => {}
        }
        // Reject non-ASCII and wrong lengths before indexing bytes.
        let raw = value.as_bytes();
        if raw.len() != 7 || raw[0] != b'#' || !raw[1..].iter().all(u8::is_ascii_hexdigit) {
            return Accent::Auto;
        }
        let hex = &value[1..];
        let r = u8::from_str_radix(&hex[0..2], 16).ok();
        let g = u8::from_str_radix(&hex[2..4], 16).ok();
        let b = u8::from_str_radix(&hex[4..6], 16).ok();
        match (r, g, b) {
            (Some(r), Some(g), Some(b)) => Accent::Custom([r, g, b]),
            _ => Accent::Auto,
        }
    }

    /// Resolve against the palette. Custom accents that read as orange are
    /// dropped in favour of the theme accent.
    pub(crate) fn resolve(self, theme: Theme, palette: &BeasePalette) -> [u8; 3] {
        match self {
            Accent::Auto => palette.accent,
            Accent::Blue => {
                if theme.is_dark() { [0x4d, 0x8d, 0xff] } else { [0x1f, 0x66, 0xff] }
            }
            Accent::Pink => {
                if theme.is_dark() { [0xec, 0x4f, 0xb2] } else { [0xc8, 0x1e, 0x86] }
            }
            Accent::Green => {
                if theme.is_dark() { [0x7d, 0xc4, 0x1e] } else { [0x3f, 0x73, 0x00] }
            }
            Accent::Custom(rgb) => {
                if is_orange(rgb) || rgb == FORBIDDEN_ORANGE {
                    palette.accent
                } else {
                    rgb
                }
            }
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) struct BeaseConfig {
    pub theme: Theme,
    pub accent: Accent,
    pub lang: Lang,
    pub scale: u32,
    pub position: Position,
    pub logo: bool,
    pub radius: u32,
    pub shadow: bool,
}

impl Default for BeaseConfig {
    fn default() -> Self {
        Self {
            theme: Theme::Dark,
            accent: Accent::Auto,
            lang: Lang::Es,
            scale: 100,
            position: Position::Center,
            logo: true,
            radius: 18,
            shadow: true,
        }
    }
}

fn parse_clamped(value: Option<&str>, default: u32, low: u32, high: u32) -> u32 {
    let Some(value) = value.map(str::trim).filter(|s| !s.is_empty()) else {
        return default;
    };
    match value.parse::<i64>() {
        Ok(n) => n.clamp(i64::from(low), i64::from(high)) as u32,
        Err(_) => default,
    }
}

fn parse_flag(value: Option<&str>, default: bool) -> bool {
    match value.map(str::trim).filter(|s| !s.is_empty()) {
        Some("0") => false,
        Some("1") => true,
        _ => default,
    }
}

impl BeaseConfig {
    /// Parse the environment values directly; used by [`config`] and by the
    /// tests without touching the process environment.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn parse_values(
        theme: Option<&str>,
        accent: Option<&str>,
        lang: Option<&str>,
        scale: Option<&str>,
        position: Option<&str>,
        logo: Option<&str>,
        radius: Option<&str>,
        shadow: Option<&str>,
    ) -> Self {
        Self {
            theme: Theme::parse(theme),
            accent: Accent::parse(accent),
            lang: Lang::parse(lang),
            scale: parse_clamped(scale, 100, 75, 150),
            position: Position::parse(position),
            logo: parse_flag(logo, true),
            radius: parse_clamped(radius, 24.min(18).max(0), 0, 24),
            shadow: parse_flag(shadow, true),
        }
    }

    pub(crate) fn from_getter(get: impl Fn(&str) -> Option<String>) -> Self {
        let val = |name: &str| get(name);
        let theme = val("LARP_OVERLAY_THEME");
        let accent = val("LARP_OVERLAY_ACCENT");
        let lang = val("LARP_OVERLAY_LANG");
        let scale = val("LARP_OVERLAY_SCALE");
        let position = val("LARP_OVERLAY_POSITION");
        let logo = val("LARP_OVERLAY_LOGO");
        let radius = val("LARP_OVERLAY_RADIUS");
        let shadow = val("LARP_OVERLAY_SHADOW");
        Self::parse_values(
            theme.as_deref(),
            accent.as_deref(),
            lang.as_deref(),
            scale.as_deref(),
            position.as_deref(),
            logo.as_deref(),
            radius.as_deref(),
            shadow.as_deref(),
        )
    }

    pub(crate) fn palette(&self) -> BeasePalette {
        let mut p = BeasePalette::for_theme(self.theme);
        p.accent = self.accent.resolve(self.theme, &p);
        p
    }
}

pub(crate) fn config() -> &'static BeaseConfig {
    static CONFIG: OnceLock<BeaseConfig> = OnceLock::new();
    CONFIG.get_or_init(|| BeaseConfig::from_getter(|name| std::env::var(name).ok()))
}

// ---------------------------------------------------------------------------
// Palettes and orange guard
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) struct BeasePalette {
    pub bg: [u8; 3],
    pub elevated: [u8; 3],
    pub surface: [u8; 3],
    pub hover: [u8; 3],
    pub border: [u8; 3],
    pub border_strong: [u8; 3],
    pub fg: [u8; 3],
    pub muted: [u8; 3],
    pub subtle: [u8; 3],
    pub accent: [u8; 3],
    pub ok: [u8; 3],
    pub warn: [u8; 3],
    pub danger: [u8; 3],
}

impl BeasePalette {
    pub(crate) fn for_theme(theme: Theme) -> Self {
        match theme {
            Theme::Light => Self {
                bg: [0xf8, 0xfb, 0xff],
                elevated: [0xff, 0xff, 0xff],
                surface: [0xea, 0xf3, 0xff],
                hover: [0xdb, 0xe9, 0xfc],
                border: [0xd5, 0xe3, 0xf8],
                border_strong: [0xbd, 0xd3, 0xf2],
                fg: [0x0c, 0x1f, 0x3f],
                muted: [0x3f, 0x52, 0x73],
                subtle: [0x73, 0x87, 0xa4],
                accent: [0x1f, 0x66, 0xff],
                ok: [0x0f, 0x9d, 0x74],
                warn: [0x8a, 0x6d, 0x00],
                danger: [0xe0, 0x48, 0x3d],
            },
            Theme::Dark => Self {
                bg: [0x14, 0x1a, 0x23],
                elevated: [0x1b, 0x21, 0x2b],
                surface: [0x23, 0x2b, 0x37],
                hover: [0x2a, 0x33, 0x41],
                border: [0x3a, 0x45, 0x57],
                border_strong: [0x56, 0x66, 0x7e],
                fg: [0xff, 0xff, 0xff],
                muted: [0xd3, 0xde, 0xee],
                subtle: [0x98, 0xa9, 0xc1],
                accent: [0x4d, 0x8d, 0xff],
                ok: [0x4a, 0xde, 0x80],
                warn: [0xe8, 0xd4, 0x4d],
                danger: [0xff, 0x7b, 0x70],
            },
            Theme::Bubblegum => Self {
                bg: [0xff, 0xf2, 0xf9],
                elevated: [0xff, 0xf7, 0xfc],
                surface: [0xff, 0xe6, 0xf3],
                hover: [0xff, 0xd8, 0xec],
                border: [0xf2, 0xc4, 0xdd],
                border_strong: [0xe7, 0xa4, 0xc9],
                fg: [0x3b, 0x0f, 0x2e],
                muted: [0x63, 0x22, 0x4a],
                subtle: [0x7d, 0x41, 0x62],
                accent: [0xc8, 0x1e, 0x86],
                ok: [0x0b, 0x6b, 0x47],
                warn: [0x7a, 0x5c, 0x00],
                danger: [0xb3, 0x21, 0x2f],
            },
            Theme::Lime => Self {
                bg: [0xf5, 0xff, 0xe6],
                elevated: [0xfb, 0xff, 0xf2],
                surface: [0xec, 0xff, 0xd2],
                hover: [0xdd, 0xff, 0xb4],
                border: [0xd6, 0xf0, 0xa8],
                border_strong: [0xbf, 0xe2, 0x84],
                fg: [0x1e, 0x2e, 0x08],
                muted: [0x40, 0x57, 0x1a],
                subtle: [0x55, 0x70, 0x2a],
                accent: [0x3f, 0x73, 0x00],
                ok: [0x0b, 0x6b, 0x47],
                warn: [0x6b, 0x6b, 0x00],
                danger: [0xa8, 0x23, 0x2f],
            },
        }
    }

    /// Blend `t` of `self` toward `other`.
    pub(crate) fn mix(a: [u8; 3], b: [u8; 3], t: f32) -> [u8; 3] {
        let t = t.clamp(0.0, 1.0);
        std::array::from_fn(|i| {
            (f32::from(a[i]) + (f32::from(b[i]) - f32::from(a[i])) * t).round().clamp(0.0, 255.0) as u8
        })
    }
}

/// True for the forbidden orange `#f97316` and for orange-family colours
/// (HSV hue 10..=42 degrees, saturated and bright enough to read orange).
/// Contract warning yellows/olives sit above 42 degrees and reds below 10,
/// so they stay allowed.
pub(crate) fn is_orange(rgb: [u8; 3]) -> bool {
    if rgb == FORBIDDEN_ORANGE {
        return true;
    }
    let [r, g, b] = rgb.map(f32::from);
    let max = r.max(g).max(b);
    let min = r.min(g).min(b);
    let delta = max - min;
    if delta <= 0.0 || max <= 0.0 {
        return false;
    }
    let mut hue = if max == r {
        60.0 * (((g - b) / delta) % 6.0)
    } else if max == g {
        60.0 * ((b - r) / delta + 2.0)
    } else {
        60.0 * ((r - g) / delta + 4.0)
    };
    if hue < 0.0 {
        hue += 360.0;
    }
    let sat = delta / max;
    let val = max / 255.0;
    (10.0..=42.0).contains(&hue) && sat >= 0.25 && val >= 0.25
}

/// The Bease F9 VRAM breakdown palette: 14 distinct colours, none orange.
pub(crate) fn pool_colour(pool: crate::hostmem::Pool) -> [u8; 3] {
    use crate::hostmem::Pool;
    match pool {
        Pool::Streamed => [0x22, 0xd3, 0xee],          // cyan
        Pool::Textures => [0x5b, 0x8c, 0xff],          // blue
        Pool::Copies => [0x4a, 0xde, 0x80],            // green
        Pool::FedHeap => [0x38, 0xbd, 0xf8],           // sky
        Pool::Geometry => [0xc0, 0x84, 0xfc],          // violet
        Pool::RayTracing => [0xf8, 0x71, 0x71],        // coral red
        Pool::Bind => [0x2d, 0xd4, 0xbf],              // teal
        Pool::FrameGen => [0xf4, 0x72, 0xb6],          // rose
        Pool::Sharpen => [0x86, 0xef, 0xac],           // mint
        Pool::RayReconstruction => [0x81, 0x8c, 0xf8], // periwinkle
        Pool::Upload => [0xa3, 0xe6, 0x35],            // lime
        Pool::ReadBack => [0x94, 0xa3, 0xb8],          // blue-grey
        Pool::Diagnostics => [0x9a, 0xa7, 0xb8],       // light steel
        Pool::AliasPool => [0xf0, 0xab, 0xfc],         // lilac
    }
}

// ---------------------------------------------------------------------------
// Geometry and placement
// ---------------------------------------------------------------------------

/// Output size of a Bease card: classic content box plus header and shadow
/// padding, scaled by the look.
pub(crate) fn out_size(panel: &Panel, look: Look) -> (u32, u32) {
    let (w, h) = super::size(panel, &look);
    let pad = look.px(BEASE_PAD);
    let header = look.px(BEASE_HEADER);
    (
        (look.px(w) + 2 * pad).max(1),
        (look.px(h) + header + 2 * pad).max(1),
    )
}

/// Largest Bease menu scale that fits the output, starting at one for each
/// 1080 rows times the configured percentage, stepping down to 0.5.
pub(crate) fn fit_menu(panel: &Panel, width: u32, height: u32, cfg: &BeaseConfig) -> Option<f32> {
    let base = (height / 1080).max(1) as f32;
    let mut scale = base * cfg.scale as f32 / 100.0;
    let fits = |s: f32| {
        let look = Look { scale: s, margin: MARGIN, row: ROW_H, border: true };
        let (w, h) = out_size(panel, look);
        w.saturating_add(2 * EDGE_MARGIN) <= width && h.saturating_add(2 * EDGE_MARGIN) <= height
    };
    if fits(scale) {
        return Some(scale);
    }
    while scale > 0.5 {
        scale = (scale - 1.0 / 16.0).max(0.5);
        if fits(scale) {
            return Some(scale);
        }
    }
    None
}

/// Place a sized card in the output according to the configured position.
pub(crate) fn place_position(
    w: u32,
    h: u32,
    width: u32,
    height: u32,
    position: Position,
) -> Option<(u32, u32)> {
    let m = EDGE_MARGIN;
    let (x, y) = match position {
        Position::Center => (width.checked_sub(w)? / 2, height.checked_sub(h)? / 2),
        Position::TopLeft => (m, m),
        Position::TopRight => (width.checked_sub(w + m)?, m),
        Position::BottomLeft => (m, height.checked_sub(h + m)?),
        Position::BottomRight => (width.checked_sub(w + m)?, height.checked_sub(h + m)?),
    };
    (x + w <= width && y + h <= height).then_some((x, y))
}

// ---------------------------------------------------------------------------
// Translation (Spanish / English)
// ---------------------------------------------------------------------------

struct Dictionary {
    exact: HashMap<&'static str, &'static str>,
    wrapped: HashMap<String, String>,
}

/// Replicates `larp_hle::settings::menu::wrap`: greedy word wrap at `width`.
fn wrap_words(text: &str, width: usize) -> Vec<String> {
    let mut lines = vec![String::new()];
    for word in text.split_whitespace() {
        let line = lines.last_mut().expect("one line at least");
        if !line.is_empty() && line.len() + 1 + word.len() > width {
            lines.push(word.to_owned());
        } else {
            if !line.is_empty() {
                line.push(' ');
            }
            line.push_str(word);
        }
    }
    lines
}

fn dictionary() -> &'static Dictionary {
    static DICT: OnceLock<Dictionary> = OnceLock::new();
    DICT.get_or_init(|| {
        let mut exact = HashMap::new();
        let mut wrapped = HashMap::new();
        for chunk in DICT_CHUNKS {
            for line in chunk.lines() {
                let line = line.trim_end_matches('\r');
                if line.is_empty() || line.starts_with('#') {
                    continue;
                }
                let Some((en, es)) = line.split_once('|') else { continue };
                exact.insert(en, es);
                if en.len() > MENU_WRAP {
                    let en_lines = wrap_words(en, MENU_WRAP);
                    let es_lines = wrap_words(es, MENU_WRAP);
                    for (i, el) in en_lines.iter().enumerate() {
                        if let Some(sl) = es_lines.get(i) {
                            wrapped.entry(el.clone()).or_insert_with(|| sl.clone());
                        }
                    }
                }
            }
        }
        Dictionary { exact, wrapped }
    })
}

/// Translate `text` for the selected language. Unknown Spanish strings fall
/// back to the original English.
pub(crate) fn tr(text: &str, lang: Lang) -> String {
    if lang == Lang::En {
        return text.to_owned();
    }
    let trimmed = text.trim();
    if trimmed.is_empty() {
        return text.to_owned();
    }
    let start = text.find(trimmed).unwrap_or(0);
    let end = start + trimmed.len();
    let core = translate_core(trimmed, 0).unwrap_or_else(|| trimmed.to_owned());
    if start == 0 && end == text.len() {
        core
    } else {
        let mut out = String::with_capacity(text.len() + core.len());
        out.push_str(&text[..start]);
        out.push_str(&core);
        out.push_str(&text[end..]);
        out
    }
}

fn translate_core(text: &str, depth: u8) -> Option<String> {
    if depth > 6 || text.is_empty() {
        return None;
    }
    if let Some(es) = dictionary().exact.get(text) {
        return Some((*es).to_owned());
    }
    // Bracketed labels such as "[Picture]" or "[Reset]".
    if let Some(inner) = text.strip_prefix('[').and_then(|s| s.strip_suffix(']')) {
        if let Some(es) = translate_core(inner, depth + 1) {
            return Some(format!("[{es}]"));
        }
    }
    // Angle wrappers such as "< quality >".
    if let Some(inner) = text.strip_prefix('<').and_then(|s| s.strip_suffix('>')) {
        let inner_trim = inner.trim();
        if let Some(es) = translate_core(inner_trim, depth + 1) {
            let lead = &inner[..inner.len() - inner.trim_start().len()];
            let trail = &inner[inner.trim_end().len()..];
            return Some(format!("<{lead}{es}{trail}>"));
        }
    }
    if let Some(es) = translate_pattern(text, depth) {
        return Some(es);
    }
    if let Some(es) = dictionary().wrapped.get(text) {
        return Some(es.clone());
    }
    None
}

fn tr_inner(text: &str, depth: u8) -> String {
    translate_core(text, depth + 1).unwrap_or_else(|| text.to_owned())
}

fn replace_preserving_prefix(text: &str, prefix: &str, suffix: &str, out_prefix: &str, out_suffix: &str, depth: u8) -> Option<String> {
    let rest = text.strip_prefix(prefix)?;
    let rest = rest.strip_suffix(suffix)?;
    Some(format!("{out_prefix}{}{out_suffix}", tr_inner(rest, depth)))
}

fn translate_pattern(text: &str, depth: u8) -> Option<String> {
    // Advisor alert banner footer (contains a pipe, so it is not a dict line).
    if text == "F11 to dismiss  |  F10 -> HDR & FX -> Perf Alerts to disable" {
        return Some("F11 para ocultar  |  F10 -> HDR y FX -> Alertas de rendimiento para desactivar".into());
    }
    // Console alert banner lines with figures.
    if let Some(rest) = text.strip_prefix("VRAM NEARLY FULL (") {
        if let Some((figs, tail)) = rest.split_once(") - ") {
            return Some(format!("VRAM CASI LLENA ({figs}) - {}", tr_inner(tail, depth)));
        }
    }
    if let Some(tail) = text.strip_prefix("VRAM NEARLY FULL - ") {
        return Some(format!("VRAM CASI LLENA - {}", tr_inner(tail, depth)));
    }
    if let Some(rest) = text.strip_prefix("LOW MEMORY (") {
        if let Some((figs, tail)) = rest.split_once(") - ") {
            let figs_es = figs
                .replace(" GB RAM + pagefile left", " GB RAM y pagina libres")
                .replace(" GB left", " GB libres");
            return Some(format!("MEMORIA BAJA ({figs_es}) - {}", tr_inner(tail, depth)));
        }
    }
    if let Some(rest) = text.strip_prefix("GPU SHARED MEMORY NEARLY FULL (") {
        if let Some((figs, tail)) = rest.split_once(") - ") {
            return Some(format!(
                "GPU MEM. COMPARTIDA LLENA ({figs}) - {}",
                tr_inner(tail, depth)
            ));
        }
    }
    if let Some(rest) = text.strip_prefix("PREPARING PIPELINES (") {
        if let Some((left, tail)) = rest.split_once(" left) - ") {
            return Some(format!(
                "PREPARANDO CANALIZ. ({left} rest.) - {}",
                tr_inner(tail, depth)
            ));
        }
    }
    // Status and dynamic phrases from the menu, settings, F9 and advisor.
    if let Some(out) = replace_preserving_prefix(
        text,
        "Takes effect at the next start (",
        ").",
        "Se aplica en el proximo inicio (",
        ").",
        depth,
    ) {
        return Some(out);
    }
    if let Some(rest) = text.strip_prefix("Fixed by ") {
        if let Some(inner) = rest.strip_suffix(" in the environment; the file's value is not used.") {
            return Some(format!("Fijado por {inner} en el entorno; no se usa el valor del archivo."));
        }
        if let Some(inner) = rest.strip_suffix(" in the environment: not changed here.") {
            return Some(format!("Fijado por {inner} en el entorno: no se cambia aqui."));
        }
    }
    if let Some(out) = replace_preserving_prefix(text, "This run: ", ".", "Esta sesion: ", ".", depth) {
        return Some(out);
    }
    if let Some(out) = replace_preserving_prefix(
        text,
        "Default: ",
        ". Applies immediately and saves to bindings.ini.",
        "Por defecto: ",
        ". Se aplica al instante y guarda bindings.ini.",
        depth,
    ) {
        return Some(out);
    }
    if let Some(out) = replace_preserving_prefix(text, "File: ", "", "Archivo: ", "", depth) {
        return Some(out);
    }
    if let Some(out) = replace_preserving_prefix(text, "written to ", "", "escrito en ", "", depth) {
        return Some(out);
    }
    if let Some(out) = replace_preserving_prefix(text, "HDR10 display peak used by the game is ", " nits.", "El pico de pantalla HDR10 que usa el juego es ", " nits.", depth) {
        return Some(out);
    }
    if let Some(rest) = text.strip_prefix("VRAM FULL (") {
        if let Some((nums, fix)) = rest.split_once(") - ") {
            return Some(format!("VRAM LLENA ({nums} GB) - {}", tr_inner(fix, depth)));
        }
    }
    if let Some(fix) = text.strip_prefix("VRAM FULL - ") {
        return Some(format!("VRAM LLENA - {}", tr_inner(fix, depth)));
    }
    if let Some(rest) = text.strip_prefix("LOW MEMORY (") {
        if let Some((fig, tail)) = rest.split_once(") - ") {
            let fig_es = if let Some(left) = fig.strip_suffix(" GB left") {
                format!("quedan {left} GB")
            } else if let Some(left) = fig.strip_suffix(" GB shared GPU left") {
                format!("quedan {left} GB de GPU compartida")
            } else {
                fig.to_owned()
            };
            return Some(format!("MEMORIA BAJA ({fig_es}) - {}", tr_inner(tail, depth)));
        }
    }
    if let Some(rest) = text.strip_prefix("Preparing pipelines (") {
        if let Some(left) = rest.strip_suffix(" left)") {
            return Some(format!("Preparando canalizaciones (quedan {left})"));
        }
    }
    if let Some(rest) = text.strip_prefix("Capped at ") {
        if let Some(cap) = rest.strip_suffix(" FPS (F10 -> Frame-rate cap)") {
            return Some(format!("Limitado a {cap} FPS (F10 -> Limite de FPS)"));
        }
    }
    if let Some(rest) = text.strip_prefix("FPS cap (") {
        if let Some(cap) = rest.strip_suffix(" FPS) - raise cap in F10") {
            return Some(format!("Limite de FPS ({cap} FPS) - sube el limite en F10"));
        }
    }
    if let Some(rest) = text.strip_prefix("GPU (") {
        if let Some((busy, fix)) = rest.split_once("% busy) - ") {
            return Some(format!("GPU ({busy}% ocupada) - {}", tr_inner(fix, depth)));
        }
    }
    if let Some(rest) = text.strip_prefix("CPU (GPU ") {
        if let Some((busy, fix)) = rest.split_once("% busy) - ") {
            return Some(format!("CPU (GPU {busy}% ocupada) - {}", tr_inner(fix, depth)));
        }
    }
    if let Some(n) = text.strip_prefix("FPS cap ") {
        if n.chars().all(|c| c.is_ascii_digit()) {
            return Some(format!("Limite FPS {n}"));
        }
    }
    if let Some(rest) = text.strip_prefix("GPU ") {
        if let Some(busy) = rest.strip_suffix("% busy") {
            return Some(format!("GPU {busy}% ocupada"));
        }
    }
    if let Some(rest) = text.strip_prefix("VRAM ") {
        if rest == "full" {
            return Some("VRAM llena".to_owned());
        }
        if rest.ends_with(" GB") && rest.contains('/') {
            return Some(format!("VRAM {rest}"));
        }
    }
    if let Some(rest) = text.strip_prefix("RAM ") {
        if let Some(left) = rest.strip_suffix(" GB left") {
            return Some(format!("RAM {left} GB libres"));
        }
    }
    if let Some(rest) = text.strip_prefix("shared ") {
        if let Some(left) = rest.strip_suffix(" GB left") {
            return Some(format!("compartida {left} GB libres"));
        }
    }
    if let Some(rest) = text.strip_prefix("999k+ ") {
        if rest == "pipelines left" {
            return Some("999k+ canalizaciones restantes".to_owned());
        }
    }
    if let Some(n) = text.strip_prefix("") {
        if let Some(num) = n.strip_suffix(" pipelines left") {
            if !num.is_empty() && num.chars().all(|c| c.is_ascii_digit()) {
                return Some(format!("{num} canalizaciones restantes"));
            }
        }
    }
    if let Some(rest) = text.strip_prefix("used ") {
        if let Some((used, target)) = rest.split_once("  target ") {
            if target.ends_with(" GB") {
                return Some(format!("uso {used}  meta {target}"));
            }
        }
        if rest.ends_with(" GB") {
            return Some(format!("uso {rest}"));
        }
    }
    if let Some(rest) = text.strip_prefix("in progress") {
        if rest.is_empty() {
            return Some("en curso".to_owned());
        }
    }
    // "2 now, 40 queued" / "2 + 123454 queued" / "12 left".
    if let Some((now, queued)) = text.split_once(" now, ") {
        if now.chars().all(|c| c.is_ascii_digit()) {
            if let Some(q) = queued.strip_suffix(" queued") {
                return Some(format!("{now} ahora, {q} en cola"));
            }
        }
    }
    if let Some((now, queued)) = text.split_once(" + ") {
        if now.chars().all(|c| c.is_ascii_digit()) {
            if let Some(q) = queued.strip_suffix(" queued") {
                return Some(format!("{now} + {q} en cola"));
            }
        }
    }
    if let Some(left) = text.strip_suffix(" left") {
        if left.ends_with('M') || left.chars().all(|c| c.is_ascii_digit()) {
            return Some(format!("{left} restantes"));
        }
    }
    // Rate + time rows: " 60 fps  16.7 ms" -> " 60 FPS  16.7 ms".
    if text.contains(" fps ") || text.ends_with(" fps") {
        return Some(text.replace(" fps ", " FPS ").replace(" fps", " FPS"));
    }
    if text.contains("/frame") {
        return Some(text.replace("/frame", "/foto"));
    }
    // Generic "N deg" / "N x N" values have no English words.
    let _ = depth;
    None
}

const DICT_CHUNKS: &[&str] = &[DICT_CORE, DICT_SETTINGS, DICT_UNTESTED, DICT_ALERTS];

const DICT_ALERTS: &str = r#"# --- Advisor alert banner lines --------------------------------
FPS drops, stutters & slow/blurry textures|caida de FPS, tirones y texturas borrosas
risk of heavy stutters or crash|riesgo de tirones fuertes o cierre
Fix: Press F10 -> turn off Neural Rendering, lower Texture detail, or lower DLSS|Arreglo: F10 -> apaga Renderizado neuronal, baja texturas o DLSS
Fix: Press F10 -> lower Texture detail, turn off Ray Reconstruction, or DLSS|Arreglo: F10 -> baja texturas, apaga Reconstruccion de rayos o DLSS
Fix: Press F10 -> lower Texture detail, lower DLSS mode, or lower resolution|Arreglo: F10 -> baja texturas, modo DLSS o resolucion
Fix: Close browser/background apps, or free disk space for Windows pagefile|Arreglo: cierra programas de fondo o libera disco para la pagina de Windows
Tip: The queue clears automatically. Shader Preparation may help on the next run.|Consejo: la cola se limpia sola. Preparar shaders ayuda en la proxima ejecucion.
brief stutters or pop-in possible|tirones breves o huecos
"#;

const DICT_CORE: &str = r#"# --- Titles, tabs, menu chrome --------------------------------
Settings|Ajustes
Performance|Rendimiento
Picture|Imagen
HDR & FX|HDR y FX
Untested|Sin probar
Controls|Controles
Limiter:|Limite:
Limiter|Limite
measuring...|midiendo...
Display, performance, upscaling, and world density.|Pantalla, rendimiento, reescalado y densidad del mundo.
HDR, camera, screen effects, and overlay options.|HDR, camara, efectos de pantalla y opciones del overlay.
Read by the title; their effect on this host is not known.|Leidos por el juego; su efecto en este host no se conoce.
# --- Hints and controls --------------------------------------
Up/Down move   Left/Right page   A/Enter change   B/Esc close   F10 hide|Flechas mover  Izq/Der pagina  A/Enter cambia  B/Esc cierra  F10 oculta
Up/Down move  Left/Right tab  Enter edit/rebind  Esc close  F10 hide|Flechas mover  Izq/Der pestana  Enter edita  Esc cierra  F10 oculta
Left/Right adjust   Down reset   A/Enter save   B/Esc cancel|Izq/Der ajusta  Abajo reinicia  A/Enter guarda  B/Esc cancela
Left/Right choose   A/Enter set   B/Esc cancel|Izq/Der elige  A/Enter fija  B/Esc cancela
Press key or Mouse1-5   Esc cancel   Delete clear|Tecla o Mouse1-5  Esc cancela  Delete borra
Controller and Mouse & Keyboard (use Classic for mouse input).|Mando y Teclado/Raton (usa Clasico para el raton).
Aim sensitivity|Sensibilidad de apuntado
Mouse stick sensitivity|Sensibilidad de palanca de raton
Invert Y|Invertir Y
Sprint mode|Modo esprintar
Keyboard driving|Conduccion con teclado
Vehicle auto-center|Autocentrado de vehiculo
Native PC actions|Acciones nativas de PC
Wheel weapon switch|Cambio de arma con rueda
Automatic controller layout|Disposicion automatica de mando
Button prompts|Indicadores de boton
Reset Mouse & Keyboard|Restablecer teclado y raton
press Enter|pulsa Enter
rebind|reasignar
listening|escuchando
next start|proximo inicio
now|ahora
now, resets|ahora, reinicia
environment|entorno
1:1 native mouse sensitivity (rad/count). Hotkeys: [ / ] adjust live.|Sensibilidad nativa de raton 1:1 (rad/cuenta). Teclas: [ / ] ajustan en vivo.
Mouse-to-right-stick speed (used on weapon wheel and Alt RightStickMouse).|Velocidad de raton a palanca derecha (rueda de armas y Alt RightStickMouse).
Invert vertical 1:1 mouse aiming.|Invierte el apuntado vertical 1:1 del raton.
Optional Auto-Sprint mode: tap (auto-tap A), holda (hold A), click/hold (LS for Standard FPS).|Modo autoesprintar opcional: toque (auto-tap A), holda (mantener A), pulsar/mantener (LS en Standard FPS).
W/S gas/brake or throttle, Shift/Ctrl lean or pitch, Space handbrake/boat jump, Q/E yaw, G gear. F5 toggles.|W/S acelerar/frenar o gas, Shift/Ctrl inclinar o cabecear, Space freno de mano/salto de barco, Q/E giro, G marcha. F5 alterna.
Vehicle follow camera: auto (1.5s mouse hold), off (never), or on (stock). F8 cycles live.|Camara de vehiculo: auto (1.5s con raton), desactivado (nunca) o activado (original). F8 alterna en vivo.
Direct PC native controls: wheel weapon switch, H headlights, G quick-throw, X shoulder, Ctrl dive, RMB car aim.|Controles nativos de PC: rueda cambia arma, H luces, G lanzamiento rapido, X hombro, Ctrl zambullida, RMB apuntar en coche.
Scroll wheel cycles weapons on foot and items inside Weapon Wheel (Map zoom and Menus unaffected).|La rueda cambia armas a pie y objetos en la rueda de armas (zoom del mapa y menus no cambian).
Adapt on-foot keys to the controller layout. Turn off to send the buttons you mapped.|Adapta las teclas a pie a la disposicion del mando. Desactivalo para enviar tus botones asignados.
On-screen icon style: auto (PC key caps with bindings.ini), keys, xbox, or playstation.|Estilo de iconos en pantalla: automatico (teclas de PC con bindings.ini), teclas, xbox o playstation.
Restore all default Mouse & Keyboard settings and bindings in bindings.ini.|Restaura todos los ajustes y asignaciones por defecto de teclado y raton en bindings.ini.
Saved to settings.ini. Applies during gameplay. Menus always use the original stick response.|Guardado en settings.ini. Se aplica en partida. Los menus siempre usan la respuesta original de la palanca.
Press any keyboard key or Mouse1..Mouse5 to bind. Esc cancels; Delete clears.|Pulsa una tecla o Mouse1..Mouse5 para asignar. Esc cancela; Delete borra.
Applies immediately and saves to bindings.ini. Hotkeys: F5 on-foot, F6 cursor, F8 auto-center, [/] sens.|Se aplica al instante y guarda bindings.ini. Teclas: F5 a pie, F6 cursor, F8 autocentrado, [/] sensibilidad.
Mouse & Keyboard inactive (check Enabled=1 or bindings.ini syntax).|Teclado y raton inactivos (comprueba Enabled=1 o la sintaxis de bindings.ini).
Mouse & Keyboard inactive (LARP_MNK=0, Enabled=0, or invalid bindings.ini).|Teclado y raton inactivos (LARP_MNK=0, Enabled=0 o bindings.ini no valido).
Rebind cancelled.|Reasignacion cancelada.
Could not save settings.ini. Check file access and try again.|No se pudo guardar settings.ini. Comprueba el acceso al archivo e intentalo de nuevo.
Could not save bindings.ini ({e}).|No se pudo guardar bindings.ini ({e}).
Could not reset bindings.ini ({e}).|No se pudo restablecer bindings.ini ({e}).
# --- Effect lines, whens and environment notes ----------------
Takes effect at once.|Se aplica al instante.
Takes effect at once: the title makes its renderer's resources again.|Se aplica al instante: el juego recrea los recursos de su renderizador.
Takes effect at the next start ({why}).|Se aplica en el proximo inicio ({why}).
a crash was reported after changing reflections during play|se informo un cierre tras cambiar los reflejos en partida
the title makes its window and back buffers at this size once, at start|el juego crea su ventana y buffers traseros a este tamano una vez, al iniciar
the title queries HDR capability once at startup|el juego consulta la capacidad HDR una vez al inicio
the title's code is patched for it once, before it runs|el codigo del juego se parchea una vez, antes de ejecutarse
the title's shaders are translated with it once, at start|los shaders del juego se traducen con el una vez, al inicio
no hook of the condition of the settings manager's update|no hay enganche de la condicion de actualizacion del gestor de ajustes
none of DLSS, FSR and XeSS is there, or no hook of the title's frame reset|no esta DLSS, FSR ni XeSS, o no hay enganche del reinicio de fotograma del juego
Fixed by {var} in the environment: not changed here.|Fijado por {var} en el entorno: no se cambia aqui.
Fixed by {var}={text} in the environment; the file's value is not used.|Fijado por {var}={text} en el entorno; no se usa el valor del archivo.
No hooks for this build: the title's settings are not changed.|Sin enganches para esta build: los ajustes del juego no cambian.
This run: {}.|Esta sesion: {}.
Default: {}. Applies immediately and saves to bindings.ini.|Por defecto: {}. Se aplica al instante y guarda bindings.ini.
File: {}|Archivo: {}
written to {}|escrito en {}
Fixed by {var} in the environment: not changed here.|Fijado por {var} en el entorno: no se cambia aqui.
# --- Values and choices --------------------------------------
on|activado
off|desactivado
auto|automatico
always|siempre
auto (1.5s)|auto (1.5s)
borderless|sin bordes
windowed|ventana
quality|calidad
performance|rendimiento
balanced|equilibrado
boost|impulso
high|alto
medium|medio
low|bajo
ultra|ultra
ultra performance|rendimiento ultra
ultra quality|calidad ultra
native|nativo
full|completo
linear|lineal
quadratic|cuadratica
1 level down|1 nivel menos
2 levels down|2 niveles menos
default|por defecto
default (performance)|por defecto (rendimiento)
default (quality)|por defecto (calidad)
Game Default (TAAU)|Por defecto del juego (TAAU)
Game default|Por defecto del juego
title|titulo
reset|restablecer
checked above|marcado arriba
dlss|DLSS
fsr|FSR
xess|XeSS
rcas|RCAS
cas|CAS
# --- Status strings from settings subsystems -----------------
No effect while HDR10 is inactive.|Sin efecto mientras HDR10 is inactivo.
No effect while HDR10 is inactive.|Sin efecto mientras HDR10 esta inactivo.
HDR10 display peak used by the game is {peak} nits.|El pico de pantalla HDR10 que usa el juego es {peak} nits.
Rain Fix unavailable. Requires the weather hook for build 1.0.2.1.|Rain Fix no disponible. Requiere el enganche climatico de la build 1.0.2.1.
Stick response inactive on this build. Your choices are saved.|Respuesta del mando inactiva en esta build. Tus opciones se guardan.
Alerts dismissed with F11 for this session.|Alertas ocultas con F11 para esta sesion.
Limiter bar hidden with F11; press it again to show.|Barra de limite oculta con F11; pulsa otra vez para mostrar.
# --- Advisor limiter fixes and tips --------------------------
turn off NR or Texture detail|apaga NR o baja Detalle de texturas
lower Texture detail or RR|baja Detalle de texturas o RR
lower Texture detail or DLSS|baja texturas o DLSS
close background apps|cierra programas de fondo
turn off Neural Rendering or lower DLSS mode|apaga Renderizado neuronal o baja el modo DLSS
enable Frame Gen or lower DLSS mode|activa Generacion de fotogramas o baja el modo DLSS
lower DLSS mode or resolution|baja el modo DLSS o la resolucion
close background apps (graphics won't help)|cierra programas en segundo plano (los graficos no ayudan)
enable Frame Gen (lower graphics won't help)|activa Generacion de fotogramas (bajar graficos no ayuda)
off NR or lower Texture detail|apaga NR o baja texturas
lower Texture detail or off RR|baja texturas o apaga RR
clears by itself|se limpia solo
no higher cap in F10|no hay limite mayor en F10
raise the cap in F10|sube el limite en F10
turn off Neural Rendering|apaga Renderizado neuronal
enable Frame Gen|activa Frame Gen
lower DLSS or resolution|baja DLSS o la resolucion
Frame Gen; graphics won't help|Frame Gen; graficos no ayudan
# --- Performance F9 labels and advisories --------------------
Render|Render
1% low|1% bajos
0.1% low|0.1% bajos
longest|mas largo
busiest thread|hilo mas ocupado
DXGI budget|Presupuesto DXGI
shared|compartida
pipelines|canalizaciones
in progress|en curso
fps|FPS
# --- VRAM pool names and breakdown rows ----------------------
streamed textures|texturas en streaming
texture objects|objetos de textura
title memory copies|copias de memoria
fed graphics heap|monton grafico
geometry pieces|piezas de geometria
ray tracing|trazado de rayos
bind scratch, tables|enlace y tablas
frame generation|gen. de fotogramas
sharpening|nitidez
ray reconstruction|recon. de rayos
upload, staging|subida y preparacion
read-backs|lecturas de vuelta
diagnostics|diagnostico
alias pool, shared|alias compartido
heaps' free space|espacio libre
named by no pool|sin grupo
the smaller ones|los menores
# --- Frame Warp F9 rows --------------------------------------
frame warp|Frame Warp
Reflex 2 ready|Reflex 2 listo
Reflex 2|Reflex 2
input age|edad de entrada
warp gpu|warp GPU
no latewarp DLL|falta DLL latewarp
NGX failed|NGX fallo
off with FG (env)|apagado con FG (entorno)
FG unsupported|FG no compatible
field refused|campo rechazado
off: stretched|apagado: estirado
calibrating mouse|calibrando raton
# --- HDR / upscaler / system status phrases ------------------
Paused while XeSS frame generation uses Intel XeLL.|En pausa mientras la generacion XeSS usa Intel XeLL.
Given to the driver at the title's next frame.|Entregado al driver en el siguiente fotograma del juego.
The driver refused the mode.|El driver rechazo el modo.
Paused for GPU memory. Waiting for 300 stable frames.|En pausa por memoria GPU. Esperando 300 fotogramas estables.
Paused: openNR conflicts with DLSS FG and MFG Unlocker.|En pausa: openNR choca con DLSS FG y MFG Unlocker.
Enable DLSS, FSR or XeSS upscaling to use Neural Rendering.|Activa DLSS, FSR o XeSS para usar Renderizado neuronal.
Active: HDR10 (paper white {n} nits).|Activo: HDR10 (blanco de papel {n} nits).
Requested, but Windows HDR is off on this display (running SDR).|Solicitado, pero HDR de Windows esta apagado en esta pantalla (en SDR).
Fell back to DLSS SR after driver refusals.|Volvio a DLSS SR tras los rechazos del driver.
Off (DLSS Super Resolution active).|Desactivado (DLSS Super Resolution activo).
On (waiting for G-buffer pass).|Activado (esperando la pasada G-buffer).
Unavailable (NGX SuperSamplingDenoising missing; check bin/dlss/nvngx_dlssd.dll).|No disponible (falta NGX SuperSamplingDenoising; revisa bin/dlss/nvngx_dlssd.dll).
Off (DLSS filter: {m}).|Desactivado (filtro DLSS: {m}).
FSR's own sharpening (RCAS).|Nitidez propia de FSR (RCAS).
The title's own upscaler is not sharpened.|El reescalador del juego no se agudiza.
Waits for the title's frame reset.|Espera al reinicio de fotograma del juego.
Taken at the next start.|Tomado en el proximo inicio.
Series S native mode unavailable. Using Quality.|Modo nativo de Series S no disponible. Se usa Calidad.
DLSS answers.|DLSS responde.
FSR answers.|FSR responde.
XeSS answers.|XeSS responde.
Needs the layer's upscaler (DLSS or FSR) on.|Necesita el reescalador de la capa (DLSS o FSR) activo.
# --- Bindings / menus minor strings --------------------------
quality|calidad
default|por defecto
rebind|reasignar
Reset|Restablecer
Windowed|Ventana
Borderless|Sin bordes
# --- Spanish labels that are also common English words ------
Off|Desactivado
On|Activado
"#;

const DICT_SETTINGS: &str = r#"# --- Settings labels and descriptions (Picture / HDR & FX) ---
Resolution|Resolucion
Window mode|Modo de ventana
HDR10|HDR10
HDR peak brightness|Brillo maximo HDR
HDR black level|Nivel de negro HDR
HDR brightness|Brillo HDR
HDR HUD brightness|Brillo del HUD en HDR
Frame-rate cap|Limite de fotogramas
Upscaler|Reescalador
Upscaler mode|Modo del reescalador
Upscaler sharpening|Nitidez del reescalador
DLSS sharpener|Nitidez DLSS
Ray Reconstruction|Reconstruccion de rayos
Neural Rendering (DLSS 5)|Renderizado neuronal (DLSS 5)
Neural Rendering resolution|Resol. renderizado neuronal
Frame generation|Generacion de fotogramas
Frame generator|Generador de fotogramas
NVIDIA Reflex|NVIDIA Reflex
Reflex 2 Frame Warp|Reflex 2 Frame Warp
Frame Warp reach|Alcance de Frame Warp
Texture detail|Detalle de texturas
Depth of field|Profundidad de campo
First-person view|Vista en primera persona
First-person FOV|FOV en primera persona
Vignette|Vineta
Aim and speed vignette|Vineta al apuntar y correr
Dark screen edges|Bordes oscuros de pantalla
Heat haze|Bruma de calor
Draw distance scale|Escala de distancia de dibujado
Crowd density|Densidad de peatones
Traffic density|Densidad de trafico
Render scale (title's)|Escala de render (del juego)
Temporal anti-aliasing|Antialiasing temporal
Motion blur|Desenfoque de movimiento
Motion blur limit|Limite de desenfoque
Motion blur scale|Escala de desenfoque
Gamma|Gamma
Sync interval|Intervalo de sincronizacion
Rain Fix override (F10)|Ajuste Rain Fix (F10)
Performance overlay size|Tamano del overlay F9
Perf Alerts|Alertas de rendimiento
Left stick sensitivity|Sensibilidad palanca izq.
Left stick curve|Curva de palanca izquierda
Right stick sensitivity|Sensibilidad palanca der.
Right stick curve|Curva de palanca derecha
Output size the title renders at: its window, its back buffers and the targets sized from the output (the render size is a part of it).|Tamano de salida al que renderiza el juego: su ventana, sus buffers y los destinos dimensionados desde la salida (la escala de render es parte).
Borderless: fills the whole monitor with Direct Flip and instant Alt+Tab (default). Windowed: standard movable window with a frame. Alt+Enter toggles while playing.|Sin bordes: llena todo el monitor con Direct Flip y Alt+Tab instantaneo (por defecto). Ventana: ventana movil estandar con marco. Alt+Enter alterna en partida.
HDR10 output (BT.2020 PQ). Requires Windows HDR turned on for your display; falls back cleanly to SDR otherwise.|Salida HDR10 (BT.2020 PQ). Requiere HDR de Windows activado en tu pantalla; si no, vuelve a SDR sin fallos.
Brightest highlights in HDR, in nits. Set it to your display's peak brightness. The game's default is 1000.|Puntos mas brillantes en HDR, en nits. Ajustalo al brillo maximo de tu pantalla. El valor por defecto del juego es 1000.
How dark the shadows get in HDR. Lower gives deeper blacks. The game's default is 50.|Cuanto se oscurecen las sombras en HDR. Mas bajo da negros mas profundos. El valor por defecto del juego es 50.
Overall brightness of the picture in HDR. Highlights stay under the peak brightness. The game's default is 50.|Brillo general de la imagen en HDR. Los puntos brillantes quedan bajo el brillo maximo. El valor por defecto del juego es 50.
Brightness of the HUD, the game's menus and the F9 and F10 overlays in HDR, in nits. The default is 150.|Brillo del HUD, los menus del juego y los overlays F9 y F10 en HDR, en nits. El valor por defecto es 150.
Frames a second the title aims for: the frame interval it asks for and the least step of its game clock.|Fotogramas por segundo que busca el juego: el intervalo que pide y el paso minimo de su reloj.
Game Default (TAAU) uses the game's upscaler. At 1920x1080 it renders at 1280x720. Select DLSS, FSR or XeSS to change the render scale.|Por defecto (TAAU) usa el reescalador del juego: a 1920x1080 renderiza a 1280x720. Elige DLSS, FSR o XeSS para cambiar la escala.
Series S defaults to Quality (1280x720 at 1920x1080), Series X to Performance. Native DLAA on Series S is experimental up to 2560x1440.|Series S usa Calidad por defecto (1280x720 a 1920x1080), Series X usa Rendimiento. DLAA nativo en Series S es experimental hasta 2560x1440.
Sharpening strength for the upscaled picture (off to 1.0): runs AMD RCAS or CAS under DLSS, FSR's own RCAS under FSR, none with the title's own upscaler.|Fuerza de nitidez para la imagen reescalada (desactivado a 1.0): usa AMD RCAS o CAS con DLSS, el RCAS de FSR con FSR, ninguno con el reescalador del juego.
Sharpening filter used with DLSS: AMD RCAS (anti-ringing + denoise, default) or AMD CAS (contrast-adaptive micro-contrast). Switches live.|Filtro de nitidez con DLSS: AMD RCAS (antiondas + quitar ruido, por defecto) o AMD CAS (microcontraste adaptativo). Cambia en vivo.
Use DLSS to denoise ray-traced reflections and shadows. Requires nvngx_dlssd.dll. The title's spatial filters are configured at startup.|Usa DLSS para quitar ruido a reflejos y sombras de trazado de rayos. Requiere nvngx_dlssd.dll. Los filtros espaciales del juego se configuran al inicio.
Off by default. Native Windows + upscaler. Get Runtimes in System. RTX 50 uses NVIDIA-signed NGX. RTX 20/30/40 uses hash-pinned openNR.|Desactivado por defecto. Windows nativo + reescalador. Runtimes en Sistema. RTX 50 usa NGX firmado; RTX 20/30/40 usa openNR con hash fijado.
Sets the model resolution. Lower settings reduce GPU work and fine detail. The display resolution stays the same.|Fija la resolucion del modelo. Valores bajos reducen trabajo de GPU y detalle fino. La resolucion de pantalla no cambia.
Pictures generated between the title's frames: one, two or three to each (2x to 4x; FSR is 2x; XeSS is 2x on NVIDIA/AMD and up to 4x on Intel Arc). Needs DLSS, FSR or XeSS upscaling.|Imagenes generadas entre los fotogramas del juego: una, dos o tres por cada uno (2x a 4x; FSR es 2x; XeSS es 2x en NVIDIA/AMD y hasta 4x en Intel Arc). Necesita reescalado DLSS, FSR o XeSS.
What generates the pictures between the title's frames: NVIDIA DLSS frame generation (Streamline; RTX 40/50 or MFG-Unlocker), AMD FSR (2x on any card), or Intel XeSS (2x on NVIDIA/AMD, 2x-4x on Intel Arc; libxess_fg.dll + libxell.dll in xess\ beside vodka.exe; takes effect on restart).|Que genera las imagenes entre los fotogramas del juego: generacion DLSS de NVIDIA (Streamline; RTX 40/50 o MFG-Unlocker), AMD FSR (2x en cualquier tarjeta) o Intel XeSS (2x en NVIDIA/AMD, 2x-4x en Intel Arc; libxess_fg.dll + libxell.dll en xess\ junto a vodka.exe; se aplica al reiniciar).
The driver starts each frame's game tick as late as the card can take the frame, so what the pad does shows sooner. Boost also holds the card at its highest clock. NVIDIA cards.|El driver inicia el tick de cada fotograma lo mas tarde que la tarjeta admite, asi el mando responde antes. Boost ademas mantiene la tarjeta a su reloj mas alto. Tarjetas NVIDIA.
Experimental. Warps the 3D view to your aim. RTX, nvngx_latewarp.dll and an upscaler. Alone or with DLSS FG, not FSR/XeSS FG. Off by default.|Experimental. Deforma la vista 3D a tu punteria. RTX, nvngx_latewarp.dll y reescalador. Con DLSS FG, no FSR/XeSS. Apagado por defecto.
Degrees Frame Warp may turn a frame (less in 3rd person, vehicles, low FPS). Above 1.9 leaves NGX's cleanest kernel: more edge smear.|Grados que Frame Warp gira un fotograma (menos en 3a persona, vehiculos, FPS bajos). Sobre 1.9 deja el nucleo mas limpio de NGX: mas estela.
Streamed textures one or two levels coarser than the title asks for, at every distance: each level down takes about three quarters off the nearest textures' memory on the card. For a card whose memory fills (the VRAM row of the panel, F9).|Texturas en streaming uno o dos niveles mas gruesas de lo que pide el juego, a toda distancia: cada nivel menos quita unas tres cuartas partes de la memoria de texturas cercanas en la tarjeta. Para tarjetas cuya memoria se llena (fila VRAM del panel, F9).
Experimental. Off: no depth-of-field blur, everything stays in focus.|Experimental. Desactivado: sin desenfoque de profundidad de campo, todo queda enfocado.
Switches to the character's view on foot and while driving. F7 also toggles it. Game build 1.0.2.1 only.|Cambia a la vista del personaje a pie y conduciendo. F7 tambien lo alterna. Solo build 1.0.2.1 del juego.
Base horizontal field of view at 16:9. Zoom still works.|Campo de vision horizontal base a 16:9. El zoom sigue funcionando.
Experimental. Off: the corners of the picture are not darkened (the final pass runs a little slower).|Experimental. Desactivado: las esquinas de la imagen no se oscurecen (la pasada final va algo mas lenta).
Experimental, game build 1.0.2.1 only. Off: no dark vignette when aiming or moving fast; the exposure then stays as it is too.|Experimental, solo build 1.0.2.1 del juego. Desactivado: sin vineta oscura al apuntar o correr; la exposicion tampoco cambia.
Experimental, partial: if square blocks show, turn it back on. Off: the top, bottom and sides are not darkened.|Experimental, parcial: si salen bloques cuadrados, vuelve a activarlo. Desactivado: arriba, abajo y los lados no se oscurecen.
Experimental. Off: skips heat shimmer distortion while keeping sky and atmosphere intact.|Experimental. Desactivado: omite la distorsion de bruma de calor y mantiene cielo y atmosfera intactos.
Scales object and grass detail distances and raises small-object culling below 100% to cut CPU draw calls live.|Escala en vivo distancias de detalle de objetos y hierba y sube el descarte de objetos pequenos bajo 100% para recortar dibujado de CPU.
Scales ambient pedestrian and scenario spawn density live (0% to 150%) to cut CPU AI and draw load (1.0.2.1).|Escala en vivo la densidad de peatones y apariciones de escenario (0% a 150%) para recortar carga de IA y dibujado de CPU (1.0.2.1).
Scales road and parked vehicle spawn density live (0% to 150%) to cut CPU simulation and draw load (1.0.2.1).|Escala en vivo la densidad de vehiculos en carretera y aparcados (0% a 150%) para recortar simulacion y dibujado de CPU (1.0.2.1).
The title's own render size as a part of the output size; while DLSS or FSR upscales its size is used instead.|Tamano de render propio del juego como parte del tamano de salida; mientras DLSS o FSR reescala se usa su tamano.
The title's temporal anti-aliasing: 0 turns it off, above 0 on (1 is the title's default).|Antialiasing temporal del juego: 0 lo apaga, mas de 0 lo enciende (1 es el valor por defecto del juego).
The title's motion blur.|Desenfoque de movimiento del juego.
Longest blur, the limit of the motion blur's length (the title's default is 16).|Desenfoque mas largo, limite de longitud del desenfoque de movimiento (por defecto del juego es 16).
Strength of the motion blur, a factor on its length (the title's default is 1).|Fuerza del desenfoque de movimiento, factor sobre su longitud (por defecto del juego es 1).
The picture's gamma, 2.4 at the title's default of 15 (gamma x 0.0533 + 1.6).|Gamma de la imagen, 2.4 con el valor por defecto del juego de 15 (gamma x 0.0533 + 1.6).
Display refreshes a frame; it sets the frame rate only while the frame-rate cap is 0.|La pantalla refresca un fotograma; fija la tasa solo mientras el limite de fotogramas es 0.
Default follows the launcher. On or Off overrides it immediately. Missions and cutscenes keep their own rain.|Por defecto sigue al lanzador. Activado o Desactivado lo cambia al instante. Misiones y cinematica mantienen su propia lluvia.
Resize the F9 performance overlay and its text. Large sizes shrink to fit the screen.|Cambia el tamano del overlay de rendimiento F9 y su texto. Los tamanos grandes se reducen para caber en pantalla.
Auto warns only when VRAM, memory or shader compiling hurts FPS (F11 hides it). Always shows what limits FPS at the top. Off: none.|Automatico avisa solo si VRAM, memoria o shaders danan los FPS (F11 oculta). Siempre muestra arriba que limita los FPS. Desactivado: nada.
Controller only. Below 100%, a full push reduces movement and steering.|Solo mando. Bajo 100%, una pulsacion completa reduce movimiento y giro.
Controller only. Quadratic softens small moves and keeps the full push.|Solo mando. Cuadratica suaviza movimientos pequenos y mantiene la pulsacion completa.
Controller only. Below 100%, a full push turns the camera more slowly.|Solo mando. Bajo 100%, una pulsacion completa gira la camara mas despacio.
Controller only. Quadratic softens small moves and keeps the full push.|Solo mando. Cuadratica suaviza movimientos pequenos y mantiene la pulsacion completa.
"#;

const DICT_UNTESTED: &str = r#"# --- Untested page labels and descriptions --------------------
Desired frame rate|Tasa de fotogramas deseada
Sun shadow quality|Calidad de sombras del sol
Global illumination quality|Calidad de iluminacion global
Graphics quality preset|Preajuste de calidad grafica
Lighting quality|Calidad de iluminacion
Local shadow quality|Calidad de sombras locales
Mirror quality|Calidad de espejos
Particle quality|Calidad de particulas
Reflection quality|Calidad de reflejos
Subsurface scattering|Dispersion subsuperficial
Tessellation|Teselacion
Texture quality|Calidad de texturas
Volumetrics quality|Calidad volumetrica
Water quality|Calidad del agua
Asynchronous compute|Computo asincrono
Light through thin surfaces|Luz por superficies finas
Ray-tracing structure quality|Calidad de estructuras RT
Damage models|Modelos de dano
Decal quality|Calidad de calcomanias
Decoration texture shift|Desplaz. texturas decor.
Deep surface quality|Calidad sup. profundas
Sun screen-space shadows|Sombras sol espacio pantalla
Fur display quality|Calidad de pelaje
Grass detail distance|Distancia de detalle de hierba
Hair memory budget|Presupuesto de memoria del pelo
Hair simulation quality|Calidad de simulacion del pelo
Object detail distance|Distancia de detalle de objetos
Texture distance, all|Distancia de texturas, todas
Texture distance, high mat.|Distancia texturas, mat. alta
Texture distance, medium mat.|Distancia texturas, mat. media
Texture distance, low mat.|Distancia texturas, mat. baja
Texture distance, buildings|Distancia texturas, edificios
Texture distance, objects|Distancia de texturas, objetos
Texture distance, HD models|Distancia texturas, modelos HD
Texture distance, lone HD|Distancia texturas, HD aislado
Texture distance, distant|Distancia de texturas, lejanos
Texture distance, far 1|Distancia de texturas, lejos 1
Texture distance, far 2|Distancia de texturas, lejos 2
Texture distance, far 3|Distancia de texturas, lejos 3
Texture distance, far 4|Distancia de texturas, lejos 4
Small object cull size|Descarte de objetos pequenos
Texture upgrades a frame|Mejoras textura por fotograma
Texture streaming quality|Calidad flujo de texturas
Lens flare resolution shift|Desplaz. resol. de destellos
People texture limit|Limite de texturas de personas
People props texture limit|Limite texturas accesorios
Parallax occlusion quality|Calidad de oclusion paralaje
Ray-traced sun shadows|Sombras sol por trazado rayos
Ray-traced local shadows|Sombras locales trazado rayos
Ray-traced distant lights|Luces lejanas trazado rayos
Ray-traced moving shadows|Sombras moviles trazado rayos
See-through shadow quality|Calidad de sombras translucidas
Tinted see-through shadows|Sombras translucidas tintadas
Grass shadows|Sombras de hierba
Long shadows|Sombras largas
Particle shadows|Sombras de particulas
Soft shadows|Sombras suaves
Sharpening strength (adv.)|Fuerza de nitidez (avanz.)
Screen-space samples|Muestras en espacio de pantalla
Transfer queues|Colas de transferencia
Tree quality|Calidad de arboles
Tree tessellation|Teselacion de arboles
Imposter quality|Calidad de impostores
Vehicle detail bias|Sesgo de detalle de vehiculos
Vehicle texture limit|Limite de texturas de vehiculos
High-detail vehicles|Vehiculos de alto detalle
Volumetric lighting quality|Calidad de luz volumetrica
Volumetric full resolution|Resolucion completa volumetrica
Water lighting quality|Calidad de iluminacion del agua
Water reflection width|Ancho del reflejo del agua
Water reflection height|Alto del reflejo del agua
Water screen-space reflection|Reflejo del agua en pantalla
Water simulation quality|Calidad de simulacion del agua
Water wave simulation|Simulacion de olas del agua
Water tessellation|Teselacion del agua
Weapon texture limit|Limite de texturas de armas
Height-map shadow quality|Calidad sombras mapa altura
Map multisampling|Multimuestreo del mapa
Variable-rate shading|Sombreado de tasa variable
Time-of-day quality|Calidad de hora del dia
Texture level bias|Sesgo de nivel de textura
A frame rate the title keeps beside the cap; no reader of it was found.|Tasa de fotogramas que el juego guarda junto al limite; no se hallo quien la lea.
Quality of the sun's shadows.|Calidad de las sombras del sol.
Quality of the global illumination.|Calidad de la iluminacion global.
The title's graphics preset number; no reader of it was found.|Numero de preajuste grafico del juego; no se hallo quien lo lea.
Quality of the lighting.|Calidad de la iluminacion.
Quality of the shadows of local lights.|Calidad de las sombras de luces locales.
Quality of mirror reflections.|Calidad de los reflejos en espejos.
Quality of particles.|Calidad de las particulas.
Quality of reflections.|Calidad de los reflejos.
Quality of subsurface scattering (skin and the like).|Calidad de la dispersion subsuperficial (piel y similares).
Tessellation level.|Nivel de teselacion.
Texture quality; no reader of it was found.|Calidad de texturas; no se hallo quien la lea.
Quality of volumetric effects (fog, light shafts).|Calidad de efectos volumetricos (niebla, haces de luz).
Quality of water.|Calidad del agua.
Lets the title run work on its asynchronous compute queue.|Deja que el juego ejecute trabajo en su cola de computo asincrono.
Quality of light through thin surfaces (leaves, cloth).|Calidad de la luz a traves de superficies finas (hojas, tela).
Quality of the ray-tracing structures.|Calidad de las estructuras de trazado de rayos.
Damage models of vehicles and objects.|Modelos de dano de vehiculos y objetos.
Quality of decals.|Calidad de las calcomanias.
Resolution of decoration textures, as a power-of-two shift down.|Resolucion de texturas de decoracion, como desplazamiento a la baja de potencia de dos.
Quality of deep surfaces (snow, mud, sand that deforms).|Calidad de superficies profundas (nieve, barro, arena que se deforma).
Quality of the sun's screen-space shadows.|Calidad de las sombras del sol en espacio de pantalla.
Quality of fur.|Calidad del pelaje.
Distance scale of grass detail.|Escala de distancia del detalle de hierba.
Memory budget of hair on the card.|Presupuesto de memoria del pelo en la tarjeta.
Quality of the hair simulation.|Calidad de la simulacion del pelo.
Distance scale of object detail.|Escala de distancia del detalle de objetos.
Texture detail distance scale, all textures.|Escala de distancia del detalle de texturas, todas las texturas.
Texture detail distance scale, high-detail materials.|Escala de distancia del detalle de texturas, materiales de alto detalle.
Texture detail distance scale, medium-detail materials.|Escala de distancia del detalle de texturas, materiales de detalle medio.
Texture detail distance scale, low-detail materials.|Escala de distancia del detalle de texturas, materiales de bajo detalle.
Texture detail distance scale, buildings.|Escala de distancia del detalle de texturas, edificios.
Texture detail distance scale, objects.|Escala de distancia del detalle de texturas, objetos.
Texture detail distance scale, high-detail models.|Escala de distancia del detalle de texturas, modelos de alto detalle.
Texture detail distance scale, high-detail models without a parent.|Escala de distancia del detalle de texturas, modelos de alto detalle sin padre.
Texture detail distance scale, distant models.|Escala de distancia del detalle de texturas, modelos lejanos.
Texture detail distance scale, far models, level 1.|Escala de distancia del detalle de texturas, modelos lejanos, nivel 1.
Texture detail distance scale, far models, level 2.|Escala de distancia del detalle de texturas, modelos lejanos, nivel 2.
Texture detail distance scale, far models, level 3.|Escala de distancia del detalle de texturas, modelos lejanos, nivel 3.
Texture detail distance scale, far models, level 4.|Escala de distancia del detalle de texturas, modelos lejanos, nivel 4.
Size under which small objects are not drawn.|Tamano bajo el cual no se dibujan objetos pequenos.
Texture detail upgrades the streamer makes a frame at most.|Mejoras de detalle de texturas que hace el cargador como maximo por fotograma.
Quality of texture streaming.|Calidad del streaming de texturas.
Resolution of lens flares, as a power-of-two division of the screen.|Resolucion de los destellos de lente, como division de la pantalla por potencia de dos.
Highest texture quality of people.|Calidad de textura mas alta de las personas.
Highest texture quality of people's props.|Calidad de textura mas alta de los accesorios de personas.
Quality of parallax occlusion mapping.|Calidad del mapeo de oclusion por paralaje.
Ray-traced shadows of the sun.|Sombras del sol por trazado de rayos.
Ray-traced shadows of local lights.|Sombras de luces locales por trazado de rayos.
Ray-traced shadows of distant lights.|Sombras de luces lejanas por trazado de rayos.
Ray-traced shadows of moving objects.|Sombras de objetos moviles por trazado de rayos.
Quality of shadows of see-through surfaces.|Calidad de las sombras de superficies translucidas.
Tinted shadows of see-through surfaces.|Sombras tintadas de superficies translucidas.
Quality of grass shadows.|Calidad de las sombras de la hierba.
Long shadows.|Sombras largas.
Shadows of particles.|Sombras de particulas.
Soft shadows.|Sombras suaves.
A second sharpening strength, of the advanced part; no reader of it was found.|Segunda fuerza de nitidez, de la parte avanzada; no se hallo quien la lea.
Samples of the screen-space reflection and occlusion.|Muestras del reflejo y oclusion en espacio de pantalla.
Lets the title use its transfer queues.|Deja que el juego use sus colas de transferencia.
Quality of trees.|Calidad de los arboles.
Tessellation of trees.|Teselacion de los arboles.
Quality of imposters (flat stand-ins for distant objects).|Calidad de los impostores (sustitutos planos de objetos lejanos).
Detail bias of vehicles.|Sesgo de detalle de los vehiculos.
Highest texture quality of vehicles.|Calidad de textura mas alta de los vehiculos.
Vehicles in high detail at once.|Vehiculos en alto detalle a la vez.
Quality of the lighting of volumetric effects.|Calidad de la iluminacion de efectos volumetricos.
Ray marching of volumetric effects at an unclamped resolution.|Ray marching de efectos volumetricos a resolucion sin limite.
Quality of the lighting of water.|Calidad de la iluminacion del agua.
Width of the water reflection.|Ancho del reflejo del agua.
Height of the water reflection.|Alto del reflejo del agua.
Screen-space reflections on water.|Reflejos en espacio de pantalla sobre el agua.
Quality of the water simulation.|Calidad de la simulacion del agua.
Quality of the water surface wave simulation.|Calidad de la simulacion de olas en la superficie del agua.
Tessellation of water.|Teselacion del agua.
Highest texture quality of weapons.|Calidad de textura mas alta de las armas.
Quality of the world height-map shadows.|Calidad de las sombras del mapa de altura del mundo.
Multisampling of the map.|Multimuestreo del mapa.
Variable-rate shading.|Sombreado de tasa variable.
Quality of the time-of-day effects.|Calidad de los efectos de hora del dia.
Texture level bias added by hand (below 0 sharper, above 0 blurrier).|Sesgo de nivel de textura anadido a mano (bajo 0 mas nitido, sobre 0 mas borroso).
"#;

// ---------------------------------------------------------------------------
// Rasterizer
// ---------------------------------------------------------------------------

struct Canvas {
    width: u32,
    height: u32,
    pixels: Vec<[u8; 3]>,
}

impl Canvas {
    fn new(width: u32, height: u32, fill: [u8; 3]) -> Self {
        Self {
            width,
            height,
            pixels: vec![fill; (width * height) as usize],
        }
    }

    #[inline]
    fn put(&mut self, x: u32, y: u32, colour: [u8; 3], alpha: f32) {
        if x >= self.width || y >= self.height || alpha <= 0.0 {
            return;
        }
        let at = (y * self.width + x) as usize;
        let under = self.pixels[at];
        let a = alpha.clamp(0.0, 1.0);
        self.pixels[at] = std::array::from_fn(|n| {
            (f32::from(under[n]) + (f32::from(colour[n]) - f32::from(under[n])) * a).round().clamp(0.0, 255.0) as u8
        });
    }

    fn fill_rect(&mut self, x0: u32, y0: u32, x1: u32, y1: u32, colour: [u8; 3]) {
        let (x0, x1) = (x0.min(self.width), x1.min(self.width));
        let (y0, y1) = (y0.min(self.height), y1.min(self.height));
        if x0 >= x1 {
            return;
        }
        for y in y0..y1 {
            let row = (y * self.width) as usize;
            self.pixels[row + x0 as usize..row + x1 as usize].fill(colour);
        }
    }
}

/// Signed distance from a rounded rectangle (negative inside).
fn rounded_distance(px: f32, py: f32, x0: f32, y0: f32, x1: f32, y1: f32, radius: f32) -> f32 {
    let (cx, cy) = ((x0 + x1) * 0.5, (y0 + y1) * 0.5);
    let (hx, hy) = ((x1 - x0) * 0.5, (y1 - y0) * 0.5);
    let r = radius.max(0.0).min(hx).min(hy);
    let qx = (px - cx).abs() - (hx - r);
    let qy = (py - cy).abs() - (hy - r);
    let dx = qx.max(0.0);
    let dy = qy.max(0.0);
    (dx * dx + dy * dy).sqrt() + qx.max(qy).min(0.0) - r
}

fn round_rect_coverage(px: f32, py: f32, x0: f32, y0: f32, x1: f32, y1: f32, radius: f32) -> f32 {
    if px < x0 - 1.0 || px > x1 + 1.0 || py < y0 - 1.0 || py > y1 + 1.0 {
        return 0.0;
    }
    (0.5 - rounded_distance(px + 0.5, py + 0.5, x0, y0, x1, y1, radius)).clamp(0.0, 1.0)
}

fn fill_round_rect(
    canvas: &mut Canvas,
    x0: u32,
    y0: u32,
    x1: u32,
    y1: u32,
    radius: u32,
    colour: [u8; 3],
    alpha: f32,
) {
    if x0 >= x1 || y0 >= y1 {
        return;
    }
    let (fx0, fy0, fx1, fy1) = (x0 as f32, y0 as f32, x1 as f32, y1 as f32);
    for y in y0.saturating_sub(1)..(y1 + 1).min(canvas.height) {
        for x in x0.saturating_sub(1)..(x1 + 1).min(canvas.width) {
            let c = round_rect_coverage(x as f32, y as f32, fx0, fy0, fx1, fy1, radius as f32);
            if c > 0.0 {
                canvas.put(x, y, colour, c * alpha);
            }
        }
    }
}

fn stroke_round_rect(
    canvas: &mut Canvas,
    x0: u32,
    y0: u32,
    x1: u32,
    y1: u32,
    radius: u32,
    width: u32,
    colour: [u8; 3],
) {
    if x0 >= x1 || y0 >= y1 || width == 0 {
        return;
    }
    let (fx0, fy0, fx1, fy1) = (x0 as f32, y0 as f32, x1 as f32, y1 as f32);
    let w = width as f32;
    for y in y0.saturating_sub(1)..(y1 + 1).min(canvas.height) {
        for x in x0.saturating_sub(1)..(x1 + 1).min(canvas.width) {
            let outer = round_rect_coverage(x as f32, y as f32, fx0, fy0, fx1, fy1, radius as f32);
            if outer <= 0.0 {
                continue;
            }
            let (ix0, iy0, ix1, iy1) = (fx0 + w, fy0 + w, fx1 - w, fy1 - w);
            let inner = if ix1 > ix0 && iy1 > iy0 {
                let ir = (radius as f32 - w).max(0.0);
                round_rect_coverage(x as f32, y as f32, ix0, iy0, ix1, iy1, ir)
            } else {
                0.0
            };
            let ring = (outer - inner).clamp(0.0, 1.0);
            if ring > 0.0 {
                canvas.put(x, y, colour, ring);
            }
        }
    }
}

/// Draws one glyph at the picture pixel `(x0, y0)`, its scale `k` pixels per
/// glyph pixel, clipped to `(clip_x1, clip_y1)`.
fn draw_glyph(
    canvas: &mut Canvas,
    x0: u32,
    y0: u32,
    k: f32,
    c: char,
    colour: [u8; 3],
    clip_x1: u32,
    clip_y1: u32,
) {
    if k <= 0.0 || c == ' ' {
        return;
    }
    let clip_x1 = clip_x1.min(canvas.width);
    let clip_y1 = clip_y1.min(canvas.height);
    if c == '\u{00b7}' || c == '\u{2022}' {
        let cx = x0 as f32 + 4.5 * k;
        let cy = y0 as f32 + 9.0 * k;
        let radius = 1.6 * k;
        let (xa, xb) = ((cx - radius).floor().max(0.0) as u32, (cx + radius).ceil().min(clip_x1 as f32) as u32);
        let (ya, yb) = ((cy - radius).floor().max(0.0) as u32, (cy + radius).ceil().min(clip_y1 as f32) as u32);
        for y in ya..yb {
            for x in xa..xb {
                let d = (((x as f32 + 0.5) - cx).powi(2) + ((y as f32 + 0.5) - cy).powi(2)).sqrt();
                let a = (radius - d + 0.5).clamp(0.0, 1.0);
                canvas.put(x, y, colour, a);
            }
        }
        return;
    }
    let glyph = super::font::glyph(c);
    let x1 = (x0 + (glyph[0].len() as f32 * k).ceil() as u32).min(clip_x1);
    let y1 = (y0 + (GLYPH_H as f32 * k).ceil() as u32).min(clip_y1);
    for y in y0..y1 {
        let (v0, v1) = ((y - y0) as f32 / k, (y + 1 - y0) as f32 / k);
        for x in x0..x1 {
            let (u0, u1) = ((x - x0) as f32 / k, (x + 1 - x0) as f32 / k);
            let mut cover = 0.0f32;
            for gy in (v0 as usize)..glyph.len().min(v1.ceil() as usize) {
                let tall = v1.min(gy as f32 + 1.0) - v0.max(gy as f32);
                for gx in (u0 as usize)..glyph[gy].len().min(u1.ceil() as usize) {
                    if glyph[gy][gx] {
                        cover += tall * (u1.min(gx as f32 + 1.0) - u0.max(gx as f32));
                    }
                }
            }
            let cover = (cover / ((u1 - u0) * (v1 - v0))).clamp(0.0, 1.0);
            if cover > 0.0 {
                canvas.put(x, y, colour, cover);
            }
        }
    }
}

#[derive(Clone)]
struct TextCmd {
    /// Unscaled content x of the first glyph's left edge.
    left_base: u32,
    /// Unscaled content y of the glyphs' top.
    top_base: u32,
    big: u32,
    text: String,
    colour: [u8; 3],
    bold: bool,
    /// Unscaled content x past which no glyph is drawn.
    clip_right_base: u32,
}

fn tone_rgb(tone: Tone, p: &BeasePalette) -> [u8; 3] {
    let colour = match tone {
        Tone::Heading => p.fg,
        Tone::Text => p.fg,
        Tone::Dim => p.muted,
        Tone::Value => p.accent,
        Tone::Fixed => p.warn,
        Tone::Now => p.ok,
        Tone::Later => p.warn,
        Tone::Rgb(c) => c,
    };
    if is_orange(colour) {
        p.accent
    } else {
        colour
    }
}

fn contrast_text(background: [u8; 3]) -> [u8; 3] {
    let lum = 0.2126 * f32::from(background[0]) + 0.7152 * f32::from(background[1]) + 0.0722 * f32::from(background[2]);
    if lum > 150.0 { [0x0c, 0x1f, 0x3f] } else { [0xff, 0xff, 0xff] }
}

/// A shade of `colour` mixed over `base` by `amount`.
fn tint(base: [u8; 3], colour: [u8; 3], amount: f32) -> [u8; 3] {
    BeasePalette::mix(base, colour, amount)
}

fn draw_text_cmd(
    canvas: &mut Canvas,
    cmd: &TextCmd,
    look: Look,
    ox: u32,
    oy: u32,
    content_clip_x: u32,
    content_clip_y: u32,
) {
    let k = look.scale * cmd.big as f32;
    let advance = CELL_W * cmd.big;
    let inset = cmd.big;
    let clip_x = (ox + look.px(cmd.clip_right_base)).min(content_clip_x);
    let y0 = oy + look.px(cmd.top_base);
    for (i, c) in cmd.text.chars().enumerate() {
        let cell_base = cmd.left_base + i as u32 * advance;
        if cell_base + advance > cmd.clip_right_base {
            break;
        }
        let gx = ox + look.px(cell_base + inset);
        if gx >= clip_x {
            break;
        }
        draw_glyph(canvas, gx, y0, k, c, cmd.colour, clip_x, content_clip_y);
        if cmd.bold && c != ' ' {
            let off = look.px(1).max(1);
            draw_glyph(canvas, gx + off, y0, k, c, cmd.colour, clip_x, content_clip_y);
            draw_glyph(canvas, gx, y0 + off, k, c, cmd.colour, clip_x, content_clip_y);
        }
    }
}

fn draw_text_px(
    canvas: &mut Canvas,
    x0: u32,
    y0: u32,
    k: f32,
    text: &str,
    colour: [u8; 3],
    bold: bool,
    clip_x1: u32,
    clip_y1: u32,
) {
    let advance = CELL_W as f32 * k;
    for (i, c) in text.chars().enumerate() {
        let cell_x = x0 as f32 + i as f32 * advance;
        let gx = cell_x + k.max(0.0);
        if gx >= clip_x1 as f32 {
            break;
        }
        let gxi = gx.round() as u32;
        draw_glyph(canvas, gxi, y0, k, c, colour, clip_x1, clip_y1);
        if bold && c != ' ' {
            let off = (k.round() as u32).max(1);
            draw_glyph(canvas, gxi + off, y0, k, c, colour, clip_x1, clip_y1);
            draw_glyph(canvas, gxi, y0 + off, k, c, colour, clip_x1, clip_y1);
        }
    }
}

fn is_chip_candidate(original: &str, translated: &str) -> bool {
    let t = translated.trim();
    if t.is_empty() || t.chars().count() > 18 || t.contains('.') || t.contains('[') || t.contains('<') {
        return false;
    }
    !original.trim().is_empty()
}

pub(crate) fn raster(panel: &Panel, look: Look) -> Picture {
    raster_for(panel, look, config())
}

pub(crate) fn raster_for(panel: &Panel, look: Look, cfg: &BeaseConfig) -> Picture {
    let p = cfg.palette();
    let dark = cfg.theme.is_dark();
    let lang = cfg.lang;
    let (w, h) = super::size(panel, &look);
    let pad = look.px(BEASE_PAD);
    let header_px = look.px(BEASE_HEADER);
    let content_w = look.px(w).max(1);
    let content_h = look.px(h).max(1);
    let width = content_w + 2 * pad;
    let height = content_h + header_px + 2 * pad;
    let (ox, oy) = (pad, pad + header_px);
    let content_clip_x = ox + content_w;
    let content_clip_y = oy + content_h;

    let backdrop = if dark {
        tint(p.bg, [0, 0, 0], 0.45)
    } else {
        tint(p.bg, [0x0c, 0x1f, 0x3f], 0.10)
    };
    let mut canvas = Canvas::new(width, height, backdrop);

    let card_x0 = pad;
    let card_y0 = pad;
    let card_x1 = width - pad;
    let card_y1 = height - pad;
    let radius = look.px(cfg.radius).min(card_x1.saturating_sub(card_x0) / 2).min(card_y1.saturating_sub(card_y0) / 2);

    if cfg.shadow {
        let shadow_span = pad.max(1) as f32;
        let (fx0, fy0, fx1, fy1) = (card_x0 as f32, card_y0 as f32, card_x1 as f32, card_y1 as f32);
        let shadow = if dark { [0, 0, 0] } else { [0x0c, 0x1f, 0x3f] };
        for y in 0..height {
            for x in 0..width {
                let d = rounded_distance(x as f32 + 0.5, y as f32 + 0.5, fx0, fy0, fx1, fy1, radius as f32);
                if d > 0.0 && d < shadow_span {
                    let a = (1.0 - d / shadow_span).powi(2) * if dark { 0.55 } else { 0.22 };
                    canvas.put(x, y, shadow, a);
                }
            }
        }
    }

    fill_round_rect(&mut canvas, card_x0, card_y0, card_x1, card_y1, radius, p.bg, 1.0);

    let is_menu = panel
        .rows
        .first()
        .is_some_and(|r| r.band == Band::Title && r.spans.first().is_some_and(|s| s.text.trim() == "Settings"));

    // Header pill: accent line, optional BEASE wordmark, page title, discreet brand.
    let header_x0 = card_x0 + look.px(6);
    let header_x1 = card_x1.saturating_sub(look.px(6));
    let header_y0 = card_y0 + look.px(1);
    let header_y1 = (card_y0 + header_px).saturating_sub(look.px(1));
    let header_radius = look.px(10).min(header_y1.saturating_sub(header_y0) / 2);
    if header_x1 > header_x0 && header_y1 > header_y0 {
        fill_round_rect(&mut canvas, header_x0, header_y0, header_x1, header_y1, header_radius, p.elevated, 1.0);
        stroke_round_rect(&mut canvas, header_x0, header_y0, header_x1, header_y1, header_radius, look.px(1).max(1), p.border);
        let bar_x0 = header_x0 + look.px(5);
        let bar_x1 = bar_x0 + look.px(3).max(1);
        let bar_y0 = header_y0 + look.px(4);
        let bar_y1 = header_y1.saturating_sub(look.px(4));
        fill_round_rect(&mut canvas, bar_x0, bar_y0, bar_x1, bar_y1, look.px(1), p.accent, 1.0);
        let glyph_y = header_y0 + (header_y1 - header_y0).saturating_sub(look.px(GLYPH_H)) / 2;
        let mut logo_right = header_x0 + look.px(10);
        if cfg.logo {
            let logo_x = header_x0 + look.px(12);
            draw_text_px(&mut canvas, logo_x, glyph_y, look.scale, "BEASE", p.accent, true, header_x1, header_y1);
            logo_right = logo_x + look.px(5 * CELL_W);
        }
        let page_raw = if let Some(title_row) = panel.rows.iter().find(|r| r.band == Band::Title) {
            if is_menu {
                title_row
                    .spans
                    .iter()
                    .skip(1)
                    .find(|s| s.tone == Tone::Value || s.text.trim_start().starts_with('['))
                    .or_else(|| title_row.spans.first())
                    .map(|s| s.text.trim().trim_start_matches('[').trim_end_matches(']').trim())
                    .unwrap_or("Settings")
            } else {
                title_row.spans.first().map(|s| s.text.trim()).unwrap_or("Performance")
            }
        } else {
            "Performance"
        };
        let page_title = tr(page_raw, lang);
        let page_title = if page_title.trim().is_empty() { page_raw.to_owned() } else { page_title };
        let title_x = logo_right + look.px(10);
        let title_w = look.px(page_title.chars().count() as u32 * CELL_W);
        let title_right = title_x.saturating_add(title_w);
        let brand_full = "OVERLAY 2 \u{00b7} BEASE";
        let brand_short = "OVERLAY 2";
        let gap = look.px(10);
        let right_edge = header_x1.saturating_sub(look.px(8));
        let mut brand: Option<(&str, u32)> = None;
        for candidate in [brand_full, brand_short] {
            let w = look.px(candidate.chars().count() as u32 * CELL_W);
            if title_right.saturating_add(gap).saturating_add(w) <= right_edge {
                brand = Some((candidate, w));
                break;
            }
        }
        let title_clip = match brand {
            Some((_, w)) => right_edge.saturating_sub(w).saturating_sub(look.px(6)),
            None => header_x1.saturating_sub(look.px(6)),
        };
        if title_x < title_clip {
            draw_text_px(&mut canvas, title_x, glyph_y, look.scale, &page_title, p.fg, true, title_clip, header_y1);
        }
        if let Some((text, w)) = brand {
            let brand_x = right_edge.saturating_sub(w);
            draw_text_px(&mut canvas, brand_x, glyph_y, look.scale, text, p.subtle, false, header_x1, header_y1);
        }
    }
    let mut texts: Vec<TextCmd> = Vec::new();
    let mut y = super::top(panel, &look);
    for (row_index, row) in panel.rows.iter().enumerate() {
        let rh = super::row_height(&row.band, &look);
        let row_y0 = oy + look.px(y);
        let row_y1 = oy + look.px(y + rh);
        match &row.band {
            Band::Title => {
                if !(is_menu && row_index == 0) {
                    let inset = look.px(look.margin / 2);
                    fill_round_rect(
                        &mut canvas,
                        ox + inset,
                        row_y0 + look.px(2),
                        content_clip_x.saturating_sub(inset),
                        row_y1.saturating_sub(look.px(2)),
                        look.px(10),
                        p.surface,
                        1.0,
                    );
                    let bar_x = ox + inset + look.px(5);
                    fill_round_rect(
                        &mut canvas,
                        bar_x,
                        row_y0 + look.px(6),
                        bar_x + look.px(3).max(1),
                        row_y1.saturating_sub(look.px(6)),
                        look.px(1),
                        p.accent,
                        1.0,
                    );
                }
            }
            Band::Selected | Band::Slider { selected: true, .. } => {
                let inset = look.px(look.margin / 2);
                let x0 = ox + inset;
                let x1 = content_clip_x.saturating_sub(inset);
                let y0 = row_y0 + look.px(2);
                let y1 = row_y1.saturating_sub(look.px(2));
                fill_round_rect(&mut canvas, x0, y0, x1, y1, look.px(10), p.hover, 1.0);
                stroke_round_rect(&mut canvas, x0, y0, x1, y1, look.px(10), look.px(1).max(1), p.border);
                let bar_x = x0 + look.px(5);
                fill_round_rect(
                    &mut canvas,
                    bar_x,
                    y0 + look.px(4),
                    bar_x + look.px(3).max(1),
                    y1.saturating_sub(look.px(4)),
                    look.px(1),
                    p.accent,
                    1.0,
                );
            }
            Band::Rule => {
                let line_y = oy + look.px(y + rh / 2);
                let thick = look.px(1).max(1);
                let x0 = ox + look.px(look.margin);
                let x1 = content_clip_x.saturating_sub(look.px(look.margin));
                if x1 > x0 {
                    fill_round_rect(&mut canvas, x0, line_y, x1, line_y + thick, thick / 2, p.border, 1.0);
                }
            }
            Band::Bars(bars) => {
                let (left, right) = (look.margin, w.saturating_sub(look.margin));
                let base = y + rh - 1;
                let x0 = ox + look.px(left);
                let x1 = ox + look.px(right);
                fill_round_rect(&mut canvas, x0, oy + look.px(base), x1, row_y1, look.px(1), p.border, 1.0);
                let shown = bars.len().min(((right.saturating_sub(left)) / 3) as usize);
                let mut bx = right.saturating_sub(shown as u32 * 3);
                for &(tall, tone_of) in &bars[bars.len() - shown..] {
                    let bar = (u32::from(tall) * (rh.saturating_sub(2)) / 255).max(u32::from(tall > 0));
                    let colour = tone_rgb(tone_of, &p);
                    fill_round_rect(
                        &mut canvas,
                        ox + look.px(bx),
                        oy + look.px(base.saturating_sub(bar)),
                        ox + look.px(bx + 2),
                        oy + look.px(base),
                        look.px(1),
                        colour,
                        1.0,
                    );
                    bx += 3;
                }
                y += rh;
                continue;
            }
            Band::Meter { parts, mark, thick } => {
                let left = ox + look.px(look.margin);
                let right = content_clip_x.saturating_sub(look.px(look.margin));
                let top = oy + look.px(y + 1);
                let bottom = (oy + look.px(y + 1 + u32::from(*thick))).max(top + 1);
                fill_round_rect(&mut canvas, left, top, right, bottom, look.px(2), p.surface, 1.0);
                let along = |at: u64| left + (at * u64::from(right.saturating_sub(left)) / u64::from(u16::MAX)) as u32;
                let mut at = 0u64;
                for &(len, colour) in parts {
                    let next = (at + u64::from(len)).min(u64::from(u16::MAX));
                    let safe = if is_orange(colour) { p.accent } else { colour };
                    canvas.fill_rect(along(at), top, along(next), bottom, safe);
                    at = next;
                }
                if let Some(mark) = mark {
                    let mx = along(u64::from(*mark)).min(right.saturating_sub(look.px(1).max(1)));
                    canvas.fill_rect(mx, oy + look.px(y), mx + look.px(1).max(1), row_y1, p.fg);
                }
                y += rh;
                continue;
            }
            Band::Plain | Band::Head | Band::Slider { selected: false, .. } => {}
        }
        if let Band::Slider { start, end, mark, .. } = row.band {
            let edge = |col: u16| look.margin + u32::from(col) * CELL_W;
            let left = ox + look.px(edge(start));
            let right = ox + look.px(edge(end));
            let mid = y + rh / 2;
            let track_y0 = oy + look.px(mid.saturating_sub(2));
            let track_y1 = oy + look.px(mid + 2);
            fill_round_rect(&mut canvas, left, track_y0, right, track_y1, look.px(2), p.surface, 1.0);
            stroke_round_rect(&mut canvas, left, track_y0, right, track_y1, look.px(2), look.px(1).max(1), p.border);
            let span = right.saturating_sub(left);
            let x = left + (u64::from(span) * u64::from(mark) / u64::from(u16::MAX)) as u32;
            if x > left {
                fill_round_rect(&mut canvas, left, track_y0, x, track_y1, look.px(2), p.accent, 1.0);
            }
            let thumb_half = look.px(3).max(2);
            let thumb_x0 = x.saturating_sub(thumb_half);
            let thumb_x1 = x + thumb_half;
            let thumb_y0 = oy + look.px(mid.saturating_sub(8));
            let thumb_y1 = oy + look.px(mid + 8);
            fill_round_rect(&mut canvas, thumb_x0, thumb_y0, thumb_x1, thumb_y1, look.px(3), p.elevated, 1.0);
            stroke_round_rect(&mut canvas, thumb_x0, thumb_y0, thumb_x1, thumb_y1, look.px(3), look.px(1).max(1), p.accent);
        }

        let head = row.band == Band::Head;
        let first = y + rh.saturating_sub(GLYPH_H * if head { 2 } else { 1 }) / 2;
        let row_is_menu_title = is_menu && row_index == 0;
        for (n, span) in row.spans.iter().enumerate() {
            if row_is_menu_title && n > 0 {
                let col = u32::from(span.column);
                let len = span.text.chars().count() as u32;
                let pill_x0_base = look.margin + col * CELL_W;
                let pill_x1_base = pill_x0_base + len * CELL_W;
                let pill_y0_base = y + 6;
                let pill_y1_base = pill_y0_base + 22;
                let active = span.tone == Tone::Value || span.text.trim_start().starts_with('[');
                let px0 = ox + look.px(pill_x0_base + 1);
                let px1 = ox + look.px(pill_x1_base.saturating_sub(1));
                let py0 = oy + look.px(pill_y0_base);
                let py1 = oy + look.px(pill_y1_base);
                let pill_r = look.px(11).min((py1.saturating_sub(py0)) / 2);
                let fill = if active { p.accent } else { p.surface };
                fill_round_rect(&mut canvas, px0, py0, px1, py1, pill_r, fill, 1.0);
                stroke_round_rect(&mut canvas, px0, py0, px1, py1, pill_r, look.px(1).max(1), if active { p.accent } else { p.border });
                let raw = span.text.trim().trim_start_matches('[').trim_end_matches(']').trim();
                let label = tr(raw, lang);
                let label = if label.trim().is_empty() { raw.to_owned() } else { label };
                let text_colour = if active { contrast_text(fill) } else { p.muted };
                let cells = label.chars().count() as u32;
                let inner_w = len * CELL_W;
                let text_w = cells * CELL_W;
                let left_base = pill_x0_base + inner_w.saturating_sub(text_w) / 2;
                texts.push(TextCmd {
                    left_base,
                    top_base: y + rh.saturating_sub(GLYPH_H) / 2,
                    big: 1,
                    text: label,
                    colour: text_colour,
                    bold: active,
                    clip_right_base: pill_x1_base,
                });
                continue;
            }
            let (big, at) = match (head, n) {
                (true, 0) => (2, first),
                (true, _) => (1, first + 14),
                (false, _) => (1, first),
            };
            let translated = tr(&span.text, lang);
            let base_colour = if head && n == 0 {
                p.accent
            } else {
                tone_rgb(span.tone, &p)
            };
            let next_col = row
                .spans
                .get(n + 1)
                .map(|s| u32::from(s.column))
                .unwrap_or(u32::from(panel.columns))
                .min(u32::from(panel.columns));
            let orig_len = span.text.chars().count() as u32;
            let span_end = (u32::from(span.column) + orig_len).min(u32::from(panel.columns));
            let right_aligned = !is_menu
                && (row.spans.len() == 1 || u32::from(span.column) > 0)
                && span_end >= u32::from(panel.columns);
            let chip = is_menu
                && !(head && n == 0)
                && matches!(span.tone, Tone::Now | Tone::Later | Tone::Fixed)
                && span.column < panel.columns
                && is_chip_candidate(&span.text, &translated);
            if chip {
                let chip_text = translated.trim().to_owned();
                let col = u32::from(span.column);
                let cells = chip_text.chars().count() as u32;
                let max_cells = u32::from(panel.columns).saturating_sub(col);
                let cells = cells.min(max_cells);
                if cells > 0 {
                    let chip_text: String = chip_text.chars().take(cells as usize).collect();
                    let cell_x0 = look.margin + col * CELL_W;
                    let cell_x1 = cell_x0 + cells * CELL_W;
                    let cx0_base = cell_x0.saturating_sub(4).max(look.margin / 2);
                    let cx1_base = (cell_x1 + 4).min(w.saturating_sub(look.margin / 2));
                    let chip_h = 20.min(rh);
                    let cy0_base = y + (rh.saturating_sub(chip_h)) / 2;
                    let cy1_base = cy0_base + chip_h;
                    let cx0 = ox + look.px(cx0_base);
                    let cx1 = ox + look.px(cx1_base);
                    let cy0 = oy + look.px(cy0_base);
                    let cy1 = oy + look.px(cy1_base);
                    let chip_bg = tint(p.bg, base_colour, if dark { 0.22 } else { 0.13 });
                    let chip_border = tint(p.bg, base_colour, if dark { 0.48 } else { 0.38 });
                    let chip_r = look.px(10).min(cy1.saturating_sub(cy0) / 2);
                    fill_round_rect(&mut canvas, cx0, cy0, cx1, cy1, chip_r, chip_bg, 1.0);
                    stroke_round_rect(&mut canvas, cx0, cy0, cx1, cy1, chip_r, look.px(1).max(1), chip_border);
                    let inner_w = cells * CELL_W;
                    let text_w = cells * CELL_W;
                    let left_base = cell_x0 + inner_w.saturating_sub(text_w) / 2;
                    texts.push(TextCmd {
                        left_base,
                        top_base: at,
                        big: 1,
                        text: chip_text,
                        colour: base_colour,
                        bold: false,
                        clip_right_base: cell_x0 + cells * CELL_W,
                    });
                }
                continue;
            }
            let tlen = translated.chars().count() as u32;
            let (left_base, clip_right_base) = if right_aligned {
                let start_col = span_end.saturating_sub(tlen);
                (
                    look.margin + start_col * CELL_W,
                    look.margin + span_end * CELL_W,
                )
            } else {
                let clip_col = if row.spans.len() > 1 { next_col } else { u32::from(panel.columns) };
                (
                    look.margin + u32::from(span.column) * CELL_W,
                    look.margin + clip_col.min(u32::from(panel.columns)) * CELL_W,
                )
            };
            texts.push(TextCmd {
                left_base,
                top_base: at,
                big,
                text: translated,
                colour: base_colour,
                bold: row.band == Band::Title,
                clip_right_base,
            });
        }
        y += rh;
    }

    for cmd in &texts {
        draw_text_cmd(&mut canvas, cmd, look, ox, oy, content_clip_x, content_clip_y);
    }

    stroke_round_rect(&mut canvas, card_x0, card_y0, card_x1, card_y1, radius, look.px(1).max(1), p.border);

    scrub_orange(&mut canvas.pixels);

    Picture {
        width,
        height,
        pixels: canvas.pixels,
    }
}

/// Anti-aliased blends between a yellow/olive warn colour and a pink
/// background can land in the orange hue band; desaturate any such edge
/// pixel toward its luminance until it is back in a safe hue.
fn scrub_orange(pixels: &mut [[u8; 3]]) {
    for pixel in pixels.iter_mut() {
        if !is_orange(*pixel) {
            continue;
        }
        let [r, g, b] = pixel.map(f32::from);
        let luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        let l = luma.round() as u8;
        let mut mixed = *pixel;
        for step in 1..=20u16 {
            let t = f32::from(step) / 20.0;
            let candidate = [
                (r + (f32::from(l) - r) * t).round() as u8,
                (g + (f32::from(l) - g) * t).round() as u8,
                (b + (f32::from(l) - b) * t).round() as u8,
            ];
            if !is_orange(candidate) {
                mixed = candidate;
                break;
            }
        }
        if is_orange(mixed) {
            mixed = [l, l, l];
        }
        *pixel = mixed;
    }
}

#[cfg(test)]
mod tests {
    use super::super::{MenuPointer, ROW_H, Row, RowPart, Span, TITLE_H, bease_menu_frame_with, menu_hit_local, menu_list_top};
    use super::*;
    use crate::hostmem::Pool;
    use std::path::{Path, PathBuf};

    const ALL_THEMES: [Theme; 4] = [Theme::Light, Theme::Dark, Theme::Bubblegum, Theme::Lime];
    const ALL_POOLS: [Pool; 14] = [
        Pool::Streamed,
        Pool::Textures,
        Pool::Copies,
        Pool::FedHeap,
        Pool::Geometry,
        Pool::RayTracing,
        Pool::Bind,
        Pool::FrameGen,
        Pool::Sharpen,
        Pool::RayReconstruction,
        Pool::Upload,
        Pool::ReadBack,
        Pool::Diagnostics,
        Pool::AliasPool,
    ];

    fn theme_name(theme: Theme) -> &'static str {
        match theme {
            Theme::Light => "light",
            Theme::Dark => "dark",
            Theme::Bubblegum => "bubblegum",
            Theme::Lime => "lime",
        }
    }

    fn lang_name(lang: Lang) -> &'static str {
        match lang {
            Lang::Es => "es",
            Lang::En => "en",
        }
    }

    fn preview_dir() -> PathBuf {
        let root = std::env::var_os("TEMP")
            .map(PathBuf::from)
            .unwrap_or_else(std::env::temp_dir);
        root.join("bease_overlay2").join("m1").join("previews")
    }

    /// Minimal 32-bit BMP writer (BGRA, bottom-up rows, no padding needed
    /// for 32-bit pixels).
    fn write_bmp(path: &Path, picture: &Picture) {
        let width = picture.width;
        let height = picture.height;
        let pixel_bytes = width * height * 4;
        let file_size = 14 + 40 + pixel_bytes;
        let mut out = Vec::with_capacity(file_size as usize);
        out.extend_from_slice(b"BM");
        out.extend_from_slice(&file_size.to_le_bytes());
        out.extend_from_slice(&0u16.to_le_bytes());
        out.extend_from_slice(&0u16.to_le_bytes());
        out.extend_from_slice(&54u32.to_le_bytes());
        out.extend_from_slice(&40u32.to_le_bytes());
        out.extend_from_slice(&(width as i32).to_le_bytes());
        out.extend_from_slice(&(height as i32).to_le_bytes());
        out.extend_from_slice(&1u16.to_le_bytes());
        out.extend_from_slice(&32u16.to_le_bytes());
        out.extend_from_slice(&0u32.to_le_bytes());
        out.extend_from_slice(&pixel_bytes.to_le_bytes());
        out.extend_from_slice(&2835i32.to_le_bytes());
        out.extend_from_slice(&2835i32.to_le_bytes());
        out.extend_from_slice(&0u32.to_le_bytes());
        out.extend_from_slice(&0u32.to_le_bytes());
        for y in (0..height).rev() {
            let row = &picture.pixels[(y * width) as usize..((y + 1) * width) as usize];
            for &[r, g, b] in row {
                out.extend_from_slice(&[b, g, r, 0]);
            }
        }
        std::fs::write(path, out).expect("write preview bmp");
    }

    fn sample_menu_panel() -> Panel {
        const COLUMNS: u16 = 76;
        let names = ["Picture", "HDR & FX", "Untested", "Controls"];
        let mut title = vec![Span { column: 1, text: "Settings".into(), tone: Tone::Heading }];
        let mut column = COLUMNS - names.iter().map(|n| n.len() as u16 + 3).sum::<u16>();
        for (i, name) in names.iter().enumerate() {
            let text = if i == 0 { format!("[{name}]") } else { format!(" {name} ") };
            title.push(Span { column, text, tone: if i == 0 { Tone::Value } else { Tone::Dim } });
            column += names[i].len() as u16 + 3;
        }
        let mut rows = vec![
            Row { band: Band::Title, spans: title },
            Row {
                band: Band::Plain,
                spans: vec![
                    Span { column: 1, text: "Limiter:".into(), tone: Tone::Dim },
                    Span { column: 10, text: "Capped at 60 FPS (F10 -> Frame-rate cap)".into(), tone: Tone::Value },
                ],
            },
            Row {
                band: Band::Plain,
                spans: vec![
                    Span { column: 1, text: "Display, performance, upscaling, and world density.".into(), tone: Tone::Dim },
                    Span { column: 66, text: "1/14".into(), tone: Tone::Dim },
                ],
            },
            Row { band: Band::Rule, spans: Vec::new() },
        ];
        let entries: [(&str, &str, &str, Tone); 14] = [
            ("Frame-rate cap", "60", "now", Tone::Now),
            ("Upscaler", "DLSS", "now, resets", Tone::Now),
            ("HDR10", "on", "next start", Tone::Later),
            ("HDR peak brightness", "1000", "now", Tone::Now),
            ("HDR black level", "50", "now", Tone::Now),
            ("HDR brightness", "50", "now", Tone::Now),
            ("HDR HUD brightness", "150", "now", Tone::Now),
            ("Upscaler mode", "quality", "now, resets", Tone::Now),
            ("Upscaler sharpening", "1.0", "now", Tone::Now),
            ("DLSS sharpener", "rcas", "now", Tone::Now),
            ("Ray Reconstruction", "on", "now", Tone::Now),
            ("Neural Rendering (DLSS 5)", "off", "environment", Tone::Fixed),
            ("Neural Rendering resolution", "quality", "now", Tone::Now),
            ("Frame generation", "2x", "now", Tone::Now),
        ];
        for (i, (label, value, when, when_tone)) in entries.iter().enumerate() {
            let selected = i == 0;
            rows.push(Row {
                band: if selected { Band::Selected } else { Band::Plain },
                spans: vec![
                    Span { column: 2, text: (*label).into(), tone: if selected { Tone::Heading } else { Tone::Text } },
                    Span { column: 34, text: (*value).into(), tone: Tone::Value },
                    Span { column: 60, text: (*when).into(), tone: *when_tone },
                ],
            });
        }
        rows.push(Row { band: Band::Rule, spans: Vec::new() });
        let about = "Frames a second the title aims for: the frame interval it asks for and the least step of its game clock.";
        for line in wrap_words(about, MENU_WRAP) {
            rows.push(Row {
                band: Band::Plain,
                spans: vec![Span { column: 1, text: line, tone: Tone::Text }],
            });
        }
        rows.push(Row {
            band: Band::Plain,
            spans: vec![Span { column: 1, text: "Takes effect at once.".into(), tone: Tone::Now }],
        });
        rows.push(Row {
            band: Band::Plain,
            spans: vec![Span { column: 1, text: String::new(), tone: Tone::Now }],
        });
        rows.push(Row {
            band: Band::Plain,
            spans: vec![Span {
                column: 1,
                text: "HDR10 display peak used by the game is 1000 nits.".into(),
                tone: Tone::Later,
            }],
        });
        rows.push(Row { band: Band::Rule, spans: Vec::new() });
        rows.push(Row {
            band: Band::Plain,
            spans: vec![Span {
                column: 1,
                text: "Up/Down move   Left/Right page   A/Enter change   B/Esc close   F10 hide".into(),
                tone: Tone::Dim,
            }],
        });
        Panel { columns: COLUMNS, rows }
    }

    fn line(label: &str, value: impl Into<String>, tone: Tone) -> Row {
        let value = value.into();
        let col = 30u16.saturating_sub(value.chars().count() as u16);
        Row {
            band: Band::Plain,
            spans: vec![
                Span { column: 0, text: label.into(), tone: Tone::Dim },
                Span { column: col, text: value, tone },
            ],
        }
    }

    fn sample_f9_panel() -> Panel {
        let mut rows = vec![Row {
            band: Band::Head,
            spans: vec![
                Span { column: 0, text: "144".into(), tone: Tone::Heading },
                Span { column: 4, text: "fps".into(), tone: Tone::Dim },
                Span { column: 24, text: "6.9 ms".into(), tone: Tone::Value },
            ],
        }];
        rows.push(line("Render", "1920x1080 > 2560x1440", Tone::Value));
        let bars: Vec<(u8, Tone)> = (0..60)
            .map(|i| {
                let tall = 30 + ((i * 37) % 170) as u8;
                let tone = if i % 17 == 3 { Tone::Fixed } else { Tone::Value };
                (tall, tone)
            })
            .collect();
        rows.push(Row { band: Band::Bars(bars), spans: Vec::new() });
        rows.push(line("1% low", "96 fps   10.4 ms", Tone::Value));
        rows.push(line("0.1% low", "71 fps   14.1 ms", Tone::Value));
        rows.push(line("longest", "64 fps   15.6 ms", Tone::Dim));
        rows.push(line("Limiter", "GPU 97% busy", Tone::Fixed));
        let tip = "lower DLSS or resolution";
        rows.push(Row {
            band: Band::Plain,
            spans: vec![Span { column: 30 - tip.len() as u16, text: tip.into(), tone: Tone::Dim }],
        });
        rows.push(line("GPU", "97%  14 MB/frame", Tone::Value));
        rows.push(line("CPU", "22%  PC 35%", Tone::Value));
        rows.push(line("busiest thread", "35%", Tone::Value));
        rows.push(line("RAM", "4.2 GB", Tone::Value));
        rows.push(line("VRAM", "used 10.4  target 8.0 GB", Tone::Fixed));
        rows.push(line("DXGI budget", "9.0 GB", Tone::Value));
        let shares = [9000u16, 7500, 5200, 4100, 3500, 2800, 2200, 1800, 1500, 1200, 1000, 900, 700, 500];
        let mut parts: Vec<(u16, [u8; 3])> = ALL_POOLS
            .iter()
            .zip(shares)
            .map(|(&pool, share)| (share, pool_colour(pool)))
            .collect();
        parts.push((3000, BeasePalette::for_theme(Theme::Dark).border_strong));
        parts.push((2500, BeasePalette::for_theme(Theme::Dark).border));
        rows.push(Row {
            band: Band::Meter { parts: parts.clone(), mark: Some(30000), thick: 4 },
            spans: Vec::new(),
        });
        for (i, &pool) in ALL_POOLS.iter().enumerate() {
            let share = shares[i];
            rows.push(Row {
                band: Band::Plain,
                spans: vec![
                    Span { column: 0, text: pool.name().into(), tone: Tone::Rgb(pool_colour(pool)) },
                    Span { column: 22, text: format!("{:.1} GB", share as f64 / 1000.0), tone: Tone::Text },
                ],
            });
            rows.push(Row {
                band: Band::Meter { parts: vec![(share, pool_colour(pool))], mark: None, thick: 2 },
                spans: Vec::new(),
            });
        }
        rows.push(line("heaps' free space", "0.8 GB", Tone::Rgb([0x56, 0x66, 0x7e])));
        rows.push(line("named by no pool", "0.1 GB", Tone::Dim));
        rows.push(line("the smaller ones", "0.4 GB", Tone::Text));
        rows.push(line("pipelines", "1234", Tone::Value));
        rows.push(line("in progress", "2 now, 40 queued", Tone::Fixed));
        rows.push(line("frame warp", "Reflex 2 ready", Tone::Dim));
        rows.push(line("input age", "1.2 ms", Tone::Value));
        rows.push(line("warp gpu", "0.42 ms  0.8 deg", Tone::Value));
        Panel { columns: 30, rows }
    }

    fn sample_banner_panel() -> Panel {
        use super::super::advisor::{Cause, Usage, VramFix, alert_panel};
        alert_panel(Cause::Vram {
            usage: Some(Usage { used: 15_200_000_000, budget: 16_000_000_000 }),
            fix: VramFix::TextureDetail,
        })
    }

    fn preview_config(theme: Theme, lang: Lang) -> BeaseConfig {
        BeaseConfig { theme, lang, ..BeaseConfig::default() }
    }

    fn menu_look() -> Look {
        Look { scale: 1.0, margin: MARGIN, row: ROW_H, border: true }
    }

    #[test]
    fn previews_dump_for_every_theme_language_and_overlay() {
        let dir = preview_dir();
        std::fs::create_dir_all(&dir).expect("preview dir");
        let menu = sample_menu_panel();
        let f9 = sample_f9_panel();
        let banner = sample_banner_panel();
        let mut written: Vec<(PathBuf, Picture)> = Vec::new();
        for theme in ALL_THEMES {
            for lang in [Lang::Es, Lang::En] {
                let cfg = preview_config(theme, lang);
                let stem = format!("{}_{}", theme_name(theme), lang_name(lang));
                let picture = raster_for(&menu, menu_look(), &cfg);
                let path = dir.join(format!("f10_{stem}.bmp"));
                write_bmp(&path, &picture);
                written.push((path, picture));

                let picture = raster_for(&f9, Look::corner(0.75), &cfg);
                let path = dir.join(format!("f9_{stem}.bmp"));
                write_bmp(&path, &picture);
                written.push((path, picture));

                let picture = raster_for(&banner, Look::corner(0.75), &cfg);
                let path = dir.join(format!("banner_{stem}.bmp"));
                write_bmp(&path, &picture);
                written.push((path, picture));
            }
        }
        assert_eq!(written.len(), 24, "4 themes x 2 languages x 3 panels");
        for (path, picture) in &written {
            let bytes = std::fs::read(path).expect("read written bmp");
            assert_eq!(&bytes[..2], b"BM");
            assert_eq!(u32::from_le_bytes(bytes[2..6].try_into().unwrap()) as usize, bytes.len());
            assert_eq!(i32::from_le_bytes(bytes[18..22].try_into().unwrap()) as u32, picture.width);
            assert_eq!(i32::from_le_bytes(bytes[22..26].try_into().unwrap()) as u32, picture.height);
            assert_eq!(u16::from_le_bytes(bytes[28..30].try_into().unwrap()), 32);
            for pixel in &picture.pixels {
                assert!(!is_orange(*pixel), "orange pixel {pixel:?} in {}", path.display());
            }
        }
    }

    #[test]
    fn raster_size_matches_out_size_for_every_look_and_config() {
        let menu = sample_menu_panel();
        let f9 = sample_f9_panel();
        let banner = sample_banner_panel();
        for theme in ALL_THEMES {
            for logo in [false, true] {
                for shadow in [false, true] {
                    for radius in [0u32, 8, 18, 24] {
                        let cfg = BeaseConfig {
                            theme,
                            accent: Accent::Auto,
                            lang: Lang::Es,
                            scale: 100,
                            position: Position::Center,
                            logo,
                            radius,
                            shadow,
                        };
                        for (panel, looks) in [
                            (&menu, vec![menu_look(), Look { scale: 0.5625, margin: MARGIN, row: ROW_H, border: true }, Look { scale: 1.25, margin: MARGIN, row: ROW_H, border: true }]),
                            (&f9, vec![Look::corner(0.5), Look::corner(0.75), Look::corner(1.125)]),
                            (&banner, vec![Look::corner(0.5625), Look::corner(0.75)]),
                        ] {
                            for look in looks {
                                let picture = raster_for(panel, look, &cfg);
                                let (w, h) = out_size(panel, look);
                                assert_eq!((picture.width, picture.height), (w, h), "{theme:?} radius {radius}");
                                assert_eq!(picture.pixels.len(), (w * h) as usize);
                            }
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn spanish_translation_covers_all_visible_overlay_texts() {
        fn words(text: &str) -> Vec<String> {
            text.split(|c: char| !c.is_ascii_alphanumeric())
                .filter(|w| !w.is_empty())
                .map(|w| w.to_ascii_lowercase())
                .collect()
        }
        const BANNED: &[&str] = &[
            "settings", "picture", "untested", "controls", "display", "performance", "upscaling",
            "density", "limiter", "measuring", "now", "next", "start", "frame-rate", "upscaler",
            "sharpening", "texture", "textures", "detail", "takes", "effect", "default", "press",
            "dismiss", "disable", "longest", "busiest", "thread", "budget", "shared",
            "pipelines", "progress", "queued", "ready", "input", "age", "lower", "close",
            "background", "nearly", "preparing", "capped", "busy", "heaps", "free", "space",
            "named", "pool", "smaller", "ones", "fix", "tip", "queue", "clears", "automatically",
            "shader", "preparation", "help", "window", "motion", "blur", "brightness", "level",
            "sharpener", "generation", "generator", "staging", "upload", "diagnostics",
            "quality", "balanced", "native", "resolution", "high", "medium", "low", "off", "on",
            "auto", "always", "linear", "quadratic", "lights", "shadow", "shadows", "haze",
            "reflection", "reflections", "water", "draw", "distance", "crowd", "traffic", "gamma",
            "output", "borderless", "windowed", "fail", "refused", "answers", "weapons", "vehicle",
            "particles", "trees", "skin", "cloth", "leaves", "memory", "card", "pagefile", "apps",
        ];
        let panels = [sample_menu_panel(), sample_f9_panel(), sample_banner_panel()];
        for panel in &panels {
            for row in &panel.rows {
                for span in &row.spans {
                    let en = span.text.as_str();
                    if en.trim().is_empty() {
                        continue;
                    }
                    assert_eq!(tr(en, Lang::En), en, "English must stay untouched");
                    let es = tr(en, Lang::Es);
                    for word in words(&es) {
                        assert!(!BANNED.contains(&word.as_str()), "English residue {word:?} in {es:?} (from {en:?})");
                    }
                }
            }
        }
        assert_eq!(tr("Settings", Lang::Es), "Ajustes");
        assert_eq!(tr("[Picture]", Lang::Es), "[Imagen]");
        assert_eq!(tr("Limiter:", Lang::Es), "Limite:");
        assert_eq!(tr("now", Lang::Es), "ahora");
        assert_eq!(tr("next start", Lang::Es), "proximo inicio");
        assert_eq!(tr("Capped at 60 FPS (F10 -> Frame-rate cap)", Lang::Es), "Limitado a 60 FPS (F10 -> Limite de FPS)");
        assert_eq!(
            tr("HDR10 display peak used by the game is 1000 nits.", Lang::Es),
            "El pico de pantalla HDR10 que usa el juego es 1000 nits."
        );
        assert_eq!(tr("GPU 97% busy", Lang::Es), "GPU 97% ocupada");
        assert!(tr("VRAM NEARLY FULL (15.2 / 16.0 GB) - FPS drops, stutters & slow/blurry textures", Lang::Es)
            .starts_with("VRAM CASI LLENA (15.2 / 16.0 GB) - "));
        assert!(tr("Unknown future string", Lang::Es) == "Unknown future string");
        assert_eq!(tr("quality", Lang::Es), "calidad");
        assert_eq!(tr("rcas", Lang::Es), "RCAS");
    }

    #[test]
    fn spanish_panel_spans_fit_their_columns() {
        let panels = [sample_menu_panel(), sample_f9_panel(), sample_banner_panel()];
        for panel in &panels {
            for row in &panel.rows {
                for (n, span) in row.spans.iter().enumerate() {
                    let es = tr(&span.text, Lang::Es);
                    let es_len = es.chars().count() as u32;
                    let col = u32::from(span.column);
                    let orig_len = span.text.chars().count() as u32;
                    let next = row
                        .spans
                        .get(n + 1)
                        .map(|s| u32::from(s.column))
                        .unwrap_or(u32::from(panel.columns));
                    let right_aligned = panel.columns == 30
                        && span.column > 0
                        && (col + orig_len).min(u32::from(panel.columns)) >= u32::from(panel.columns);
                    if right_aligned {
                        assert!(es_len <= u32::from(panel.columns), "{es:?} too wide");
                        let start = u32::from(panel.columns) - es_len;
                        if let Some(prev) = n.checked_sub(1).and_then(|i| row.spans.get(i)) {
                            let prev_es = tr(&prev.text, Lang::Es);
                            let prev_end = u32::from(prev.column)
                                + prev_es.trim().chars().count() as u32;
                            assert!(prev_end < start, "{:?} overlaps {es:?}", prev.text);
                        }
                    } else {
                        let lead = es.len() - es.trim_start().len();
                        let core = es.trim();
                        assert!(
                            col + lead as u32 + core.chars().count() as u32 <= next,
                            "{es:?} at {col} runs past column {next} (from {:?})",
                            span.text
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn spanish_alert_copy_fits_the_banner() {
        use super::super::advisor::{Cause, Usage, VramFix, alert_lines};
        const GB: u64 = 1 << 30;
        let big = Usage { used: 99_999 * GB / 10, budget: 99_999 * GB / 10 };
        let causes = [
            Cause::Vram { usage: Some(Usage { used: 146 * GB / 10, budget: 148 * GB / 10 }), fix: VramFix::NeuralRendering },
            Cause::Vram { usage: Some(big), fix: VramFix::RayReconstruction },
            Cause::Vram { usage: None, fix: VramFix::TextureDetail },
            Cause::LowCommit { left: GB / 3 },
            Cause::LowCommit { left: 99_999 * GB / 10 },
            Cause::SharedFull { usage: big },
            Cause::Shaders { left: 42 },
            Cause::Shaders { left: u64::MAX },
        ];
        for cause in causes {
            for line in alert_lines(cause) {
                let es = tr(&line, Lang::Es);
                assert!(
                    es.chars().count() <= 84,
                    "{} columns: {es:?}",
                    es.chars().count()
                );
            }
        }
    }

    #[test]
    fn config_parses_clamps_and_has_safe_defaults() {
        let defaults = BeaseConfig::parse_values(None, None, None, None, None, None, None, None);
        assert_eq!(defaults, BeaseConfig::default());
        assert_eq!(defaults.theme, Theme::Dark);
        assert_eq!(defaults.accent, Accent::Auto);
        assert_eq!(defaults.lang, Lang::Es);
        assert_eq!(defaults.scale, 100);
        assert_eq!(defaults.position, Position::Center);
        assert!(defaults.logo);
        assert_eq!(defaults.radius, 18);
        assert!(defaults.shadow);

        for (value, expected) in [
            ("light", Theme::Light),
            ("bease", Theme::Light),
            ("bease-light", Theme::Light),
            ("dark", Theme::Dark),
            ("bease-dark", Theme::Dark),
            ("bubblegum", Theme::Bubblegum),
            ("lime", Theme::Lime),
            ("BUBBLEGUM", Theme::Bubblegum),
            ("unknown", Theme::Dark),
            ("", Theme::Dark),
            ("   ", Theme::Dark),
        ] {
            assert_eq!(Theme::parse(Some(value)), expected, "{value:?}");
        }
        for (value, expected) in [("en", Lang::En), ("EN", Lang::En), ("es", Lang::Es), ("", Lang::Es), ("fr", Lang::Es)] {
            assert_eq!(Lang::parse(Some(value)), expected, "{value:?}");
        }
        for (value, expected) in [
            ("top-left", Position::TopLeft),
            ("top-right", Position::TopRight),
            ("bottom-left", Position::BottomLeft),
            ("bottom-right", Position::BottomRight),
            ("center", Position::Center),
            ("nonsense", Position::Center),
            ("", Position::Center),
        ] {
            assert_eq!(Position::parse(Some(value)), expected, "{value:?}");
        }
        for (value, expected) in [("75", 75), ("100", 100), ("150", 150), ("10", 75), ("-9", 75), ("999", 150), ("abc", 100), ("", 100)] {
            let cfg = BeaseConfig::parse_values(None, None, None, Some(value), None, None, None, None);
            assert_eq!(cfg.scale, expected, "scale {value:?}");
        }
        for (value, expected) in [("0", 0), ("18", 18), ("24", 24), ("-3", 0), ("99", 24), ("x", 18), ("", 18)] {
            let cfg = BeaseConfig::parse_values(None, None, None, None, None, None, Some(value), None);
            assert_eq!(cfg.radius, expected, "radius {value:?}");
        }
        for value in ["0", "1", "yes", "", "true"] {
            let cfg = BeaseConfig::parse_values(None, None, None, None, None, Some(value), None, Some(value));
            assert_eq!(cfg.logo, value != "0", "logo {value:?}");
            assert_eq!(cfg.shadow, value != "0", "shadow {value:?}");
        }
        assert_eq!(Accent::parse(Some("blue")), Accent::Blue);
        assert_eq!(Accent::parse(Some("PINK")), Accent::Pink);
        assert_eq!(Accent::parse(Some("green")), Accent::Green);
        assert_eq!(Accent::parse(Some("auto")), Accent::Auto);
        assert_eq!(Accent::parse(Some("#12abEF")), Accent::Custom([0x12, 0xab, 0xef]));
        for bad in ["", "#", "#12345", "#1234567", "#zzzzzz", "red", "#12abEG", "bease", "\u{00f1}\u{00f1}\u{00f1}\u{00f1}\u{00f1}\u{00f1}\u{00f1}", "#\u{00f1}\u{00f1}\u{00f1}\u{00f1}\u{00f1}\u{00f1}"] {
            assert_eq!(Accent::parse(Some(bad)), Accent::Auto, "{bad:?}");
        }
        let getter = BeaseConfig::from_getter(|name| match name {
            "LARP_OVERLAY_THEME" => Some("lime".into()),
            "LARP_OVERLAY_ACCENT" => Some("pink".into()),
            "LARP_OVERLAY_LANG" => Some("en".into()),
            "LARP_OVERLAY_SCALE" => Some("125".into()),
            "LARP_OVERLAY_POSITION" => Some("bottom-right".into()),
            "LARP_OVERLAY_LOGO" => Some("0".into()),
            "LARP_OVERLAY_RADIUS" => Some("6".into()),
            "LARP_OVERLAY_SHADOW" => Some("0".into()),
            _ => None,
        });
        assert_eq!(
            getter,
            BeaseConfig {
                theme: Theme::Lime,
                accent: Accent::Pink,
                lang: Lang::En,
                scale: 125,
                position: Position::BottomRight,
                logo: false,
                radius: 6,
                shadow: false,
            }
        );
    }

    #[test]
    fn palettes_and_accents_match_the_contract_and_never_use_orange() {
        let expected_light = BeasePalette {
            bg: [0xf8, 0xfb, 0xff],
            elevated: [0xff, 0xff, 0xff],
            surface: [0xea, 0xf3, 0xff],
            hover: [0xdb, 0xe9, 0xfc],
            border: [0xd5, 0xe3, 0xf8],
            border_strong: [0xbd, 0xd3, 0xf2],
            fg: [0x0c, 0x1f, 0x3f],
            muted: [0x3f, 0x52, 0x73],
            subtle: [0x73, 0x87, 0xa4],
            accent: [0x1f, 0x66, 0xff],
            ok: [0x0f, 0x9d, 0x74],
            warn: [0x8a, 0x6d, 0x00],
            danger: [0xe0, 0x48, 0x3d],
        };
        let expected_dark = BeasePalette {
            bg: [0x14, 0x1a, 0x23],
            elevated: [0x1b, 0x21, 0x2b],
            surface: [0x23, 0x2b, 0x37],
            hover: [0x2a, 0x33, 0x41],
            border: [0x3a, 0x45, 0x57],
            border_strong: [0x56, 0x66, 0x7e],
            fg: [0xff, 0xff, 0xff],
            muted: [0xd3, 0xde, 0xee],
            subtle: [0x98, 0xa9, 0xc1],
            accent: [0x4d, 0x8d, 0xff],
            ok: [0x4a, 0xde, 0x80],
            warn: [0xe8, 0xd4, 0x4d],
            danger: [0xff, 0x7b, 0x70],
        };
        let expected_bubblegum = BeasePalette {
            bg: [0xff, 0xf2, 0xf9],
            elevated: [0xff, 0xf7, 0xfc],
            surface: [0xff, 0xe6, 0xf3],
            hover: [0xff, 0xd8, 0xec],
            border: [0xf2, 0xc4, 0xdd],
            border_strong: [0xe7, 0xa4, 0xc9],
            fg: [0x3b, 0x0f, 0x2e],
            muted: [0x63, 0x22, 0x4a],
            subtle: [0x7d, 0x41, 0x62],
            accent: [0xc8, 0x1e, 0x86],
            ok: [0x0b, 0x6b, 0x47],
            warn: [0x7a, 0x5c, 0x00],
            danger: [0xb3, 0x21, 0x2f],
        };
        let expected_lime = BeasePalette {
            bg: [0xf5, 0xff, 0xe6],
            elevated: [0xfb, 0xff, 0xf2],
            surface: [0xec, 0xff, 0xd2],
            hover: [0xdd, 0xff, 0xb4],
            border: [0xd6, 0xf0, 0xa8],
            border_strong: [0xbf, 0xe2, 0x84],
            fg: [0x1e, 0x2e, 0x08],
            muted: [0x40, 0x57, 0x1a],
            subtle: [0x55, 0x70, 0x2a],
            accent: [0x3f, 0x73, 0x00],
            ok: [0x0b, 0x6b, 0x47],
            warn: [0x6b, 0x6b, 0x00],
            danger: [0xa8, 0x23, 0x2f],
        };
        assert_eq!(BeasePalette::for_theme(Theme::Light), expected_light);
        assert_eq!(BeasePalette::for_theme(Theme::Dark), expected_dark);
        assert_eq!(BeasePalette::for_theme(Theme::Bubblegum), expected_bubblegum);
        assert_eq!(BeasePalette::for_theme(Theme::Lime), expected_lime);

        let colours = |p: &BeasePalette| {
            [p.bg, p.elevated, p.surface, p.hover, p.border, p.border_strong, p.fg, p.muted, p.subtle, p.accent, p.ok, p.warn, p.danger]
        };
        for theme in ALL_THEMES {
            let p = BeasePalette::for_theme(theme);
            for colour in colours(&p) {
                assert!(!is_orange(colour), "{theme:?} has orange {colour:?}");
            }
            assert!(!is_orange(p.warn), "{theme:?} warn is orange/amber: {:?}", p.warn);
        }
        // Orange-family colours are forbidden; yellows and reds are not.
        assert!(is_orange([249, 115, 22]));
        assert!(is_orange([255, 165, 0]));
        assert!(is_orange([255, 120, 30]));
        assert!(!is_orange([0xe8, 0xd4, 0x4d]));
        assert!(!is_orange([0x8a, 0x6d, 0x00]));
        assert!(!is_orange([0xe0, 0x48, 0x3d]));
        assert!(!is_orange([0xff, 0x7b, 0x70]));

        let light = BeasePalette::for_theme(Theme::Light);
        let dark = BeasePalette::for_theme(Theme::Dark);
        assert_eq!(Accent::Blue.resolve(Theme::Light, &light), [0x1f, 0x66, 0xff]);
        assert_eq!(Accent::Blue.resolve(Theme::Dark, &dark), [0x4d, 0x8d, 0xff]);
        assert_eq!(Accent::Pink.resolve(Theme::Light, &light), [0xc8, 0x1e, 0x86]);
        assert_eq!(Accent::Pink.resolve(Theme::Dark, &dark), [0xec, 0x4f, 0xb2]);
        assert_eq!(Accent::Green.resolve(Theme::Light, &light), [0x3f, 0x73, 0x00]);
        assert_eq!(Accent::Green.resolve(Theme::Dark, &dark), [0x7d, 0xc4, 0x1e]);
        assert_eq!(Accent::Custom([0xf9, 0x73, 0x16]).resolve(Theme::Light, &light), light.accent);
        assert_eq!(Accent::Custom([0xff, 0xa5, 0x00]).resolve(Theme::Dark, &dark), dark.accent);
        assert_eq!(Accent::Custom([0x12, 0x34, 0x56]).resolve(Theme::Dark, &dark), [0x12, 0x34, 0x56]);

        let mut seen: Vec<[u8; 3]> = Vec::new();
        for pool in ALL_POOLS {
            let colour = pool_colour(pool);
            assert!(!is_orange(colour), "{pool:?} pool colour is orange: {colour:?}");
            assert!(!seen.contains(&colour), "{pool:?} repeats {colour:?}");
            seen.push(colour);
            if let Pool::Streamed = pool {
                assert_eq!(colour, [0x22, 0xd3, 0xee]);
            }
        }
        assert_eq!(seen.len(), 14);
        for colour in [free_rgb_for(&light), other_rgb_for(&light), unnamed_rgb_for(&light), free_rgb_for(&dark), other_rgb_for(&dark), unnamed_rgb_for(&dark)] {
            assert!(!is_orange(colour));
            assert!(!seen.contains(&colour) || colour == light.border_strong || colour == dark.border_strong);
        }
    }

    fn free_rgb_for(p: &BeasePalette) -> [u8; 3] {
        p.border_strong
    }
    fn other_rgb_for(p: &BeasePalette) -> [u8; 3] {
        p.subtle
    }
    fn unnamed_rgb_for(p: &BeasePalette) -> [u8; 3] {
        p.border
    }

    #[test]
    fn classic_is_the_default_and_bease_needs_its_style_value() {
        use super::super::{OverlayStyle, style, style_from_value};
        for value in [None, Some(""), Some("   "), Some("classic"), Some("overlay1"), Some("1"), Some("unknown")] {
            assert_eq!(style_from_value(value), OverlayStyle::Classic, "{value:?}");
        }
        for value in ["bease", "BEASE", " bease ", "overlay2", "Overlay2", "2"] {
            assert_eq!(style_from_value(Some(value)), OverlayStyle::Bease, "{value:?}");
        }
        if std::env::var_os("LARP_OVERLAY_STYLE").is_none() {
            assert_eq!(style(), OverlayStyle::Classic);
        }
    }

    #[test]
    fn bease_hit_test_matches_position_and_scale() {
        let panel = sample_menu_panel();
        let (width, height) = (1920u32, 1080u32);
        let local_look = Look { scale: 1.0, margin: MARGIN, row: ROW_H, border: true };
        let list_top = menu_list_top(&local_look) as f32;
        let title = &panel.rows[0];
        let value = &panel.rows[6].spans[1];
        for position in [Position::Center, Position::TopLeft, Position::TopRight, Position::BottomLeft, Position::BottomRight] {
            for scale in [75u32, 100, 150] {
                let cfg = BeaseConfig { position, scale, ..BeaseConfig::default() };
                let (look, px, py, ox, oy) = bease_menu_frame_with(&panel, width, height, &cfg)
                    .unwrap_or_else(|| panic!("Bease menu must fit {position:?} {scale}%"));
                let (pw, ph) = out_size(&panel, look);
                match position {
                    Position::Center => assert_eq!((px, py), ((width - pw) / 2, (height - ph) / 2)),
                    Position::TopLeft => assert_eq!((px, py), (EDGE_MARGIN, EDGE_MARGIN)),
                    Position::TopRight => assert_eq!((px, py), (width - pw - EDGE_MARGIN, EDGE_MARGIN)),
                    Position::BottomLeft => assert_eq!((px, py), (EDGE_MARGIN, height - ph - EDGE_MARGIN)),
                    Position::BottomRight => assert_eq!((px, py), (width - pw - EDGE_MARGIN, height - ph - EDGE_MARGIN)),
                }
                let to_output = |lx: f32, ly: f32| -> (f32, f32) {
                    (((px + ox) as f32 + lx * look.scale) / width as f32, ((py + oy) as f32 + ly * look.scale) / height as f32)
                };
                let back = |u: f32, v: f32| -> (f32, f32) {
                    (
                        (u * width as f32 - (px + ox) as f32) / look.scale,
                        (v * height as f32 - (py + oy) as f32) / look.scale,
                    )
                };
                for (i, tab) in title.spans.iter().skip(1).enumerate() {
                    let lx = MARGIN as f32 + (f32::from(tab.column) + tab.text.chars().count() as f32 / 2.0) * CELL_W as f32;
                    let ly = 1.0 + TITLE_H as f32 / 2.0;
                    let (u, v) = to_output(lx, ly);
                    let (bx, by) = back(u, v);
                    assert_eq!(menu_hit_local(&panel, bx, by), Some(MenuPointer::Tab(i)), "{position:?} {scale}% tab {i}");
                    let picture = raster_for(&panel, look, &cfg);
                    assert!(lx * look.scale + ox as f32 <= picture.width as f32);
                }
                let lx = MARGIN as f32 + (f32::from(value.column) + value.text.chars().count() as f32 * 0.75) * CELL_W as f32;
                let ly = list_top + ROW_H as f32 * 0.5;
                let (u, v) = to_output(lx, ly);
                let (bx, by) = back(u, v);
                assert_eq!(
                    menu_hit_local(&panel, bx, by),
                    Some(MenuPointer::Row { slot: 0, part: RowPart::ValueRight }),
                    "{position:?} {scale}%"
                );
                let lx_left = MARGIN as f32 + (f32::from(value.column) + value.text.chars().count() as f32 * 0.25) * CELL_W as f32;
                let (u, v) = to_output(lx_left, ly);
                let (bx, by) = back(u, v);
                assert_eq!(
                    menu_hit_local(&panel, bx, by),
                    Some(MenuPointer::Row { slot: 0, part: RowPart::ValueLeft }),
                    "{position:?} {scale}%"
                );
            }
        }
    }

    #[test]
    fn bease_slider_column_follows_the_same_geometry() {
        let title = sample_menu_panel().rows[0].clone();
        let panel = Panel {
            columns: 76,
            rows: vec![
                title,
                Row { band: Band::Plain, spans: Vec::new() },
                Row {
                    band: Band::Slider { selected: true, start: 34, end: 57, mark: u16::MAX },
                    spans: vec![
                        Span { column: 2, text: "First-person FOV".into(), tone: Tone::Heading },
                        Span { column: 21, text: "100".into(), tone: Tone::Value },
                    ],
                },
            ],
        };
        let (width, height) = (1920u32, 1080u32);
        for position in [Position::Center, Position::BottomRight] {
            let cfg = BeaseConfig { position, scale: 125, ..BeaseConfig::default() };
            let (look, px, py, ox, oy) = bease_menu_frame_with(&panel, width, height, &cfg).unwrap();
            let local_y = 1.0 + TITLE_H as f32 + ROW_H as f32 + ROW_H as f32 * 0.5;
            let local_x = MARGIN as f32 + 57.0 * CELL_W as f32;
            let out_x = (px + ox) as f32 + local_x * look.scale;
            let out_y = (py + oy) as f32 + local_y * look.scale;
            let back_x = (out_x - (px + ox) as f32) / look.scale;
            let back_y = (out_y - (py + oy) as f32) / look.scale;
            let column = (back_x - look.margin as f32) / CELL_W as f32;
            assert!((column - 57.0).abs() < 0.001, "{position:?} column {column}");
            let row = panel.rows.iter().skip(1).find(|r| matches!(r.band, Band::Slider { .. })).unwrap();
            assert!(matches!(row.band, Band::Slider { selected: true, .. }));
            assert!((back_y - local_y).abs() < 0.001);
        }
    }

    #[test]
    fn bease_geometry_fits_common_outputs_and_scales_coherently() {
        let panel = sample_menu_panel();
        for (width, height) in [(1280, 720), (1920, 1080), (2560, 1440), (3840, 2160)] {
            for scale in [75u32, 100, 125, 150] {
                for position in [Position::Center, Position::TopLeft, Position::TopRight, Position::BottomLeft, Position::BottomRight] {
                    let cfg = BeaseConfig { position, scale, ..BeaseConfig::default() };
                    let fitted = fit_menu(&panel, width, height, &cfg)
                        .unwrap_or_else(|| panic!("menu must fit {width}x{height} {position:?} {scale}%"));
                    let look = Look { scale: fitted, margin: MARGIN, row: ROW_H, border: true };
                    let (pw, ph) = out_size(&panel, look);
                    assert!(pw + 2 * EDGE_MARGIN <= width && ph + 2 * EDGE_MARGIN <= height);
                    let (px, py) = place_position(pw, ph, width, height, position).unwrap();
                    assert!(px + pw <= width && py + ph <= height);
                }
            }
        }
        let cfg = BeaseConfig { scale: 150, ..BeaseConfig::default() };
        let tiny = fit_menu(&panel, 320, 200, &cfg);
        assert!(tiny.is_none());
        assert_eq!(place_position(320, 200, 300, 200, Position::Center), None);
    }
}

