import { Plugin } from "@opencode/plugin/tui"
import { createEffect, createMemo, createRoot, createSignal, For, onCleanup, Show } from "solid-js"
import {
  activitySnapshot,
  mountActivityView,
  subscribeActivityBoundary,
  type ActivityEventSource,
  type ActivitySession,
  type ActivityView,
  type Job,
} from "./activity.ts"

export default Plugin.define({
  id: "olympus.activity",
  setup(context) {
    // Retain only the current native route's observations across a slot remount.
    // Navigation creates a new window; there is no cross-view or disk history.
    const viewScope = createRoot((dispose) => {
      const currentSession = createMemo(() => {
        const route = context.ui.router.current()
        return route.type === "session" ? route.sessionID : undefined
      })
      const currentView = createMemo<ActivityView | undefined>(() => {
        const sessionID = currentSession()
        return sessionID ? { sessionID } : undefined
      })
      createEffect(() => { currentView() })
      return { currentView, dispose }
    })
    context.ui.slot({
      append: "session.composer.top",
      render({ sessionID }) {
        // Reading the native reactive store in a memo tracks session and job
        // transitions. No polling, commands, or child-session actions.
        // Older TUI Data types lack this optional job list.
        // Counts are view-local observations, not persisted session telemetry.
        const { getState, setState } = mountActivityView(sessionID, viewScope.currentView())
        const [boundaryRevision, setBoundaryRevision] = createSignal(0)
        const readSnapshot = (
          sessions: readonly ActivitySession[] = context.data.session.list(),
          deliveredUserInput = false,
        ) => activitySnapshot(
          sessionID,
          sessions,
          (id) => context.data.session.status(id),
          (context.data as unknown as { job?: { list: (id: string) => Job[] } }).job?.list(sessionID) ?? [],
          getState(),
          deliveredUserInput,
        )
        const unsubscribe = subscribeActivityBoundary(
          sessionID,
          context.data as unknown as ActivityEventSource,
          getState,
          readSnapshot,
          setState,
          () => setBoundaryRevision((revision) => revision + 1),
        )
        onCleanup(unsubscribe)
        const activity = createMemo(() => {
          boundaryRevision()
          const snapshot = readSnapshot()
          setState(snapshot.state)
          return snapshot
        })
        return (
          <Show when={activity().observed > 0 || activity().state.attribution === "trusted"}>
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
