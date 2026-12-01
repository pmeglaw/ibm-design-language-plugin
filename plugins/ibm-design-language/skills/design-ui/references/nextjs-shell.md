# Carbon shell in the Next.js App Router

Use this recipe when integrating the product shell, after reading [UI shell](ui-shell.md).
The [GlobalHeader example](../assets/nextjs-shell/GlobalHeader.tsx),
[shared routes](../assets/nextjs-shell/navigation.ts), and
[composition styles](../assets/nextjs-shell/shell.scss) are a small starting point,
not an authentication system or an application scaffold.

## Framework and package contract

The repository’s release fixture in `tests/nextjs-shell` pins Next.js 16.4.5, React 19.3.0,
`@carbon/react` 1.117.0, `@carbon/styles` 1.116.0, and
`@carbon/icons-react` 11.89.0. Use the [fixture lockfile](https://github.com/pmeglaw/ibm-design-language-plugin/blob/v1.1.68/tests/nextjs-shell/package-lock.json) to reproduce the shell checks.

The original recipe was checked with Next.js 16.3.6. For a consuming application,
check the peer dependencies, exports and behavior of its installed versions.
The example uses the default `cds` prefix. Adapt its scoped styles if the application changes it.

Keep the root layout a Server Component. Import Carbon's component styles once,
then the composition stylesheet. Pass route content through the client shell's
`children` slot; that does not turn the passed Server Components into Client
Components. Interactive shell state, DOM refs and pathname tracking live in the
client shell. For example, after copying the three asset files into `components/shell`:

```tsx
// app/layout.tsx (Server Component)
import '@carbon/styles/css/styles.css';
import '../components/shell/shell.scss';
import GlobalHeader from '../components/shell/GlobalHeader';

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>
    <GlobalHeader productName="Workspace">{children}</GlobalHeader>
  </body></html>;
}
```

The example uses Carbon's default theme. Apply the product's supported theme API
and semantic brand mapping before adoption. Replace the illustrative switcher
destinations with real product URLs; do not use the switcher for pages inside the
same product. No IBM prefix is imposed on a non-IBM product.

## Decisions implemented by the example

- A shared route array supplies header links and `HeaderSideNavItems`. Carbon
  hides/shows the appropriate representation at its breakpoint; it does not
  discover and transfer links from another component. Avoid a competing Tailwind
  `lg` breakpoint. Secondary Settings remains in the side navigation.
- Match path segments, not raw prefixes: `/reports-old` is not inside `/reports`.
  The root route is exact-only. A selected ancestor uses Carbon's `aria-current="true"`;
  only an exact destination uses `"page"`. Reconcile trailing slashes, locale and
  base-path conventions with the actual router. Rewrites need a hydration check.
- Navigation is a collapsible, **non-modal overlay** in this example at all sizes,
  not a persistent desktop rail. It permits Tab to leave. Do not infer a modal
  focus trap from overlay positioning or apply this contract to a modal side panel.
  `isCollapsible` keeps the menu trigger available on desktop. A scoped style
  extends Carbon's narrow-only scrim to desktop. Closed navigation is unmounted
  so desktop hidden links cannot enter the Tab sequence; this intentionally omits
  a closing transition. Keep `HeaderSideNavItems` and `SideNavItems` as sibling
  lists rather than nesting a `ul` directly inside another `ul`.
- One `activePanel` concept (the `panel` union state) makes utility panels mutually
  exclusive. Utility order is Notifications, Account, Switcher. The example
  renders one non-modal panel and removes it when closed; hidden controls do not
  remain as offscreen Tab stops.
- Controlled SideNav state handles its toggle callback, overlay click, blur and
  Escape. Blur uses the event's focus destination so clicking the trigger does
  not close then reopen the menu. Dismissal restores the invoking control where
  appropriate; outside pointer interaction keeps focus at the user's destination.
- Opening a utility panel focuses its heading/content region. Escape and the
  dismiss action restore the opener. Tabbing out into page content closes the
  panel without moving focus back. Opening navigation focuses its first visible link.
  The example disables HeaderPanel's internal focus listeners because the shell
  owns this non-modal panel's dismissal contract. SideNav's toggle handler accepts
  an optional second argument to accommodate the Carbon/native `onToggle` type
  intersection in React 19. It handles Carbon's close requests by event type.
  Shell Escape handling uses capture so a header tooltip cannot swallow it
  before the open shell region is dismissed. Revisit event ownership if adding
  nested widgets that need their own Escape behavior.
- The first focusable skip link targets a real `Content id="main-content"` with
  `tabIndex={-1}`. Ordinary skip activation focuses and scrolls to that main target.
  Its fragment entry uses Next.js-integrated `history.pushState` rather than native
  hash navigation, which creates a null-state entry that App Router cannot restore.
  Repeated activation keeps one fragment entry; modified clicks retain native behavior.
  Route changes close
  overlays and focus the visible H1 inside the committed destination content;
  the helper adds `tabIndex={-1}` only when the target has no explicit tabindex.
  It falls back to main if no visible heading is available. Selecting the current
  route uses the same heading target without waiting for a pathname change.
  Ordinary changed-route clicks wait for the pathname effect, so they do not
  focus the outgoing page. Modifier clicks keep their native link behavior.
  If the task requires the new page heading, main focus alone does not satisfy
  that contract: provide the destination heading and verify its actual focus.
  A consuming product's route announcer/focus manager takes precedence. Streaming,
  Suspense/loading content, cancelled navigation and delayed heading mounting need
  that product's committed-content coordination; the pathname effect alone is not
  proof that all such transitions are ready.

## Application responsibilities

The shell does not implement authorization, preserve form drafts, or persist all
page state. Use URL state for suitable shareable filters/views, and the appropriate
product/session storage for non-shareable state. Avoid secrets in URLs. Define
unsaved-work behavior before introducing editing inside the shell or navigating
away from a dirty task. Do not turn the example's empty notification text into a
claim that a notification service is connected.

The example's long-name truncation is limited to the compact shell name; retain
the full accessible name and do not propagate it to page titles or field labels.

## Verify in the consuming application

Check exact, ancestor, sibling-prefix and root route selection; desktop and narrow
links; header order; committed destination-heading focus; same-route clicks;
Back/Forward; skip-to-main focus; Escape; reverse
Tab; outside/overlay dismissal; trigger toggling; utility switching; long names;
zoom; supported themes; and relevant rendered contrast pairs. Record actual
package versions and separate compile, automated browser, visual and assistive-
technology evidence. A passing fixture does not validate a different product's
auth, data, routing or unsaved-work behavior.

Sources: [Next.js native History API](https://nextjs.org/docs/app/getting-started/linking-and-navigating#native-history-api),
[Next.js server/client composition](https://nextjs.org/docs/app/getting-started/server-and-client-components),
[header usage](https://carbondesignsystem.com/components/UI-shell-header/usage/),
[HeaderSideNavItems source](https://raw.githubusercontent.com/carbon-design-system/carbon/main/packages/react/src/components/UIShell/HeaderSideNavItems.tsx),
[SideNav 1.117.0](https://unpkg.com/@carbon/react@1.117.0/lib/components/UIShell/SideNav.js),
[SkipToContent 1.117.0](https://unpkg.com/@carbon/react@1.117.0/lib/components/UIShell/SkipToContent.js),
[Content 1.117.0](https://unpkg.com/@carbon/react@1.117.0/lib/components/UIShell/Content.js).
