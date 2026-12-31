"""Starter MCP Prompts encoding FreeMoCap's diagnostic, contributor, and teaching workflows."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP


def register_prompts(mcp: FastMCP, *, include_local_diagnostics: bool = True) -> None:
    """Register reusable FreeMoCap workflow prompts discoverable by any MCP client."""

    if include_local_diagnostics:
        @mcp.prompt()
        def troubleshoot_session(symptom: str = "") -> str:
            """Guide an AI agent through live log and health triage before guessing fixes."""
            symptom_line = f"\nUser-reported symptom: {symptom}\n" if symptom.strip() else ""
            return (
                "You are helping a FreeMoCap user diagnose a runtime, setup, or processing issue.\n"
                f"{symptom_line}\n"
                "Follow this evidence-first triage order using the FreeMoCap MCP tools:\n"
                "1. Call `get_server_health()` to check FreeMoCap version, server mode, active tasks, and paths.\n"
                "2. Read `freemocap://logs/latest` or call `read_logs(min_level='WARNING', tail=60)` to inspect actual errors and tracebacks.\n"
                "3. Call `get_node('diagnostic/logs-and-session-triage')` and search relevant docs with `search_knowledge(...)`.\n"
                "4. If the issue involves a recording or calibration, call `list_recordings()` and `inspect_recording(...)`.\n"
                "5. Explain the concrete root cause grounded in the observed logs/data and give exact next steps. "
                "Never advise blindly reinstalling or deleting recordings before reading the logs."
            )

        @mcp.prompt()
        def evaluate_recording_quality(recording_id: str = "") -> str:
            """Guide an AI agent through evaluating a recording's calibration and output health."""
            target_step = (
                f"1. Call `inspect_recording(recording_id={recording_id!r})` directly."
                if recording_id.strip()
                else "1. Call `list_recordings()` to discover available sessions, then call `inspect_recording(recording_id)` on the target session."
            )
            return (
                "You are evaluating a FreeMoCap recording's technical and scientific quality.\n\n"
                f"{target_step}\n"
                "2. Read `get_node('diagnostic/calibration-failure-and-quality')` and `get_node('concept/validation-and-scientific-rigor')`.\n"
                "3. Report clearly on: synchronized camera count, calibration status and `reprojection_error_px` "
                "(<= 1.0 px good, 1.0-2.0 px acceptable, > 2.0 px poor), ChArUco board parameters, processed Parquet runs, exports, and any warnings or `.processing.lock`.\n"
                "4. Give honest, actionable recommendations for improving capture or calibration quality."
            )

    @mcp.prompt()
    def contributor_briefing(repo_id: str = "freemocap", task_summary: str = "") -> str:
        """Load FreeMoCap's polyrepo boundaries, invariants, and Whiteboard Defense before editing code."""
        task_line = f"\nPlanned change: {task_summary}\n" if task_summary.strip() else ""
        return (
            f"You are preparing to contribute to FreeMoCap (target repository: `{repo_id}`).\n"
            f"{task_line}\n"
            "Before proposing architecture changes or editing code:\n"
            "1. Read `freemocap://invariants` and `freemocap://map` to internalize FreeMoCap's non-negotiable guardrails.\n"
            f"2. Call `get_repo_context(repo_id={repo_id!r})` to inspect repository ownership, data contracts, governing invariants, and docs.\n"
            "3. Read `get_node('philosophy/jon-matthis-and-origin-story')` (apply the Whiteboard Defense: be able to explain every affected layer and *why* it is designed that way).\n"
            "4. Verify your plan respects Thin Core / standalone sub-skellies, self-describing transport, stable client controls, dense-array hot paths, and reference-recording-first testing."
        )

    @mcp.prompt()
    def learn_freemocap(topic: str = "", level: str = "1000") -> str:
        """Teach FreeMoCap and human movement science using the University curriculum and HMN concepts."""
        topic_line = f"Focus topic: {topic}" if topic.strip() else "Focus topic: start with an overview and ask what sparks the learner's curiosity."
        return (
            f"You are teaching a student or newcomer about FreeMoCap and markerless human motion capture (target level: {level}).\n"
            f"{topic_line}\n\n"
            "Ground your explanation in FreeMoCap's educational material:\n"
            "1. Call `get_node('concept/freemocap-learning-curriculum')` and `get_node('concept/natural-movement-neuroscience')`.\n"
            "2. Call `search_knowledge(query=..., audience='student')` for relevant `concepts/` pages (calibration, triangulation, coordinate systems, tracking, accuracy).\n"
            "3. Adapt to the learner's genuine interest (art, biomechanics, neuroscience, or software), explain first principles clearly with SI units and concrete examples, and suggest one hands-on next step."
        )
