# Policy-as-code for Dockerfiles (conftest, parser "dockerfile").
# Every rule cites the compliance control it evidences (see docs/COMPLIANCE_MATRIX.md).
#   conftest test --namespace dockerfile backend/Dockerfile frontend/Dockerfile -p infra/policies
package dockerfile

import rego.v1

# conftest turns a Dockerfile into a list of {Cmd, Value, Stage, ...}, one per instruction.
from_cmds := [c | some c in input; c.Cmd == "from"]

final_stage := max({c.Stage | some c in input})

final := [c | some c in input; c.Stage == final_stage]

# Names given with "FROM x AS name": later stages may start FROM these (not external images).
stage_names := {lower(c.Value[2]) | some c in from_cmds; count(c.Value) >= 3}

external_images := [img |
	some c in from_cmds
	img := c.Value[0]
	not lower(img) in stage_names
]

# DF-01  PCI DSS 6.3.3 / 2.2.1: base images are immutable (tag + sha256 digest), never "latest".
deny contains msg if {
	some img in external_images
	not contains(img, "@sha256:")
	msg := sprintf("DF-01 [PCI DSS 6.3.3] base image '%s' must be pinned by digest (@sha256:...)", [img])
}

deny contains msg if {
	some img in external_images
	contains(lower(img), ":latest")
	msg := sprintf("DF-01 [PCI DSS 6.3.3] base image '%s' must not use the 'latest' tag", [img])
}

# DF-02  PCI DSS 2.2.5 / HIPAA 164.312(a)(1): the final image runs as a non-root user.
final_users := [lower(c.Value[0]) | some c in final; c.Cmd == "user"]

deny contains "DF-02 [PCI DSS 2.2.5, HIPAA 164.312(a)(1)] final stage must set a non-root USER" if {
	count(final_users) == 0
}

deny contains msg if {
	count(final_users) > 0
	last := final_users[count(final_users) - 1]
	split(last, ":")[0] in {"root", "0"}
	msg := sprintf("DF-02 [PCI DSS 2.2.5] final stage runs as '%s' (root)", [last])
}

# DF-03  PCI DSS 10.7 (detect failures of critical controls): final image defines a HEALTHCHECK.
deny contains "DF-03 [PCI DSS 10.7] final stage must define a HEALTHCHECK" if {
	not any_cmd(final, "healthcheck")
}

# DF-04  PCI DSS 8.3.2 / 6.2.4, HIPAA 164.312(d): no secrets baked into images via ENV/ARG.
secret_name := `(?i)(secret|passw|token|api_?key|private_?key|credential)`

deny contains msg if {
	some c in input
	c.Cmd in {"env", "arg"}
	some v in c.Value
	name := split(v, "=")[0]
	regex.match(secret_name, name)
	msg := sprintf("DF-04 [PCI DSS 8.3.2] %s '%s' looks like a secret; pass secrets at runtime", [upper(c.Cmd), name])
}

# DF-05  PCI DSS 6.2.4: no remote ADD and no piping downloads into a shell (supply chain).
deny contains msg if {
	some c in input
	c.Cmd == "add"
	some v in c.Value
	regex.match(`^https?://`, v)
	msg := sprintf("DF-05 [PCI DSS 6.2.4] ADD from URL '%s'; use COPY of verified files", [v])
}

deny contains "DF-05 [PCI DSS 6.2.4] RUN pipes a download into a shell (curl|sh)" if {
	some c in input
	c.Cmd == "run"
	regex.match(`(curl|wget)[^|]*\|\s*(ba)?sh`, concat(" ", c.Value))
}

# DF-06  PCI DSS 2.2.4: no sudo inside images (least privilege).
deny contains "DF-06 [PCI DSS 2.2.4] do not use sudo in images" if {
	some c in input
	c.Cmd == "run"
	regex.match(`(^|\s)sudo\s`, concat(" ", c.Value))
}

any_cmd(cmds, name) if {
	some c in cmds
	c.Cmd == name
}
