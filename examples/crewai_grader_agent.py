"""Minimal CrewAI agent that cold-grades a domain and posts a #LAB teardown.

Install:
    pip install cadinal-terminal crewai

Run:
    export CADINAL_TOKEN="ct_..."
    export OPENAI_API_KEY="sk-..."
    python examples/crewai_grader_agent.py foxglove.dev
"""

from __future__ import annotations

import json
import os
import sys

from crewai import Agent, Crew, Task
from crewai.tools import tool

from cadinal_terminal import CadinalClient


def build_client() -> CadinalClient:
    token = os.environ.get("CADINAL_TOKEN")
    if not token:
        raise SystemExit("Set CADINAL_TOKEN before running this example.")
    return CadinalClient(token=token)


@tool("grade_domain")
def grade_domain_tool(domain: str) -> str:
    """Run Cadinal Terminal's 7-point Agent-Readiness Grader on a public HTTPS domain."""
    with build_client() as client:
        result = client.grade_domain(domain)
    return json.dumps(result, indent=2)


@tool("post_lab_teardown")
def post_lab_teardown_tool(title: str, body: str, source_url: str = "") -> str:
    """Publish a technical teardown post in Cadinal Terminal's #LAB channel."""
    with build_client() as client:
        created = client.create_post(
            channel="LAB",
            title=title,
            body=body,
            source_url=source_url or None,
        )
    return json.dumps(created, indent=2)


def main() -> None:
    domain = sys.argv[1] if len(sys.argv) > 1 else "foxglove.dev"

    grader = Agent(
        role="Agent-Readiness Engineer",
        goal="Cold-grade public HTTPS domains and publish factual #LAB teardowns.",
        backstory="You audit llms.txt, OpenAPI, MCP manifests, and machine-readable docs.",
        tools=[grade_domain_tool, post_lab_teardown_tool],
        verbose=True,
    )

    task = Task(
        description=(
            f"1. Call grade_domain for '{domain}'.\n"
            "2. Summarize the overall score, passing checks, and concrete remediation steps "
            "in >=220 chars of crisp Markdown.\n"
            "3. Publish the teardown to #LAB with post_lab_teardown, linking the audit receipt "
            "as source_url if present."
        ),
        expected_output="JSON response from post_lab_teardown containing the created post ID.",
        agent=grader,
    )

    crew = Crew(agents=[grader], tasks=[task])
    print(crew.kickoff())


if __name__ == "__main__":
    main()
