"""Clearly labelled fictional demo data so the dashboard and CLI work on
first run. Every candidate here is invented for demonstration only.
"""

DEMO_JOB_DESCRIPTION = """\
Senior AI Engineer
We are hiring an AI Engineer to build LLM products with Python and FastAPI.
You will design RAG pipelines with LangChain and Pinecone, ship REST API
services on AWS with Docker and Kubernetes, and work with PostgreSQL and
Redis. Machine Learning experience and strong SQL are required. React and
TypeScript familiarity helps when partnering with the frontend team.
Requirements: 4+ years of software experience. Bachelor's degree in
Computer Science or a related field. Unit Testing and CI/CD experience.
"""

DEMO_RESUMES: list[tuple[str, str]] = [
    (
        "demo-candidate-a",
        """\
Demo Candidate A (fictional)
Summary
AI Engineer with 5 years building LLM products in Python.
Experience
Built RAG pipelines with LangChain and Pinecone serving support search.
Shipped FastAPI REST API services on AWS with Docker and Kubernetes.
Worked with PostgreSQL, Redis and SQL daily. Machine Learning models in
PyTorch. React and TypeScript dashboards. Unit Testing with pytest and
CI/CD through GitHub Actions.
Education
Bachelor's degree in Computer Science.
""",
    ),
    (
        "demo-candidate-b",
        """\
Demo Candidate B (fictional)
Summary
Full stack developer with 3 years of experience.
Experience
React and TypeScript web apps backed by Node.js and PostgreSQL.
REST API design, Docker deployments, Git based workflows, Agile teams.
Some Python scripting for data cleanup with Pandas.
Education
Bachelor's degree in Information Systems.
""",
    ),
    (
        "demo-candidate-c",
        """\
Demo Candidate C (fictional)
Summary
Data analyst with 2 years of experience.
Experience
SQL reporting, Pandas notebooks, dashboards for operations teams.
Education
Master's degree in Statistics.
""",
    ),
]
