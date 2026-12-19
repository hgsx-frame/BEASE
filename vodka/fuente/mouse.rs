//! Mouse and trackpad control of the settings menu: hovering highlights the
//! row under the pointer once it moves or clicks, left clicks select rows and
//! change values, the rail's tabs switch pages, and Back or a right click
//! anywhere cancels an edit or closes the menu. The pointer is polled
//! directly (`GetCursorPos`/`GetAsyncKeyState` through `fov` and `mnk`), in
//! the same output coordinates as the FOV slider.

use larp_gpu::overlay::{MenuPointer, RowPart};

use crate::settings::RUN_OUTPUT;

use super::{
    BACK, CONFIRM, CONTROLS_PAGE, DOWN, LEFT, RIGHT, State, UP, VISIBLE, act_on, control_rows, fov, mnk, on_page,
    overlay,
};

/// Pointer state kept between polls.
#[derive(Default)]
pub(super) struct MouseState {
    /// Normalised cursor position at the last readable poll.
    last: Option<[f32; 2]>,
    /// Armed by movement or a click since the menu opened, so opening F10
    /// with the mouse resting over a row does not move the selection.
    active: bool,
    primary_was: bool,
    secondary_was: bool,
    /// Wheel delta short of a whole notch kept between polls.
    wheel_rest: i32,
}

/// One `WM_MOUSEWHEEL` notch, the unit the menu steps in.
const WHEEL_DELTA: i32 = 120;

/// Folds one reading into `m`: button edges, whether the cursor moved and
/// whether a fresh press occurred. Movement or any press arms the pointer.
fn absorb(m: &mut MouseState, cursor: Option<[f32; 2]>, primary: bool, secondary: bool) -> (bool, bool, bool) {
    let primary_hit = primary && !m.primary_was;
    let secondary_hit = secondary && !m.secondary_was;
    m.primary_was = primary;
    m.secondary_was = secondary;
    let Some(at) = cursor else {
        return (false, primary_hit, secondary_hit);
    };
    let moved = m.last.is_some_and(|last| last != at);
    m.last = Some(at);
    if moved || primary_hit || secondary_hit {
        m.active = true;
    }
    (moved, primary_hit, secondary_hit)
}

/// Polls the pointer and wheel while the menu is open. Button edges and
/// movement are always recorded; `allow` lets the FOV drag keep a press on
/// its track or Reset chip, and a pending rebind owns every click until it
/// finishes. Returns whether the menu changed and wants a redraw.
pub(super) fn poll(s: &mut State, allow: bool) -> bool {
    if !mnk::enabled() {
        s.menu.mouse.primary_was = false;
        s.menu.mouse.secondary_was = false;
        mnk::clear_menu_wheel();
        return false;
    }
    let delta = mnk::take_menu_wheel();
    let primary_down = mnk::os_button_down(1);
    let secondary_down = mnk::os_button_down(2);
    let cursor = fov::cursor();
    let (_, primary_hit, secondary_hit) = absorb(&mut s.menu.mouse, cursor, primary_down, secondary_down);
    let mut redraw = false;
    // La rueda siempre mueve el menú (navega filas o ajusta un valor en
    // edición) mientras esté abierto y no haya un rebind capturando.
    // `allow` solo gatea clics y arrastres, nunca la rueda.
    if s.menu.rebind.is_none() {
        redraw = wheel(s, delta);
    }
    let Some(cursor) = cursor else {
        return redraw;
    };
    if !allow || s.menu.rebind.is_some() || !s.menu.mouse.active {
        return redraw;
    }
    let hit = {
        let output = RUN_OUTPUT.lock().unwrap_or_else(|e| e.into_inner()).size;
        overlay::menu_hit(output, cursor)
    };
    if secondary_hit {
        return back(s) || redraw;
    }
    if primary_hit {
        return primary(s, hit) || redraw;
    }
    redraw | hover(s, hit)
}

/// Whole wheel notches in `delta`, positive upwards. Partial deltas wait in
/// `m` for the next poll; turning the other way drops what was left.
fn wheel_notches(m: &mut MouseState, delta: i32) -> i32 {
    if delta == 0 {
        return 0;
    }
    if m.wheel_rest != 0 && (delta < 0) != (m.wheel_rest < 0) {
        m.wheel_rest = 0;
    }
    m.wheel_rest = m.wheel_rest.saturating_add(delta);
    let notches = m.wheel_rest / WHEEL_DELTA;
    m.wheel_rest %= WHEEL_DELTA;
    notches
}

/// Applies the wheel's notches: browsing moves the cursor up or down, and
/// while editing a value each notch steps it back or forward like Up/Left or
/// Down/Right (the FOV slider previews on each step).
/// While editing, wheel notches step with clean LEFT/RIGHT. FOV's slider
/// treats DOWN as the reset to the game default, so no wheel notch may carry
/// DOWN or UP together with the step direction.
fn wheel_act(notches: i32, editing: bool) -> u32 {
    if notches > 0 {
        if editing { LEFT } else { UP }
    } else if editing {
        RIGHT
    } else {
        DOWN
    }
}

pub(super) fn wheel(s: &mut State, delta: i32) -> bool {
    let notches = wheel_notches(&mut s.menu.mouse, delta);
    if notches == 0 {
        return false;
    }
    let act = wheel_act(notches, s.menu.edit.is_some());
    for _ in 0..notches.unsigned_abs() {
        act_on(s, act);
        if !s.menu.open {
            break;
        }
    }
    true
}

/// Right click: cancel the current edit or close the menu.
fn back(s: &mut State) -> bool {
    act_on(s, BACK);
    true
}

fn cancel_edit(s: &mut State) {
    // Cancels a live FOV preview first, then any other pending choice.
    fov::cancel(s);
    s.menu.edit = None;
}

fn switch_page(s: &mut State, page: usize) {
    cancel_edit(s);
    s.menu.slider = None;
    s.menu.repeat = None;
    s.menu.page = page;
}

/// What a primary click on `hit` does. Returns whether to redraw.
fn primary(s: &mut State, hit: Option<MenuPointer>) -> bool {
    match hit {
        Some(MenuPointer::Tab(page)) => {
            if page != s.menu.page {
                switch_page(s, page);
                true
            } else if s.menu.edit.is_some() {
                cancel_edit(s);
                true
            } else {
                false
            }
        }
        Some(MenuPointer::Back) => back(s),
        Some(MenuPointer::Row { slot, part }) => click_row(s, slot, part),
        None => false,
    }
}

fn list_len(s: &State) -> usize {
    if s.menu.page == CONTROLS_PAGE {
        control_rows(s).len()
    } else {
        on_page(s, s.menu.page).len()
    }
}

fn row_at(s: &State, slot: usize) -> Option<usize> {
    let at = s.menu.top[s.menu.page] + slot;
    (at < list_len(s)).then_some(at)
}

fn effective_cursor(s: &State) -> usize {
    s.menu.cursor[s.menu.page].min(list_len(s).saturating_sub(1))
}

fn select(s: &mut State, at: usize) {
    let page = s.menu.page;
    s.menu.cursor[page] = at;
    let top = &mut s.menu.top[page];
    if at < *top {
        *top = at;
    } else if at >= *top + VISIBLE {
        *top = at + 1 - VISIBLE;
    }
}

/// While an option is being edited, its value's halves step it and its
/// label confirms.
fn edit_step(part: RowPart) -> u32 {
    match part {
        RowPart::Label => CONFIRM,
        RowPart::ValueLeft => LEFT,
        RowPart::ValueRight => RIGHT,
    }
}

/// A click on a visible list slot. Not editing: the label selects the row
/// (or confirms it when already selected); the value selects and confirms
/// it, and if that opens an edit, steps it forward once and saves in the
/// same click. Editing the selected row: halves step, label confirms
/// (saves). Editing another row: the open edit is confirmed, then the
/// cursor moves to the clicked row.
fn click_row(s: &mut State, slot: usize, part: RowPart) -> bool {
    let Some(at) = row_at(s, slot) else {
        return false;
    };
    let same = at == effective_cursor(s);
    if s.menu.edit.is_some() {
        if !same {
            act_on(s, CONFIRM);
            if s.menu.open && s.menu.edit.is_none() {
                select(s, at);
            }
            return true;
        }
        act_on(s, edit_step(part));
        return true;
    }
    if !same {
        select(s, at);
    }
    match part {
        RowPart::Label => {
            if same {
                act_on(s, CONFIRM);
            }
        }
        RowPart::ValueLeft | RowPart::ValueRight => {
            act_on(s, CONFIRM);
            if s.menu.edit.is_some() {
                act_on(s, RIGHT);
                act_on(s, CONFIRM);
            }
        }
    }
    true
}

/// Highlights the row under the pointer while browsing.
fn hover(s: &mut State, hit: Option<MenuPointer>) -> bool {
    if s.menu.edit.is_some() {
        return false;
    }
    let Some(MenuPointer::Row { slot, .. }) = hit else {
        return false;
    };
    let Some(at) = row_at(s, slot) else {
        return false;
    };
    if at == effective_cursor(s) {
        return false;
    }
    select(s, at);
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::settings::menu::{HDR_FX_PAGE, Menu, PICTURE_PAGE};
    use crate::settings::{file, options};
    use larp_game::settings::Target;

    fn state() -> State {
        let mut s = State {
            path: Default::default(),
            file: file::File::parse(""),
            opts: Vec::new(),
            menu: Menu { open: true, ..Menu::default() },
            manager: None,
            live: false,
            applied: false,
        };
        s.opts = options(&s.path, &s.file);
        s
    }

    #[test]
    fn pointer_arms_only_after_movement_or_a_click() {
        let mut m = MouseState::default();
        assert_eq!(absorb(&mut m, Some([0.5, 0.5]), false, false), (false, false, false));
        assert!(!m.active);
        assert_eq!(absorb(&mut m, Some([0.5, 0.5]), false, false), (false, false, false));
        assert!(!m.active);
        assert_eq!(absorb(&mut m, Some([0.6, 0.5]), false, false), (true, false, false));
        assert!(m.active);

        let mut m = MouseState::default();
        assert_eq!(absorb(&mut m, Some([0.2, 0.2]), true, false), (false, true, false));
        assert!(m.active);
        // Holding the button is still one press edge.
        assert_eq!(absorb(&mut m, Some([0.2, 0.2]), true, false), (false, false, false));
        assert_eq!(absorb(&mut m, Some([0.2, 0.2]), false, false), (false, false, false));
        assert_eq!(absorb(&mut m, Some([0.2, 0.2]), false, true), (false, false, true));
        assert_eq!(absorb(&mut m, Some([0.2, 0.2]), false, true), (false, false, false));

        let mut m = MouseState::default();
        assert_eq!(absorb(&mut m, None, true, true), (false, true, true));
        assert!(!m.active);
    }

    #[test]
    fn edit_click_mapping_steps_halves_and_confirms_with_the_label() {
        assert_eq!(edit_step(RowPart::Label), CONFIRM);
        assert_eq!(edit_step(RowPart::ValueLeft), LEFT);
        assert_eq!(edit_step(RowPart::ValueRight), RIGHT);
    }

    #[test]
    fn wheel_notches_accumulate_and_drop_reversals() {
        let mut m = MouseState::default();
        assert_eq!(wheel_notches(&mut m, 0), 0);
        assert_eq!(wheel_notches(&mut m, 60), 0);
        assert_eq!(wheel_notches(&mut m, 60), 1);
        assert_eq!(wheel_notches(&mut m, 240), 2);
        assert_eq!(wheel_notches(&mut m, -50), 0);
        assert_eq!(wheel_notches(&mut m, -70), -1);
        // Turning the other way drops the partial delta instead of counting it.
        assert_eq!(wheel_notches(&mut m, 100), 0);
        assert_eq!(wheel_notches(&mut m, -120), -1);
        assert_eq!(wheel_notches(&mut m, 60), 0);
        assert_eq!(wheel_notches(&mut m, 60), 1);
    }

    #[test]
    fn wheel_editing_maps_to_clean_previous_and_next_actions() {
        assert_eq!(wheel_act(1, false), UP);
        assert_eq!(wheel_act(-1, false), DOWN);
        assert_eq!(wheel_act(1, true), LEFT);
        assert_eq!(wheel_act(-1, true), RIGHT);
        // No wheel action carries DOWN or UP while editing (FOV's reset/down).
        assert_eq!(wheel_act(2, true) & (DOWN | UP), 0);
        assert_eq!(wheel_act(-2, true) & (DOWN | UP), 0);
    }

    #[test]
    fn wheel_browses_rows_and_steps_the_value_being_edited() {
        let mut s = state();
        let list = on_page(&s, PICTURE_PAGE);
        assert!(list.len() > 2);
        assert!(!wheel(&mut s, 0));
        assert!(!wheel(&mut s, 60));
        assert!(wheel(&mut s, 60));
        // Sliding up moves to the previous row, wrapping from the first.
        assert_eq!(s.menu.cursor[PICTURE_PAGE], list.len() - 1);
        assert!(wheel(&mut s, -240));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 1);
        assert!(wheel(&mut s, 120));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 0);

        // While editing, up steps back (wrapping) and down steps forward.
        let (slot, o) = list
            .iter()
            .enumerate()
            .take(VISIBLE)
            .find(|&(_, &o)| {
                s.opts[o].env.is_none()
                    && s.opts[o].def.choices.len() > 1
                    && !matches!(s.opts[o].def.target, Target::FirstPersonFov | Target::UpscalerScale)
            })
            .map(|(slot, &o)| (slot, o))
            .expect("a choice option on the Picture page");
        s.menu.cursor[PICTURE_PAGE] = slot;
        s.menu.edit = Some(0);
        let n = s.opts[o].def.choices.len() + 1;
        assert!(wheel(&mut s, 120));
        assert_eq!(s.menu.edit, Some(n - 1));
        assert!(wheel(&mut s, -120));
        assert_eq!(s.menu.edit, Some(0));
    }

    #[test]
    fn hover_moves_the_cursor_unless_editing() {
        let mut s = state();
        let list = on_page(&s, PICTURE_PAGE);
        assert!(list.len() > 4);
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 0);
        assert!(hover(&mut s, Some(MenuPointer::Row { slot: 3, part: RowPart::Label })));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 3);
        assert!(!hover(&mut s, Some(MenuPointer::Row { slot: 3, part: RowPart::ValueRight })));
        assert!(hover(&mut s, Some(MenuPointer::Row { slot: 1, part: RowPart::ValueLeft })));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 1);
        // Rail targets and slots past the list do not move the cursor.
        assert!(!hover(&mut s, Some(MenuPointer::Tab(2))));
        assert!(!hover(&mut s, Some(MenuPointer::Back)));
        assert!(!hover(&mut s, Some(MenuPointer::Row { slot: list.len(), part: RowPart::Label })));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 1);
        s.menu.edit = Some(0);
        assert!(!hover(&mut s, Some(MenuPointer::Row { slot: 2, part: RowPart::Label })));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], 1);
    }

    #[test]
    fn tabs_cancel_edits_switch_pages_and_back_closes() {
        let mut s = state();
        s.menu.page = HDR_FX_PAGE;
        s.menu.edit = Some(0);
        assert!(primary(&mut s, Some(MenuPointer::Tab(CONTROLS_PAGE))));
        assert_eq!(s.menu.page, CONTROLS_PAGE);
        assert_eq!(s.menu.edit, None);

        // Clicking the active tab cancels an edit; otherwise it is a no-op.
        s.menu.edit = Some(0);
        assert!(primary(&mut s, Some(MenuPointer::Tab(CONTROLS_PAGE))));
        assert_eq!(s.menu.edit, None);
        assert_eq!(s.menu.page, CONTROLS_PAGE);
        assert!(!primary(&mut s, Some(MenuPointer::Tab(CONTROLS_PAGE))));

        // Back or a right click cancels an edit first, then closes.
        s.menu.edit = Some(1);
        assert!(back(&mut s));
        assert!(s.menu.open);
        assert_eq!(s.menu.edit, None);
        assert!(primary(&mut s, Some(MenuPointer::Back)));
        assert!(!s.menu.open);
        s.menu.open = true;
        assert!(back(&mut s));
        assert!(!s.menu.open);
        // A click on nothing leaves the menu alone.
        assert!(!primary(&mut s, None));
    }

    #[test]
    fn leaving_a_page_drops_the_slider_and_edit_state() {
        let mut s = state();
        s.menu.page = HDR_FX_PAGE;
        let list = on_page(&s, HDR_FX_PAGE);
        let row = list.iter().position(|&i| s.opts[i].def.target == Target::FirstPersonFov).unwrap();
        s.menu.slider = Some(fov::Slider::new(row, list[row]));
        s.menu.edit = None;
        assert!(primary(&mut s, Some(MenuPointer::Tab(PICTURE_PAGE))));
        assert_eq!(s.menu.page, PICTURE_PAGE);
        assert!(s.menu.slider.is_none());
    }

    #[test]
    fn clicks_select_confirm_and_change_values_in_one_click() {
        let mut s = state();
        // A path in a missing directory makes any confirmation fail to save
        // without sampling or changing live settings.
        s.path = std::env::temp_dir()
            .join(format!("larp-mouse-missing-{}-dir", std::process::id()))
            .join("settings.ini");
        let list = on_page(&s, PICTURE_PAGE);
        let candidates: Vec<usize> = list
            .iter()
            .enumerate()
            .filter(|&(slot, &o)| {
                slot > 0
                    && slot < VISIBLE
                    && s.opts[o].env.is_none()
                    && !matches!(s.opts[o].def.target, Target::FirstPersonFov | Target::UpscalerScale)
            })
            .map(|(slot, _)| slot)
            .take(2)
            .collect();
        assert_eq!(candidates.len(), 2, "need two plain options on the Picture page");
        let (slot, other) = (candidates[0], candidates[1]);

        // A label click selects without opening the edit.
        assert!(click_row(&mut s, slot, RowPart::Label));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], slot);
        assert_eq!(s.menu.edit, None);
        // Clicking the selected row's label opens the edit.
        assert!(click_row(&mut s, slot, RowPart::Label));
        let start = s.menu.edit.expect("choice edit open");
        // Value halves step the edit in both directions.
        assert!(click_row(&mut s, slot, RowPart::ValueRight));
        assert_ne!(s.menu.edit, Some(start));
        assert!(click_row(&mut s, slot, RowPart::ValueLeft));
        assert_eq!(s.menu.edit, Some(start));
        assert!(click_row(&mut s, slot, RowPart::ValueLeft));
        let stepped = s.menu.edit.expect("still editing");
        assert_ne!(stepped, start);
        // Clicking another row confirms the open edit and moves there.
        assert!(click_row(&mut s, other, RowPart::Label));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], other);
        assert_eq!(s.menu.edit, None);
        assert_eq!(s.menu.page, PICTURE_PAGE);
        assert!(s.menu.note.as_deref().is_some_and(|n| n.contains("Could not save")), "{:?}", s.menu.note);

        // A value click on the selected row confirms, steps once and confirms
        // again in one click — never turning into a page change.
        s.menu.note = None;
        assert!(click_row(&mut s, other, RowPart::ValueRight));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], other);
        assert_eq!(s.menu.edit, None);
        assert_eq!(s.menu.page, PICTURE_PAGE);
        assert!(s.menu.note.as_deref().is_some_and(|n| n.contains("Could not save")), "{:?}", s.menu.note);

        // The left value half without an open edit takes the same forward
        // select-and-change path.
        s.menu.note = None;
        assert!(click_row(&mut s, other, RowPart::ValueLeft));
        assert_eq!(s.menu.cursor[PICTURE_PAGE], other);
        assert_eq!(s.menu.edit, None);
        assert_eq!(s.menu.page, PICTURE_PAGE);
        assert!(s.menu.note.as_deref().is_some_and(|n| n.contains("Could not save")), "{:?}", s.menu.note);
        assert!(!click_row(&mut s, list.len() + VISIBLE, RowPart::ValueRight));
    }
}
