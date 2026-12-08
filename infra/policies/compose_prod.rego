# Extra rules for the deployment file docker-compose.prod.yml (conftest namespace compose_prod).
# The general rules in compose.rego apply as well.
package compose_prod

import rego.v1

services := object.get(input, "services", {})

networks := object.get(input, "networks", {})

# Only the reverse proxy may publish ports to the network; admin UIs only on 127.0.0.1.
proxy := "caddy"

# PR-01  PCI DSS 1.3.1 / 1.4.1: a single entry point. Only Caddy (HTTPS) is exposed.
deny contains msg if {
	some name, svc in services
	name != proxy
	some p in object.get(svc, "ports", [])
	not startswith(sprintf("%v", [p]), "127.0.0.1:")
	msg := sprintf("PR-01 [PCI DSS 1.3.1] only '%s' may publish ports; '%s' publishes '%v'", [proxy, name, p])
}

# PR-02  PCI DSS 1.3.1 / 1.4.4, HIPAA 164.312(a)(1): the database sits only on internal networks.
deny contains msg if {
	some net in object.get(object.get(services, "db", {}), "networks", [])
	not object.get(object.get(networks, net, {}), "internal", false) == true
	msg := sprintf("PR-02 [PCI DSS 1.4.4] db network '%s' must be internal: true", [net])
}

deny contains "PR-02 [PCI DSS 1.4.4] db must be attached to an explicit internal network" if {
	count(object.get(object.get(services, "db", {}), "networks", [])) == 0
}

# PR-03  PCI DSS 2.2.5 / 2.2.6: hardened containers (read-only root FS, all capabilities
# dropped, explicit non-root user for third-party images).
deny contains msg if {
	some name, svc in services
	not svc.read_only == true
	msg := sprintf("PR-03 [PCI DSS 2.2.6] service '%s' must set read_only: true", [name])
}

deny contains msg if {
	some name, svc in services
	not "ALL" in object.get(svc, "cap_drop", [])
	msg := sprintf("PR-03 [PCI DSS 2.2.5] service '%s' must cap_drop: [ALL]", [name])
}

allowed_caps := {"NET_BIND_SERVICE"}

deny contains msg if {
	some name, svc in services
	some cap in object.get(svc, "cap_add", [])
	not cap in allowed_caps
	msg := sprintf("PR-03 [PCI DSS 2.2.5] service '%s' adds capability %s", [name, cap])
}

deny contains msg if {
	some name, svc in services
	not svc.build # our own images set USER in the Dockerfile (checked by image_build.rego)
	user := sprintf("%v", [object.get(svc, "user", "root")])
	split(user, ":")[0] in {"root", "0"}
	msg := sprintf("PR-03 [PCI DSS 2.2.5] third-party service '%s' must run as a non-root user", [name])
}

# PR-04  PCI DSS 6.4 / availability: resource limits so one container cannot starve the host.
deny contains msg if {
	some name, svc in services
	not svc.deploy.resources.limits.memory
	msg := sprintf("PR-04 [PCI DSS 6.4] service '%s' must set deploy.resources.limits.memory", [name])
}

# PR-05  PCI DSS 10.2 / 10.5, HIPAA 164.312(b): logs are kept and rotated (not lost or unbounded).
deny contains msg if {
	some name, svc in services
	not svc.logging.options["max-size"]
	msg := sprintf("PR-05 [PCI DSS 10.5] service '%s' must configure log rotation (logging.options.max-size)", [name])
}

# PR-06  PCI DSS 8.3.2 / 3.5.1: secrets come from a gitignored env file, never inline.
deny contains msg if {
	some name in {"backend", "frontend", "db"}
	svc := services[name]
	not svc.env_file
	msg := sprintf("PR-06 [PCI DSS 8.3.2] service '%s' must load secrets via env_file", [name])
}
