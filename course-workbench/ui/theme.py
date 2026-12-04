from __future__ import annotations

STYLE = """
:root {
    --cw-bg: #f5f7fb;
    --cw-surface: #ffffff;
    --cw-border: #e4e9f2;
    --cw-text: #172033;
    --cw-muted: #667085;
    --cw-subtle: #98a2b3;
    --cw-accent: #2563eb;
    --cw-accent-soft: #eef4ff;
    --cw-success: #067647;
    --cw-success-soft: #ecfdf3;
    --cw-warn: #b54708;
    --cw-warn-soft: #fffaeb;
    --cw-danger: #b42318;
    --cw-danger-soft: #fef3f2;
}
body {
    background: var(--cw-bg);
    color: var(--cw-text);
    font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
}
.nicegui-content, .q-page {
    padding: 0 !important;
}
.cw-shell {
    display: flex;
    width: 100%;
    min-height: 100vh;
    align-items: stretch;
}
.cw-sidebar {
    width: 288px;
    flex: 0 0 288px;
    height: 100vh;
    position: sticky;
    top: 0;
    display: flex;
    flex-direction: column;
    background: var(--cw-surface);
    border-right: 1px solid var(--cw-border);
}
.cw-sidebar-inner {
    min-height: 0;
    height: 100%;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 20px 16px 12px;
}
.cw-brand {
    display: flex;
    align-items: center;
    gap: 12px;
}
.cw-logo {
    width: 40px;
    height: 40px;
    flex: 0 0 40px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--cw-accent);
    color: #ffffff;
    font-size: 16px;
    font-weight: 700;
}
.cw-brand-title {
    font-size: 16px;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.01em;
}
.cw-brand-sub {
    margin-top: 2px;
    font-size: 12px;
    color: var(--cw-muted);
}
.cw-field-label {
    margin-top: 2px;
    font-size: 11px;
    font-weight: 600;
    color: var(--cw-muted);
    letter-spacing: 0.04em;
}
.cw-account {
    font-size: 12px;
    line-height: 1.45;
    color: var(--cw-muted);
    overflow-wrap: anywhere;
}
.cw-course-list {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding-right: 2px;
}
.cw-course-item {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px;
    border: 1px solid transparent;
    border-radius: 10px;
    cursor: pointer;
    transition: background-color 120ms ease, border-color 120ms ease;
}
.cw-course-item.is-active {
    background: var(--cw-accent-soft);
    border-color: #c7d7fe;
}
.cw-course-main {
    min-width: 0;
    flex: 1;
}
.cw-course-name {
    font-size: 13px;
    font-weight: 600;
    line-height: 1.35;
    overflow-wrap: anywhere;
}
.cw-course-meta {
    margin-top: 3px;
    font-size: 11px;
    color: var(--cw-muted);
}
.cw-count-pill {
    min-width: 22px;
    height: 22px;
    padding: 0 7px;
    border-radius: 999px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #f2f4f7;
    color: var(--cw-muted);
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
}
.cw-count-pill.is-hot {
    background: var(--cw-warn-soft);
    color: var(--cw-warn);
}
.cw-main {
    flex: 1;
    width: 100%;
    max-width: 1480px;
    min-width: 0;
    margin: 0 auto;
    padding: 24px 32px 40px;
}
.cw-topbar {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 22px;
}
.cw-page-title {
    font-size: 24px;
    font-weight: 700;
    line-height: 1.25;
    letter-spacing: -0.01em;
}
.cw-page-sub {
    margin-top: 4px;
    font-size: 13px;
    color: var(--cw-muted);
}
.cw-top-actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: 10px;
}
.cw-source {
    display: inline-flex;
    align-items: center;
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
}
.cw-source--ok {
    background: var(--cw-success-soft);
    color: var(--cw-success);
}
.cw-source--info {
    background: var(--cw-accent-soft);
    color: var(--cw-accent);
}
.cw-source--warn {
    background: var(--cw-warn-soft);
    color: var(--cw-warn);
}
.cw-source--muted {
    background: #f2f4f7;
    color: var(--cw-muted);
}
.cw-source--error {
    background: var(--cw-danger-soft);
    color: var(--cw-danger);
}
.cw-time {
    font-size: 12px;
    color: var(--cw-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}
.cw-btn {
    border-radius: 10px;
    font-weight: 600;
    text-transform: none;
}
.cw-metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 20px;
}
.cw-metric {
    min-width: 0;
    padding: 16px 16px 14px;
    background: var(--cw-surface);
    border: 1px solid var(--cw-border);
    border-radius: 14px;
    box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
}
.cw-metric-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--cw-muted);
}
.cw-metric-value {
    margin-top: 8px;
    font-size: 30px;
    font-weight: 700;
    line-height: 1.1;
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
}
.cw-metric-value--sm {
    margin-top: 12px;
    font-size: 18px;
    letter-spacing: -0.01em;
}
.cw-metric-hint {
    margin-top: 6px;
    font-size: 11px;
    color: var(--cw-subtle);
}
.cw-grid {
    display: grid;
    grid-template-columns: minmax(0, 2fr) minmax(300px, 1fr);
    gap: 20px;
    align-items: start;
}
.cw-panel {
    min-width: 0;
    background: var(--cw-surface);
    border: 1px solid var(--cw-border);
    border-radius: 14px;
    box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
}
.cw-detail {
    padding: 20px 20px 18px;
}
.cw-todo {
    padding: 18px;
}
.cw-panel-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
}
.cw-course-title {
    font-size: 20px;
    font-weight: 700;
    line-height: 1.3;
    letter-spacing: -0.01em;
    overflow-wrap: anywhere;
}
.cw-course-sub {
    margin-top: 4px;
    font-size: 12px;
    color: var(--cw-muted);
}
.cw-chip {
    display: inline-flex;
    align-items: center;
    border-radius: 999px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
}
.cw-chip--ok {
    background: var(--cw-success-soft);
    color: var(--cw-success);
}
.cw-chip--warn {
    background: var(--cw-warn-soft);
    color: var(--cw-warn);
}
.cw-chip--info {
    background: var(--cw-accent-soft);
    color: var(--cw-accent);
}
.cw-chip--muted {
    background: #f2f4f7;
    color: var(--cw-muted);
}
.cw-section {
    margin-top: 20px;
}
.cw-section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
}
.cw-section-title {
    font-size: 14px;
    font-weight: 700;
}
.cw-section-count {
    font-size: 11px;
    color: var(--cw-muted);
    font-variant-numeric: tabular-nums;
}
.cw-table {
    width: 100%;
    border: 1px solid var(--cw-border);
    border-radius: 10px;
    overflow-x: auto;
}
.cw-table .q-table__container {
    border-radius: 10px;
    overflow-x: auto;
}
.cw-table thead tr {
    background: #f8fafc;
}
.cw-table th {
    font-size: 11px;
    font-weight: 600;
    color: var(--cw-muted);
    text-transform: none;
    letter-spacing: 0.02em;
}
.cw-table td {
    font-size: 13px;
    color: var(--cw-text);
}
.cw-empty {
    padding: 28px 16px;
    border: 1px dashed #d5dbe7;
    border-radius: 12px;
    background: #fbfcfe;
    text-align: center;
}
.cw-empty-icon {
    font-size: 26px;
    color: var(--cw-subtle);
    margin-bottom: 6px;
}
.cw-empty-title {
    font-size: 14px;
    font-weight: 600;
}
.cw-empty-hint {
    margin-top: 4px;
    font-size: 12px;
    color: var(--cw-muted);
}
.cw-task-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-top: 12px;
    max-height: 560px;
    overflow-y: auto;
    overscroll-behavior: contain;
}
.cw-task {
    padding: 10px 12px;
    border: 1px solid var(--cw-border);
    border-radius: 10px;
}
.cw-task-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
}
.cw-task-title {
    font-size: 13px;
    font-weight: 600;
    line-height: 1.4;
    overflow-wrap: anywhere;
}
.cw-task-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-top: 6px;
    font-size: 11px;
    color: var(--cw-muted);
}
.cw-task-course {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.cw-task-due {
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}
.cw-footer {
    margin-top: 20px;
}
.cw-footer .q-expansion-item {
    background: var(--cw-surface);
    border: 1px solid var(--cw-border);
    border-radius: 12px;
}
@media (hover: hover) {
    .cw-course-item:hover {
        background: #f8faff;
    }
    .cw-table tbody tr:hover {
        background: #f8faff;
    }
}
@media (max-width: 1100px) {
    .cw-metrics {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .cw-grid {
        grid-template-columns: 1fr;
    }
}
@media (max-width: 640px) {
    .cw-table--activities th:nth-child(2),
    .cw-table--activities td:nth-child(2),
    .cw-table--activities th:nth-child(4),
    .cw-table--activities td:nth-child(4) {
        display: none;
    }
}
@media (max-width: 900px) {
    .cw-shell {
        flex-direction: column;
    }
    .cw-sidebar {
        width: 100%;
        height: auto;
        position: relative;
        flex: none;
        border-right: none;
        border-bottom: 1px solid var(--cw-border);
    }
    .cw-sidebar-inner {
        height: auto;
    }
    .cw-course-list {
        max-height: 240px;
    }
    .cw-main {
        padding: 20px 16px 32px;
    }
    .cw-topbar {
        flex-direction: column;
    }
    .cw-top-actions {
        justify-content: flex-start;
    }
}
"""


def state_tone(state: str | None) -> str:
    text = (state or "").strip()
    if text in {"已完成", "已结束", "已读"}:
        return "ok"
    if text in {"进行中"}:
        return "info"
    if text in {"未完成", "未开始", "未读"}:
        return "warn"
    return "muted"
