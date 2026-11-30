# Accessibility

The application is usable with a keyboard for search, the sidebar, record
panels, popovers and guided tours. The map canvas itself is not fully
keyboard-accessible; that is a recorded limitation, not an oversight.

## Keyboard

- **Search** is a combobox. Use **Down** and **Up** to move through results,
  **Enter** to open one and **Escape** to close the list.
- **Panels and popovers** have close buttons with descriptive labels.
- **Guided tours** provide an "On this page" table of contents with keyboard
  links.
- **Notices** use `role="status"` and a **Dismiss** button.
- Links, buttons and disclosure summaries show a visible focus outline.

## Map access

Individual map features cannot yet be reached by tabbing through the canvas.
Use search or the sidebar to open a record, then use **Show site on map** for
location. The accessible route to a feature is its record panel or its
informational popover where one exists.

## Mobile

Below the desktop breakpoint the sidebar becomes a drawer opened by the
**Filters** button in the top bar. The drawer has a close button. A guided tour
becomes a bottom sheet with a **Map / Guide** toggle.

## Reporting a problem

Accessibility issues can be reported through the repository issue tracker at
<https://github.com/PatrickMockridge/geocymru/issues>. The recorded audit and
remaining limits are in the [UI interaction audit](../ui-audit.md).
