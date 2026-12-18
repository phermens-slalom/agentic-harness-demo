from harness.factory.bootstrap.spec import AgentSpec

SPEC = AgentSpec(
    name="claims-triage",
    division="example-division",
    owner="a.owner",
    sponsor="s.sponsor",
    classification="internal",
    description="Triage claims",
    egress_hosts=["api.example.com.au"],
)
