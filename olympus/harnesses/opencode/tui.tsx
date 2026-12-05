import { Plugin } from "@opencode/plugin/tui"
import { createMemo, For, Show } from "solid-js"
import { activitySnapshot, type ActivityState, type Job } from "./activity.ts"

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
        let state: ActivityState = { observedChildren: new Set(), peakActive: 0 }
        const activity = createMemo(() => {
          const snapshot = activitySnapshot(
            sessionID,
            context.data.session.list(),
            (id) => context.data.session.status(id),
            (context.data as unknown as { job?: { list: (id: string) => Job[] } }).job?.list(sessionID) ?? [],
            state,
          )
          state = snapshot.state
          return snapshot
        })
        return (
          <Show when={activity().observed > 0}>
            <box flexShrink={0} paddingLeft={1} paddingBottom={1}>
              <text fg={context.theme.text.muted}>⚡ Olympus · {activity().active} active direct children</text>
              <Show when={activity().active > activity().visibleRows.length}>
                <text fg={context.theme.text.muted}>Showing {activity().visibleRows.length} of {activity().active}</text>
              </Show>
              <text fg={context.theme.text.muted}>{activity().observed} direct child sessions seen · peak {activity().peak} since this view opened</text>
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
