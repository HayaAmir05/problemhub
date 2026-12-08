# Policy-as-code for docker-compose files (conftest, YAML).
#   namespace "compose":      every compose file (dev + prod)
#   namespace "compose_prod": the deployment file docker-compose.prod.yml (stricter)
# Every rule cites the compliance control it evidences (see docs/COMPLIANCE_MATRIX.md).
package compose

import rego.v1

services := object.get(input, "services", {})

# CO-01  PCI DSS 2.2.5 / 1.3.1, HIPAA 164.312(a)(1): no container escapes to the host.
deny contains msg if {
	some name, svc in services
	svc.privileged == true
	msg := sprintf("CO-01 [PCI DSS 2.2.5] service '%s' must not be privileged", [name])
}

deny contains msg if {
	some name, svc in services
	some key in {"network_mode", "pid", "ipc"}
	svc[key] == "host"
	msg := sprintf("CO-01 [PCI DSS 1.3.1] service '%s' must not use %s: host", [name, key])
}

deny contains msg if {
	some name, svc in services
	some v in object.get(svc, "volumes", [])
	contains(sprintf("%v", [v]), "docker.sock")
	msg := sprintf("CO-01 [PCI DSS 2.2.5] service '%s' must not mount the Docker socket", [name])
}

# CO-02  PCI DSS 1.3.1 / 1.4.2, HIPAA 164.312(a)(1): the database is never reachable from the
# host network, and the backend API is at most bound to 127.0.0.1.
deny contains "CO-02 [PCI DSS 1.3.1] the database (db) must not publish any port" if {
	count(object.get(object.get(services, "db", {}), "ports", [])) > 0
}

deny contains msg if {
	some p in object.get(object.get(services, "backend", {}), "ports", [])
	not startswith(sprintf("%v", [p]), "127.0.0.1:")
	msg := sprintf("CO-02 [PCI DSS 1.3.1] backend port '%v' must bind to 127.0.0.1 only", [p])
}

# CO-03  PCI DSS 3.5.1 / 8.3.2, HIPAA 164.312(a)(2)(iv): no plaintext credentials in compose
# files. Secret-looking keys must be empty or ${VAR} references; URLs must not embed passwords.
secret_key := `(?i)(secret|passw|token|api_?key|private_?key)`

env_pairs(svc) := {[k, sprintf("%v", [v])] | some k, v in object.get(svc, "environment", {})}

deny contains msg if {
	some name, svc in services
	some pair in env_pairs(svc)
	regex.match(secret_key, pair[0])
	pair[1] != ""
	not regex.match(`^\$\{[A-Za-z_][A-Za-z0-9_]*(:?-[^}]*)?\}$`, pair[1])
	msg := sprintf("CO-03 [PCI DSS 8.3.2] service '%s' sets %s in plaintext; use .env / ${VAR}", [name, pair[0]])
}

deny contains msg if {
	some name, svc in services
	some pair in env_pairs(svc)
	regex.match(`://[^:/@\s]+:[^@\s]+@`, pair[1])
	not regex.match(`://[^:/@\s]+:\$\{[^}]+\}@`, pair[1])
	msg := sprintf("CO-03 [PCI DSS 3.5.1] service '%s' %s embeds a literal password in a URL", [name, pair[0]])
}

# CO-04  PCI DSS 6.3.3: third-party images are pinned to a version (never latest / untagged).
deny contains msg if {
	some name, svc in services
	img := svc.image
	not contains(img, "${")
	not regex.match(`:[^/]+$`, img)
	msg := sprintf("CO-04 [PCI DSS 6.3.3] service '%s' image '%s' has no version tag", [name, img])
}

deny contains msg if {
	some name, svc in services
	endswith(lower(svc.image), ":latest")
	msg := sprintf("CO-04 [PCI DSS 6.3.3] service '%s' must not use the 'latest' tag", [name])
}

# CO-05  PCI DSS 2.2.5: every service drops privilege escalation (setuid binaries etc.).
deny contains msg if {
	some name, svc in services
	not "no-new-privileges:true" in object.get(svc, "security_opt", [])
	msg := sprintf("CO-05 [PCI DSS 2.2.5] service '%s' must set security_opt no-new-privileges:true", [name])
}
