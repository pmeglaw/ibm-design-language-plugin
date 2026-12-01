# Seat map · Keep the inspected seat in view

A planner is inspecting B-12 in the window row of a fictional studio. They move keyboard focus to B-13 before deciding whether to inspect it. The seat identifiers and floor plan are synthetic.

![Wide revised map with B-12 checked, focus on B-13, and the B-12 inspector to the right](../../assets/casebook/screens/spatial-after-white-desktop.png)

![Narrow revised map with both window seats visible above the B-12 inspector](../../assets/casebook/screens/spatial-after-white-mobile.png)

Open the [offline viewer](../../assets/casebook/index.html) and choose **Spatial workspace** for the original and revised compositions in White and Gray 100. In the original, the floating inspector covers part of the window row. In the [revised study](../../assets/casebook/studies/spatial-after.html), press Tab twice. B-12 stays checked and its details remain visible while B-13 gains an outline. Press Enter to inspect B-13. The same buttons accept clicks and taps.

## 1. Give the floor plan a boundary

The windows, entrance and central aisle stay in the same order at both widths. The inspector sits outside that boundary, leaving both window seats visible. A reserved side panel takes width away from the plan. On a large plan, offer a collapsible panel and preserve the map position when it closes.

## 2. Distinguish selection from keyboard focus

B-12 keeps its check mark while the outline moves to B-13. The inspector continues to describe B-12 until B-13 is activated. A check occupies space inside a compact marker. With dense geometry, use an adjacent selected label and test it against nearby markers.

## 3. Keep details attached to the selected seat

The inspector repeats the seat ID and position. On a phone it follows the map in reading order, leaving the window row exposed. A longer inspector can put details below the fold. For a detail-heavy task, use a separate view with a return action that restores the seat and map position.

## Transfer exercise

Add two more window seats and a long position label. Where can the inspector go at 320px while the selected seat and its neighbor remain visible? Check the actual seat coordinates, marker density and inspector content before applying this layout to a product. See the [spatial review](../spatial-workspaces.md) and [W3C focus guidance](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html).
