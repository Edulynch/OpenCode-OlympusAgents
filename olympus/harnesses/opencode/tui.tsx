import { Plugin } from "@opencode/plugin/tui"
import { createEffect, createMemo, createRoot, createSignal, For, onCleanup, Show } from "solid-js"
import {
  activitySnapshot,
  createActivityObserver,
  type ActivityObservationSource,
} from "./activity.ts"

export default Plugin.define({
  id: "olympus.activity",
  setup(context) {
    // Observe the current native route even while its composer slot is absent.
    // Route navigation disposes the observer; there is no cross-view or disk history.
    const viewScope = createRoot((dispose) => {
      const currentSession = createMemo(() => {
        const route = context.ui.router.current()
        return route.type === "session" ? route.sessionID : undefined
      })
      const currentView = createMemo(() => {
        const sessionID = currentSession()
        if (!sessionID) return undefined
        const [boundaryRevision, setBoundaryRevision] = createSignal(0)
        const observer = createActivityObserver(
          sessionID,
          context.data as unknown as ActivityObservationSource,
          () => setBoundaryRevision((revision) => revision + 1),
        )
        onCleanup(observer.dispose)
        const activity = createMemo(() => {
          boundaryRevision()
          return observer.snapshot()
        })
        return { sessionID, activity }
      })
      // Keep the reactive native-store subscription live regardless of rendering.
      createEffect(() => { currentView()?.activity() })
      return { currentView, dispose }
    })
    context.ui.slot({
      append: "session.composer.top",
      render(input) {
        const activity = createMemo(() => {
          // OpenCode can reuse a mounted slot and update its input getter.
          const sessionID = input.sessionID
          const view = viewScope.currentView()
          return view?.sessionID === sessionID
            ? view.activity()
            : activitySnapshot(sessionID, [], () => "idle")
        })
        return (
          <Show when={activity().observed > 0}>
            <box flexShrink={0} paddingLeft={1} paddingBottom={1}>
              <text fg={context.theme.text.muted}>⚡ Olympus · Active {activity().active} · {activity().state.attribution === "trusted" ? "Turn" : "View"} {activity().observed} · Peak {activity().peak}{activity().active > activity().visibleRows.length ? ` · +${activity().active - activity().visibleRows.length} more` : ""}</text>
              <For each={activity().visibleRows}>{(child) =>
                <text fg={context.theme.text.base}>● {child.agent} · {child.title}</text>
              }</For>
            </box>
          </Show>
        )
      },
    })
    return viewScope.dispose
  },
})
