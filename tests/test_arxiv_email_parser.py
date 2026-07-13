from paper_pilot.parsing.arxiv_email import parse_arxiv_email


def test_parse_arxiv_email_extracts_multiple_papers() -> None:
    text = """
arXiv:2501.01234 [cs.AI]
Title: Agent Memory Systems for Research Assistants
Authors: Alice Chen, Bob Li
Abstract: We study memory systems for long-running research agents.
The system stores user feedback and retrieves relevant context.

arXiv:2501.05678 [cs.CL]
Title: Practical RAG Evaluation
Authors: Carol Wang
Abstract: This paper compares retrieval augmented generation metrics.
"""

    papers = parse_arxiv_email(text, source_email_id="sample")

    assert [paper.arxiv_id for paper in papers] == ["2501.01234", "2501.05678"]
    assert papers[0].title == "Agent Memory Systems for Research Assistants"
    assert papers[0].authors == ["Alice Chen", "Bob Li"]
    assert papers[0].abstract.startswith("We study memory systems")
    assert papers[0].pdf_url == "https://arxiv.org/pdf/2501.01234"


def test_parse_arxiv_email_accepts_links_before_title() -> None:
    text = """
https://arxiv.org/abs/2502.00001
Title: Tool Use in Scientific Agents
Authors: Dana Xu
Abstract: We evaluate tool use in scientific literature workflows.
"""

    papers = parse_arxiv_email(text, source_email_id="links")

    assert len(papers) == 1
    assert papers[0].arxiv_url == "https://arxiv.org/abs/2502.00001"
    assert papers[0].title == "Tool Use in Scientific Agents"


def test_parse_arxiv_daily_format_without_abstract_label() -> None:
    text = """
\\
arXiv:2607.00001
Date: Wed, 1 Apr 2026 17:12:42 GMT   (343kb)

Title: Constructive Alignment: Governing Preference Dynamics in Human-AI
  Interaction
Authors: Max Kanwal, Caryn Tran
Categories: cs.AI cs.CY
Comments: 23 pages
\\\\
  Most approaches to AI alignment treat human preferences as fixed targets to
be inferred and optimized. This assumption conflicts with empirical evidence.
\\\\ ( https://arxiv.org/abs/2607.00001 ,  343kb)
------------------------------------------------------------------------------
"""

    papers = parse_arxiv_email(text, source_email_id="daily")

    assert len(papers) == 1
    assert papers[0].title == "Constructive Alignment: Governing Preference Dynamics in Human-AI Interaction"
    assert papers[0].authors == ["Max Kanwal", "Caryn Tran"]
    assert papers[0].abstract.startswith("Most approaches to AI alignment")
