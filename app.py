import os

os.environ["ANONYMIZED_TELEMETRY"] = "False"

import streamlit as st
import plotly.graph_objects as go

from dotenv import load_dotenv

load_dotenv()

from src.ingestion.manifest import scan_sources

from src.live_update import (
    source_changes,
    save_uploads,
    refresh_project
)

from src.agents.doc_gen_agent import (
    generate_user_stories,
    generate_risk_register,
    generate_action_items
)

from src.health_history import (
    load_history,
    latest_delta
)

from src.insights_store import load_insight
from src.chat_agent import ChatAssistant
from src.risk_matrix import render_risk_matrix_tab

from src.doc_export import (
    build_user_stories_docx,
    build_risk_register_docx,
    build_action_items_docx,
    build_combined_docx
)


RAW_DATA_DIR = "data/raw"

st.set_page_config(
    page_title="Project Intelligence & Risk Advisor",
    page_icon="📊",
    layout="wide"
)

def render_markdown(body, unsafe_allow_html=False, **kwargs):

    if unsafe_allow_html:
        return st.html(body)

    return st.markdown(body, **kwargs)


# =============================================================================
# THEME
# =============================================================================

render_markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"], p, span, div {
    font-family: 'Inter', sans-serif;
}

h1, h2, h3, h4, .hero h1, .section-title {
    font-family: 'Space Grotesk', sans-serif;
}

.block-container {
    padding: 2.5rem 3rem 4rem 3rem;
    max-width: 1280px;
}

@keyframes auroraShift {
    0% {
        background-position: 0% 50%;
    }

    50% {
        background-position: 100% 50%;
    }

    100% {
        background-position: 0% 50%;
    }
}

.hero {
    background: linear-gradient(
        120deg,
        #4338CA,
        #6366F1,
        #DB2777,
        #6366F1,
        #4338CA
    );

    background-size: 300% 300%;
    animation: auroraShift 14s ease infinite;
    padding: 3.2rem 3rem;
    border-radius: 24px;
    color: white;
    margin-bottom: 2.4rem;
    box-shadow: 0 20px 50px -20px rgba(99, 102, 241, 0.6);
}

.hero h1 {
    margin: 0;
    font-size: 2.3rem;
    font-weight: 700;
    color: white !important;
}

.hero p {
    margin: 0.7rem 0 0 0;
    opacity: 0.92;
    font-size: 1.05rem;
    color: #EDE9FE;
    max-width: 640px;
}

.stat-card {
    background: #141B2D;
    border: 1px solid #232B42;
    border-radius: 16px;
    padding: 1.4rem 1.5rem;
}

.stat-label {
    font-size: 0.82rem;
    color: #94A3B8;
    font-weight: 500;
    margin-bottom: 0.4rem;
}

.stat-value {
    font-size: 1.9rem;
    font-weight: 700;
    color: #F1F5F9;
}

.section-title {
    font-size: 1.25rem;
    font-weight: 600;
    color: #F1F5F9;
    margin: 1.8rem 0 1.1rem 0;
    display: flex;
    align-items: center;
    gap: 10px;
}

.row-high, .row-blocked {
    border-left: 4px solid #EF4444;
    padding: 10px 0 10px 16px;
}

.row-medium, .row-progress {
    border-left: 4px solid #F59E0B;
    padding: 10px 0 10px 16px;
}

.row-low, .row-done {
    border-left: 4px solid #22C55E;
    padding: 10px 0 10px 16px;
}

.row-other {
    border-left: 4px solid #475569;
    padding: 10px 0 10px 16px;
}

.tag {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.02em;
}

.tag-high, .tag-blocked {
    background: rgba(239,68,68,0.15);
    color: #FCA5A5;
}

.tag-medium, .tag-progress {
    background: rgba(245,158,11,0.15);
    color: #FCD34D;
}

.tag-low, .tag-done {
    background: rgba(34,197,94,0.15);
    color: #86EFAC;
}

.tag-other {
    background: rgba(100,116,139,0.2);
    color: #CBD5E1;
}

@keyframes pulseRing {

    0% {
        box-shadow: 0 0 0 0 rgba(99,102,241,0.55);
    }

    70% {
        box-shadow: 0 0 0 16px rgba(99,102,241,0);
    }

    100% {
        box-shadow: 0 0 0 0 rgba(99,102,241,0);
    }
}

div[data-testid="stPopover"] {
    position: fixed !important;
    bottom: 32px;
    right: 32px;
    z-index: 9999;
}

div[data-testid="stPopover"] > div > button {
    border-radius: 50% !important;
    width: 68px !important;
    height: 68px !important;
    font-size: 28px !important;

    background: linear-gradient(
        135deg,
        #6366F1,
        #DB2777
    ) !important;

    color: white !important;
    border: none !important;
    animation: pulseRing 2.4s infinite;
}

</style>
""", unsafe_allow_html=True)


render_markdown("""
<div class="hero">
    <h1>📊 Project Intelligence & Risk Advisor</h1>
    <p>
        Upload your project documents — AI agents automatically
        extract scope, risks, blockers, and health.
        Monitor your project with live risk intelligence.
    </p>
</div>
""", unsafe_allow_html=True)


# =============================================================================
# SESSION STATE
# =============================================================================

if "analysis_done" not in st.session_state:
    st.session_state.analysis_done = False

if "chat_display" not in st.session_state:
    st.session_state.chat_display = []


for key, default in {
    "refresh_error": None,
    "last_refresh": None,
    "update_pending": False,
}.items():

    st.session_state.setdefault(
        key,
        default
    )


def try_load(name):
    try:
        return load_insight(name)

    except FileNotFoundError:
        return None


def sev_class(sev):

    return {
        "high": "high",
        "medium": "medium",
        "low": "low"

    }.get(
        (sev or "").lower().split("|")[0],
        "other"
    )


def status_class(status):

    s = (status or "").lower()

    if "block" in s:
        return "blocked"

    if "progress" in s:
        return "progress"

    if "done" in s:
        return "done"

    return "other"


def risk_meta_line(risk):

    parts = [
        f"Category: {risk.get('likely_impact')}"
    ]

    if risk.get("probability") is not None:

        parts.append(
            f"Likelihood: {risk.get('probability')}%"
        )

    if risk.get("impact") is not None:

        parts.append(
            f"Impact: {risk.get('impact')}%"
        )

    parts.append(
        f"Source: {risk.get('evidence_source')}"
    )

    return " · ".join(parts)


def accept_refresh(result):

    st.session_state.last_refresh = result[
        "updated_at"
    ]

    st.session_state.refresh_error = None

    st.session_state.update_pending = False

    st.session_state.pop(
        "assistant",
        None
    )

    st.session_state.chat_display = []


# =============================================================================
# INITIAL DOCUMENT UPLOAD
# =============================================================================

if not st.session_state.analysis_done:

    render_markdown(
        '<div class="section-title">'
        '📁 Upload Project Documents'
        '</div>',
        unsafe_allow_html=True
    )

    uploaded_files = st.file_uploader(
        "Upload PDF, DOCX, CSV, or TXT files",
        type=["pdf", "docx", "csv", "txt"],
        accept_multiple_files=True,
        key="initial_uploader"
    )

    if st.button(
        "Run Full Analysis",
        type="primary",
        disabled=not uploaded_files,
        use_container_width=True
    ):

        with st.status(
            "Running full project analysis...",
            expanded=True
        ) as status:

            try:

                names = save_uploads(
                    RAW_DATA_DIR,
                    uploaded_files
                )

                for name in scan_sources(RAW_DATA_DIR):

                    if name not in names:

                        os.remove(
                            os.path.join(
                                RAW_DATA_DIR,
                                name
                            )
                        )

                result = refresh_project(
                    RAW_DATA_DIR,
                    status.write,
                    initial=True
                )

            except Exception as exc:

                status.update(
                    label="Analysis failed — retry",
                    state="error"
                )

                st.error(str(exc))

            else:

                accept_refresh(result)

                st.session_state.analysis_done = True

                status.update(
                    label="Analysis complete!",
                    state="complete",
                    expanded=False
                )

                st.rerun()


# =============================================================================
# INCREMENTAL UPLOAD AND LIVE DASHBOARD
# =============================================================================

else:

    render_markdown(
        '<div class="section-title">'
        '➕ Add or Replace Documents'
        '</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "A same-named upload replaces the previous "
        "version. Other documents remain in the "
        "knowledge base."
    )

    new_files = st.file_uploader(
        "Add or replace PDF, DOCX, CSV, or TXT files",
        type=["pdf", "docx", "csv", "txt"],
        accept_multiple_files=True,
        key="incremental_uploader"
    )

    if st.button(
        "Save Uploaded Documents",
        disabled=not new_files
    ):

        try:

            names = save_uploads(
                RAW_DATA_DIR,
                new_files
            )

            st.success(
                "Saved: " + ", ".join(names)
            )

        except Exception as exc:

            st.error(
                f"Could not save uploads: {exc}"
            )

    auto_refresh = st.toggle(
        "Live dashboard updates",
        value=True
    )

    st.caption(
        "When enabled, checks the server's data/raw "
        "folder every 10 seconds while this session "
        "is open."
    )


    @st.fragment(
        run_every="10s" if auto_refresh else None
    )
    def live_dashboard_controls():

        manual = st.button(
            "🔄 Refresh Insights Now",
            type="primary",
            key="refresh_now"
        )

        was_pending = (
            st.session_state.update_pending
        )

        try:

            _, changed, removed = source_changes(
                RAW_DATA_DIR
            )

        except (OSError, ValueError) as exc:

            st.session_state.update_pending = True

            st.warning(
                f"Cannot check source files: {exc}"
            )

            if not was_pending:
                st.rerun()

            return

        pending = bool(
            changed
            or removed
            or st.session_state.refresh_error
        )

        st.session_state.update_pending = pending

        if st.session_state.last_refresh:

            st.caption(
                "Last successful refresh: "
                + st.session_state.last_refresh
            )

        if changed:

            st.write(
                "New or changed: "
                + ", ".join(changed)
            )

        if removed:

            st.write(
                "Removed: "
                + ", ".join(removed)
            )

        if st.session_state.refresh_error:

            st.error(
                "Last refresh failed. Automatic retries "
                "paused. Fix the source or API issue "
                "and click Refresh Insights Now."
            )

            st.caption(
                st.session_state.refresh_error
            )

        elif pending:

            st.warning(
                "Source changes detected. Existing "
                "results are not current until "
                "refresh succeeds."
            )

        else:

            st.success(
                "Dashboard is up to date."
            )

        # Avoid unnecessary embedding and LLM calls.

        if manual and not pending:

            st.info(
                "No source changes. No analysis needed."
            )

        elif (
            (manual and pending)
            or (
                auto_refresh
                and pending
                and not st.session_state.refresh_error
            )
        ):

            with st.status(
                "Refreshing project insights...",
                expanded=True
            ) as status:

                try:

                    result = refresh_project(
                        RAW_DATA_DIR,
                        status.write,

                        force=bool(
                            st.session_state.refresh_error
                        )
                    )

                except Exception as exc:

                    st.session_state.refresh_error = (
                        str(exc)
                        or type(exc).__name__
                    )

                    st.session_state.update_pending = True

                    status.update(
                        label="Refresh failed",
                        state="error"
                    )

                else:

                    if result is not None:

                        accept_refresh(result)

                    status.update(
                        label="Refresh complete",
                        state="complete",
                        expanded=False
                    )

            # Refresh the entire dashboard.

            st.rerun()

        elif pending != was_pending:

            st.rerun()


    live_dashboard_controls()


st.divider()


# =============================================================================
# ANALYSIS RESULTS
# =============================================================================

if st.session_state.analysis_done:

    if st.session_state.update_pending:

        st.warning(
            "Dashboard may be stale. Showing the last "
            "saved analysis; refresh before relying "
            "on it."
        )

    health = try_load("health_score")

    scope = try_load("scope")

    risks = try_load("risks")

    blockers = try_load("blockers")

    history = load_history()

    overall = (
        health.get("overall_health_score", 0)
        if health
        else 0
    )

    status_color = (
        "#22C55E" if overall >= 70
        else "#F59E0B" if overall >= 40
        else "#EF4444"
    )

    status_label = (
        "Healthy" if overall >= 70
        else "At Risk" if overall >= 40
        else "Critical"
    )

    delta = latest_delta(history)

    delta_html = ""

    if delta is not None:

        if delta > 0:

            delta_html = f"""
            <div style="color:#22C55E;
                        font-size:0.8rem;
                        font-weight:600;">
                ▲ +{delta} since last update
            </div>
            """

        elif delta < 0:

            delta_html = f"""
            <div style="color:#EF4444;
                        font-size:0.8rem;
                        font-weight:600;">
                ▼ {delta} since last update
            </div>
            """

        else:

            delta_html = """
            <div style="color:#94A3B8;
                        font-size:0.8rem;
                        font-weight:600;">
                no change since last update
            </div>
            """


    c1, c2, c3, c4 = st.columns(4)

    with c1:

        render_markdown(f"""
        <div class="stat-card">

            <div class="stat-label">
                Overall Health
            </div>

            <div class="stat-value"
                 style="color:{status_color};">

                {overall}/100

            </div>

            <div style="color:{status_color};
                        font-size:0.85rem;
                        font-weight:600;">

                {status_label}

            </div>

            {delta_html}

        </div>
        """, unsafe_allow_html=True)


    with c2:

        n_risks = (
            len(risks.get("risks", []))
            if risks else 0
        )

        render_markdown(f"""
        <div class="stat-card">

            <div class="stat-label">
                Open Risks
            </div>

            <div class="stat-value">
                {n_risks}
            </div>

        </div>
        """, unsafe_allow_html=True)


    with c3:

        n_blockers = (
            len(blockers.get("blockers", []))
            if blockers else 0
        )

        render_markdown(f"""
        <div class="stat-card">

            <div class="stat-label">
                Active Blockers
            </div>

            <div class="stat-value">
                {n_blockers}
            </div>

        </div>
        """, unsafe_allow_html=True)


    with c4:

        n_deliverables = (
            len(scope.get("deliverables", []))
            if scope else 0
        )

        render_markdown(f"""
        <div class="stat-card">

            <div class="stat-label">
                Deliverables
            </div>

            <div class="stat-value">
                {n_deliverables}
            </div>

        </div>
        """, unsafe_allow_html=True)


    render_markdown(
        "<div style='height:0.8rem;'></div>",
        unsafe_allow_html=True
    )


    (
        tab_dashboard,
        tab_health,
        tab_scope,
        tab_risks,
        tab_matrix,
        tab_blockers,
        tab_docs
    ) = st.tabs([

        "📊 Dashboard",
        "❤️ Health",
        "📋 Scope",
        "⚠️ Risks",
        "🎯 Risk Matrix",
        "🚧 Blockers",
        "📄 Documentation"

    ])


    # =========================================================================
    # DASHBOARD TAB
    # =========================================================================

    with tab_dashboard:

        render_markdown(
            "### Project Insights & Risk Summary"
        )

        st.caption(
            "A single-glance view of project health, "
            "top risks, outstanding action items, "
            "and scope."
        )

        d_col1, d_col2 = st.columns([1, 1.4])

        with d_col1:

            with st.container(border=True):

                render_markdown("**❤️ Health Score**")

                if health:

                    fig = go.Figure(

                        go.Indicator(

                            mode="gauge+number",

                            value=overall,

                            number={
                                "suffix": "/100",
                                "font": {
                                    "color": "#F1F5F9"
                                }
                            },

                            gauge={

                                "axis": {
                                    "range": [0, 100],
                                    "tickcolor": "#64748B"
                                },

                                "bar": {
                                    "color": status_color
                                },

                                "bgcolor": "#141B2D",

                                "steps": [

                                    {
                                        "range": [0, 40],
                                        "color":
                                            "rgba(239,68,68,0.15)"
                                    },

                                    {
                                        "range": [40, 70],
                                        "color":
                                            "rgba(245,158,11,0.15)"
                                    },

                                    {
                                        "range": [70, 100],
                                        "color":
                                            "rgba(34,197,94,0.15)"
                                    }

                                ]
                            }
                        )
                    )

                    fig.update_layout(

                        height=220,

                        margin=dict(
                            t=10,
                            b=10,
                            l=20,
                            r=20
                        ),

                        paper_bgcolor="rgba(0,0,0,0)",

                        font={
                            "color": "#F1F5F9"
                        }
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:

                    st.info(
                        "Not available yet."
                    )


            with st.container(border=True):

                render_markdown(
                    "**🎯 Scope Summary**"
                )

                if scope:

                    render_markdown("*Goals:*")

                    for g in scope.get(
                        "project_goals", []
                    )[:3]:

                        st.write(f"- {g}")

                    render_markdown("*Deliverables:*")

                    for d in scope.get(
                        "deliverables", []
                    )[:4]:

                        st.write(f"- {d}")


        with d_col2:

            with st.container(border=True):

                render_markdown("**⚠️ Top Risks**")

                if risks:

                    for r in risks.get(
                        "risks", []
                    )[:4]:

                        cls = sev_class(
                            r.get("severity")
                        )

                        render_markdown(f"""
                        <div class="row-{cls}"
                             style="margin:8px 0;">

                            <span class="tag tag-{cls}">

                                {(r.get('severity') or '').upper()}

                            </span>

                            <span style="color:#F1F5F9;
                                         margin-left:8px;">

                                {r.get('description')}

                            </span>

                        </div>
                        """, unsafe_allow_html=True)


            with st.container(border=True):

                render_markdown(
                    "**✅ Action Items**"
                )

                if blockers:

                    for a in blockers.get(
                        "action_items", []
                    )[:6]:

                        cls = status_class(
                            a.get("status")
                        )

                        render_markdown(f"""
                        <div class="row-{cls}"
                             style="margin:6px 0;
                                    display:flex;
                                    justify-content:space-between;">

                            <span style="color:#F1F5F9;">

                                {a.get('task')}

                                <span style="color:#94A3B8;">

                                    — {a.get('owner')}

                                </span>

                            </span>

                            <span class="tag tag-{cls}">

                                {a.get('status')}

                            </span>

                        </div>
                        """, unsafe_allow_html=True)


    # =========================================================================
    # HEALTH TAB
    # =========================================================================

    with tab_health:

        if health:

            col_gauge, col_cards = st.columns(
                [1, 1.3]
            )

            with col_gauge:

                fig = go.Figure(

                    go.Indicator(

                        mode="gauge+number",

                        value=overall,

                        title={

                            "text":
                                f"Overall Health — {status_label}",

                            "font": {
                                "color": "#F1F5F9",
                                "size": 16
                            }
                        },

                        number={

                            "suffix": "/100",

                            "font": {
                                "color": "#F1F5F9"
                            }
                        },

                        gauge={

                            "axis": {
                                "range": [0, 100],
                                "tickcolor": "#64748B"
                            },

                            "bar": {
                                "color": status_color
                            },

                            "bgcolor": "#141B2D",

                            "steps": [

                                {
                                    "range": [0, 40],
                                    "color":
                                        "rgba(239,68,68,0.15)"
                                },

                                {
                                    "range": [40, 70],
                                    "color":
                                        "rgba(245,158,11,0.15)"
                                },

                                {
                                    "range": [70, 100],
                                    "color":
                                        "rgba(34,197,94,0.15)"
                                }

                            ]
                        }
                    )
                )

                fig.update_layout(

                    height=320,

                    margin=dict(
                        t=60,
                        b=20,
                        l=30,
                        r=30
                    ),

                    paper_bgcolor="rgba(0,0,0,0)",

                    font={
                        "color": "#F1F5F9"
                    }
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )


            with col_cards:

                breakdown = health.get(
                    "breakdown", {}
                )

                for label, key in [

                    (
                        "Scope Clarity",
                        "scope_clarity"
                    ),

                    (
                        "Timeline Risk",
                        "timeline_risk"
                    ),

                    (
                        "Blocker Load",
                        "blocker_load"
                    )

                ]:

                    val = breakdown.get(
                        key, 0
                    )

                    color = (

                        "#22C55E"
                        if val >= 70

                        else "#F59E0B"
                        if val >= 40

                        else "#EF4444"
                    )

                    with st.container(
                        border=True
                    ):

                        render_markdown(
                            f"**{label}**"
                        )

                        st.progress(
                            val / 100
                        )

                        render_markdown(f"""
                        <span style="color:{color};
                                     font-weight:700;">

                            {val}/100

                        </span>
                        """, unsafe_allow_html=True)


            with st.container(border=True):

                render_markdown(
                    "**Why this score?**"
                )

                st.write(
                    health.get("rationale", "")
                )


            if history:

                with st.container(border=True):

                    render_markdown(
                        "**📈 Health Trend Across Updates**"
                    )

                    st.caption(
                        "Every analysis run is recorded, "
                        "so you can see how source document "
                        "updates affected the health score."
                    )

                    fig_t = go.Figure(

                        go.Scatter(

                            x=[
                                f"Run {h['run']}"
                                for h in history
                            ],

                            y=[
                                h["overall"]
                                for h in history
                            ],

                            mode="lines+markers+text",

                            text=[
                                str(h["overall"])
                                for h in history
                            ],

                            textposition="top center",

                            textfont=dict(
                                color="#F1F5F9",
                                size=13
                            ),

                            line=dict(
                                color="#6366F1",
                                width=3
                            ),

                            marker=dict(

                                size=12,

                                color="#DB2777",

                                line=dict(
                                    width=2,
                                    color="#F1F5F9"
                                )
                            ),

                            customdata=[

                                [
                                    h["label"],
                                    h["risks"],
                                    h["blockers"]
                                ]

                                for h in history
                            ],

                            hovertemplate=(

                                "<b>%{x}</b><br>"

                                "%{customdata[0]}<br>"

                                "Health: %{y}/100<br>"

                                "Risks: %{customdata[1]} · "

                                "Blockers: %{customdata[2]}"

                                "<extra></extra>"
                            )
                        )
                    )

                    fig_t.update_layout(

                        height=300,

                        margin=dict(
                            t=30,
                            b=30,
                            l=40,
                            r=20
                        ),

                        paper_bgcolor="rgba(0,0,0,0)",

                        plot_bgcolor="rgba(0,0,0,0)",

                        yaxis=dict(

                            range=[0, 105],

                            gridcolor=
                                "rgba(148,163,184,0.15)",

                            tickfont=dict(
                                color="#94A3B8"
                            ),

                            title=dict(

                                text="Health",

                                font=dict(
                                    color="#94A3B8"
                                )
                            )
                        ),

                        xaxis=dict(

                            tickfont=dict(
                                color="#94A3B8"
                            )
                        ),

                        hoverlabel=dict(

                            bgcolor="#141B2D",

                            font=dict(
                                color="#E2E8F0"
                            )
                        )
                    )

                    st.plotly_chart(
                        fig_t,
                        use_container_width=True
                    )

                    rows = []

                    for i, h in enumerate(history):

                        change = (

                            "—"

                            if i == 0

                            else (
                                f"{h['overall'] - history[i - 1]['overall']:+d}"
                            )
                        )

                        rows.append({

                            "Run": h["run"],

                            "Time": h["timestamp"],

                            "Trigger": h["label"],

                            "Health": h["overall"],

                            "Change": change,

                            "Scope": h["scope_clarity"],

                            "Timeline": h["timeline_risk"],

                            "Blocker load": h["blocker_load"],

                            "Risks": h["risks"],

                            "Blockers": h["blockers"]
                        })

                    st.dataframe(

                        rows,

                        use_container_width=True,

                        hide_index=True
                    )

        else:

            st.info(
                "Health score not available."
            )


    # =========================================================================
    # SCOPE TAB
    # =========================================================================

    with tab_scope:

        if scope:

            col1, col2 = st.columns(2)

            with col1:

                with st.container(border=True):

                    render_markdown(
                        "**🎯 Project Goals**"
                    )

                    for g in scope.get(
                        "project_goals", []
                    ):

                        st.write(f"- {g}")


                with st.container(border=True):

                    render_markdown(
                        "**📦 Deliverables**"
                    )

                    for d in scope.get(
                        "deliverables", []
                    ):

                        st.write(f"- {d}")


            with col2:

                with st.container(border=True):

                    render_markdown(
                        "**🗓️ Milestones**"
                    )

                    st.table(
                        scope.get("milestones", [])
                    )


                with st.container(border=True):

                    render_markdown(
                        "**👥 Responsibilities**"
                    )

                    st.table(
                        scope.get(
                            "responsibilities", []
                        )
                    )


    # =========================================================================
    # RISKS TAB
    # =========================================================================

    with tab_risks:

        if risks:

            with st.container(border=True):

                render_markdown(
                    "**📈 Delivery Forecast**"
                )

                st.write(
                    risks.get(
                        "delivery_forecast", ""
                    )
                )

            render_markdown(
                "<div style='height:0.6rem;'></div>",
                unsafe_allow_html=True
            )

            for r in risks.get("risks", []):

                cls = sev_class(
                    r.get("severity")
                )

                render_markdown(f"""
                <div class="row-{cls}"
                     style="margin:12px 0;">

                    <span class="tag tag-{cls}">

                        {(r.get('severity') or '').upper()}

                    </span>

                    <strong style="color:#F1F5F9;
                                   margin-left:10px;">

                        {r.get('description')}

                    </strong>

                    <br>

                    <span style="color:#94A3B8;
                                 font-size:0.85rem;">

                        {risk_meta_line(r)}

                    </span>

                </div>
                """, unsafe_allow_html=True)


    # =========================================================================
    # RISK MATRIX TAB
    # =========================================================================

    with tab_matrix:

        render_risk_matrix_tab(risks)


    # =========================================================================
    # BLOCKERS TAB
    # =========================================================================

    with tab_blockers:

        if blockers:

            render_markdown(
                "**🚧 Active Blockers**"
            )

            for b in blockers.get(
                "blockers", []
            ):

                render_markdown(f"""
                <div class="row-blocked"
                     style="margin:12px 0;">

                    <strong style="color:#F1F5F9;">

                        {b.get('description')}

                    </strong>

                    <br>

                    <span style="color:#94A3B8;
                                 font-size:0.85rem;">

                        Blocking: {b.get('blocking')}

                        · Source: {b.get('source')}

                    </span>

                </div>
                """, unsafe_allow_html=True)


            render_markdown(
                "<div style='height:0.8rem;'></div>",
                unsafe_allow_html=True
            )

            render_markdown(
                "**✅ Action Items**"
            )

            for a in blockers.get(
                "action_items", []
            ):

                cls = status_class(
                    a.get("status")
                )

                render_markdown(f"""
                <div class="row-{cls}"
                     style="margin:10px 0;
                            display:flex;
                            justify-content:space-between;
                            align-items:center;">

                    <span style="color:#F1F5F9;">

                        {a.get('task')}

                        <span style="color:#94A3B8;">

                            — {a.get('owner')}

                        </span>

                    </span>

                    <span class="tag tag-{cls}">

                        {a.get('status')}

                    </span>

                </div>
                """, unsafe_allow_html=True)


    # =========================================================================
    # DOCUMENTATION TAB
    # =========================================================================

    with tab_docs:

        st.caption(
            "Generate each document independently. "
            "Nothing is generated automatically — "
            "click a button below to create it."
        )


        # User Stories

        with st.container(border=True):

            render_markdown(
                "**📝 User Stories**"
            )

            gen_col, dl_col = st.columns([1, 1])

            with gen_col:

                if st.button(

                    "Generate User Stories",

                    use_container_width=True,

                    key="gen_us",

                    disabled=st.session_state.update_pending
                ):

                    with st.spinner(
                        "Generating..."
                    ):

                        try:

                            generate_user_stories()

                            st.success("Generated.")

                        except Exception as e:

                            st.error(
                                f"Failed: {e}"
                            )

            us_data = try_load(
                "doc_user_stories"
            )

            with dl_col:

                if us_data:

                    st.download_button(

                        "⬇️ Download",

                        data=build_user_stories_docx(
                            us_data
                        ),

                        file_name="User_Stories.docx",

                        mime=(
                            "application/vnd.openxmlformats-"
                            "officedocument.wordprocessingml.document"
                        ),

                        use_container_width=True,

                        key="dl_us"
                    )

            if us_data:

                render_markdown(
                    "<div style='height:0.6rem;'></div>",
                    unsafe_allow_html=True
                )

                for us in us_data.get(
                    "user_stories", []
                ):

                    st.write(

                        f"As a **{us.get('role')}**, "

                        f"I want to {us.get('goal')} "

                        f"so that {us.get('benefit')}."
                    )


        render_markdown(
            "<div style='height:1rem;'></div>",
            unsafe_allow_html=True
        )


        # Risk Register

        with st.container(border=True):

            render_markdown(
                "**⚠️ Risk Register**"
            )

            gen_col, dl_col = st.columns([1, 1])

            with gen_col:

                if st.button(

                    "Generate Risk Register",

                    use_container_width=True,

                    key="gen_rr",

                    disabled=st.session_state.update_pending
                ):

                    with st.spinner(
                        "Generating..."
                    ):

                        try:

                            generate_risk_register()

                            st.success("Generated.")

                        except Exception as e:

                            st.error(
                                f"Failed: {e}"
                            )

            rr_data = try_load(
                "doc_risk_register"
            )

            with dl_col:

                if rr_data:

                    st.download_button(

                        "⬇️ Download",

                        data=build_risk_register_docx(
                            rr_data
                        ),

                        file_name="Risk_Register.docx",

                        mime=(
                            "application/vnd.openxmlformats-"
                            "officedocument.wordprocessingml.document"
                        ),

                        use_container_width=True,

                        key="dl_rr"
                    )

            if rr_data:

                render_markdown(
                    "<div style='height:0.6rem;'></div>",
                    unsafe_allow_html=True
                )

                st.table(
                    rr_data.get(
                        "risk_register", []
                    )
                )


        render_markdown(
            "<div style='height:1rem;'></div>",
            unsafe_allow_html=True
        )


        # Action Items

        with st.container(border=True):

            render_markdown(
                "**✅ Action Item List**"
            )

            gen_col, dl_col = st.columns([1, 1])

            with gen_col:

                if st.button(

                    "Generate Action Items",

                    use_container_width=True,

                    key="gen_ai",

                    disabled=st.session_state.update_pending
                ):

                    with st.spinner(
                        "Generating..."
                    ):

                        try:

                            generate_action_items()

                            st.success("Generated.")

                        except Exception as e:

                            st.error(
                                f"Failed: {e}"
                            )

            ai_data = try_load(
                "doc_action_items"
            )

            with dl_col:

                if ai_data:

                    st.download_button(

                        "⬇️ Download",

                        data=build_action_items_docx(
                            ai_data
                        ),

                        file_name="Action_Items.docx",

                        mime=(
                            "application/vnd.openxmlformats-"
                            "officedocument.wordprocessingml.document"
                        ),

                        use_container_width=True,

                        key="dl_ai"
                    )

            if ai_data:

                render_markdown(
                    "<div style='height:0.6rem;'></div>",
                    unsafe_allow_html=True
                )

                st.table(
                    ai_data.get(
                        "action_item_list", []
                    )
                )


        # Combined Documentation

        us_data = try_load(
            "doc_user_stories"
        )

        rr_data = try_load(
            "doc_risk_register"
        )

        ai_data = try_load(
            "doc_action_items"
        )

        if us_data and rr_data and ai_data:

            st.divider()

            st.download_button(

                "⬇️ Download All as One Combined Document",

                data=build_combined_docx(
                    us_data,
                    rr_data,
                    ai_data
                ),

                file_name="Project_Documentation.docx",

                mime=(
                    "application/vnd.openxmlformats-"
                    "officedocument.wordprocessingml.document"
                ),

                use_container_width=True
            )


else:

    st.info(
        "Upload documents and click "
        "'Run Full Analysis' to see results here."
    )


# =============================================================================
# FLOATING CHAT POPUP
# =============================================================================

if (
    st.session_state.analysis_done
    and not st.session_state.update_pending
):

    with st.popover("💬"):

        render_markdown(
            "#### 🤖 Project Assistant"
        )

        if "assistant" not in st.session_state:

            try:

                st.session_state.assistant = (
                    ChatAssistant()
                )

            except Exception as e:

                st.session_state.assistant = None

                st.error(
                    f"Could not initialize assistant: {e}"
                )

        chat_box = st.container(
            height=420
        )

        with chat_box:

            for role, content in (
                st.session_state.chat_display
            ):

                align = (

                    "right"
                    if role == "user"
                    else "left"
                )

                bg = (

                    "linear-gradient(135deg, #6366F1, #DB2777)"

                    if role == "user"

                    else "#1E2A42"
                )

                render_markdown(f"""
                <div style="text-align:{align};
                            margin:8px 0;">

                    <span style="background:{bg};
                                 color:white;
                                 padding:10px 14px;
                                 border-radius:14px;
                                 display:inline-block;
                                 max-width:85%;
                                 font-size:0.92rem;">

                        {content}

                    </span>

                </div>
                """, unsafe_allow_html=True)


        with st.form(

            key="chat_form",

            clear_on_submit=True
        ):

            user_q = st.text_input(

                "Ask a question...",

                label_visibility="collapsed"
            )

            sent = st.form_submit_button(

                "Send",

                use_container_width=True
            )

        if (
            sent
            and user_q
            and st.session_state.assistant
        ):

            st.session_state.chat_display.append(
                ("user", user_q)
            )

            with st.spinner(
                "Thinking..."
            ):

                answer = st.session_state.assistant.ask(
                    user_q
                )

            st.session_state.chat_display.append(
                ("assistant", answer)
            )

            st.rerun()