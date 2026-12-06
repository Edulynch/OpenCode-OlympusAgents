import { Plugin } from "@opencode/plugin/tui"
import { createMemo, createSignal, For, onCleanup, Show } from "solid-js"
import {
  activitySnapshot,
  subscribeActivityBoundary,
  type ActivityEventSource,
  type ActivitySession,
  type ActivityState,
  type Job,
} from "./activity.ts"

export default Plugin.define({
  id: "olympus.activity",
  setup(context) {
    context.ui.slot({
      append: "session.composer.top",
      render({ sessionID }) {
        // Reading the native reactive store in a memo tracks session and job
        // transitions. No polling, commands, or child-session actions.
        // Older TUI Data types lack this optional job list.
        // Counts are view-local observations, not persisted session telemetry.
        let state: ActivityState = { observedChildren: new Set(), peakActive: 0, attribution: "initial" }
        const [boundaryRevision, setBoundaryRevision] = createSignal(0)
        const readSnapshot = (
          sessions: readonly ActivitySession[] = context.data.session.list(),
          deliveredUserInput = false,
        ) => activitySnapshot(
          sessionID,
          sessions,
          (id) => context.data.session.status(id),
          (context.data as unknown as { job?: { list: (id: string) => Job[] } }).job?.list(sessionID) ?? [],
          state,
          deliveredUserInput,
        )
        const unsubscribe = subscribeActivityBoundary(
          sessionID,
          context.data as unknown as ActivityEventSource,
          () => state,
          readSnapshot,
          (next) => { state = next },
          () => setBoundaryRevision((revision) => revision + 1),
        )
        onCleanup(unsubscribe)
        const activity = createMemo(() => {
          boundaryRevision()
          const snapshot = readSnapshot()
          state = snapshot.state
          return snapshot
        })
        return (
          <Show when={activity().observed > 0 || activity().attribution === "trusted"}>
            <box flexShrink={0} paddingLeft={1} paddingBottom={1}>
              <text fg={context.theme.text.muted}>⚡ Olympus · {activity().active} active direct children</text>
              <Show when={activity().active > activity().visibleRows.length}>
                <text fg={context.theme.text.muted}>Showing {activity().visibleRows.length} of {activity().active}</text>
              </Show>
              <text fg={context.theme.text.muted}>
                {activity().observed} direct child sessions observed · peak {activity().peak} · {activity().attribution === "trusted"
                  ? "since last observed delivered user input"
                  : "view-local, input boundary unknown"}
              </text>
              <For each={activity().visibleRows}>{(child) =>
                <text fg={context.theme.text.base}>● {child.agent} · {child.title}</text>
              }</For>
            </box>
          </Show>
        )
      },
    })
  },
})
